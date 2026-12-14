"""Apartado 1c - Capa Raw: lectura de PDF de resultados generados con Archery Reg.

Formato (aire libre): "Resultados" / nombre de la competición / "lugar | fecha" y, por cada
bloque, un título "División - Clase - Sexo" seguido de la tabla
"Pos. Lic. Atleta Club S1 S2 Total X 10". Particularidades que se resuelven aquí:

- Nombre ("Apellidos, Nombre") y club pueden ocupar varias líneas y llegar pegados
  ("Eloy RicardoCDE ATALANTA"); cada fila se reconstruye uniendo líneas hasta ver la cola numérica.
- Las columnas S1/S2 no siempre existen: se leen de la cabecera de cada bloque.
- Un bloque puede continuar en la página siguiente sin repetir el título.
- "-" en X o 10 significa cero; una fila con todo "-" es un arquero sin puntuación.
- El número de licencia se lee, pero no pasa a Silver: es un identificador personal estable.
"""

import re

import pandas as pd
from pypdf import PdfReader

HEADER_MARKER = "Pos. Lic. Atleta Club"
FOOTER_MARKER = "Elaborado con Archery Reg"

TITLE_PATTERN = re.compile(r"^(?P<division>.+?) - (?P<age_class>.+) - (?P<sex>Hombre|Mujer|Mixto)$")
TABLE_HEADER_PATTERN = re.compile(r"^Pos\. Lic\. Atleta Club( S1)?( S2)? Total X 10$")
ROW_START = re.compile(r"^(?P<position>\d+|-) (?P<licence>\d+) (?P<rest>.+)$")
TOTAL_LINE = re.compile(r"^Total: (\d+) arqueros?$")
MONTHS = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
          "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
DATE_PATTERN = re.compile(r"(\d{1,2}) de ([a-záéíóú]+) de (\d{4})", re.IGNORECASE)


def _tail_pattern(columns):
    """Cola numérica de una fila: tantos valores (número o "-") como columnas hay."""
    return re.compile(r"^(?P<head>.+?) (?P<tail>" + " ".join([r"(?:\d+|-)"] * columns) + r")$")


def is_archeryreg_results_pdf(pdf_path):
    """True si la primera página es un listado de Archery Reg con tabla "... Total X 10"."""
    lines = PdfReader(str(pdf_path)).pages[0].extract_text().splitlines()
    return any(TABLE_HEADER_PATTERN.match(line.strip()) for line in lines)


def parse_date(text):
    """'19 de abril de 2026' -> date (None si no se reconoce)."""
    match = DATE_PATTERN.search(text.replace("\n", " "))
    if not match or match.group(2).lower() not in MONTHS:
        return None
    return pd.Timestamp(int(match.group(3)), MONTHS[match.group(2).lower()],
                        int(match.group(1))).date()


def split_name_and_club(head):
    """Separa "Apellidos, Nombre CLUB" en (nombre, club).

    El club empieza en la primera palabra toda en mayúsculas tras la coma; si el nombre y el
    club vienen pegados (minúscula seguida de dos mayúsculas) se separan antes.
    """
    if "," not in head:
        raise ValueError(f"Nombre sin coma: {head!r}")
    surnames, rest = head.split(",", 1)
    rest = re.sub(r"(?<=[a-záéíóúñü])(?=[A-ZÁÉÍÓÚÑ]{2})", " ", rest)
    words = rest.split()
    start = next((i for i, w in enumerate(words) if len(w) >= 2 and w.upper() == w
                  and any(c.isalpha() for c in w)), None)
    if start is None or start == 0:
        raise ValueError(f"No se distingue el club en: {head!r}")
    name = f"{surnames.strip()}, {' '.join(words[:start])}"
    return re.sub(r"\s+", " ", name), " ".join(words[start:])


def _page_lines(page):
    """Líneas de una página sin cabecera repetida ni pie.

    Devuelve (nombre de competición, texto "lugar | fecha", líneas de contenido).
    """
    lines = [txt.strip() for txt in page.extract_text().splitlines() if txt.strip()]
    if len(lines) < 4 or lines[0] != "Resultados":
        raise ValueError("Cabecera de Archery Reg inesperada.")
    body_start = next((i for i, txt in enumerate(lines[2:], start=2)
                       if TITLE_PATTERN.match(txt) or txt.startswith("Pos. Lic.") or TOTAL_LINE.match(txt)),
                      None)
    if body_start is None:
        raise ValueError("No se encontró el cuerpo de la página.")
    content = [txt for txt in lines[body_start:] if not txt.startswith("Fecha:")]
    return lines[1], " ".join(lines[2:body_start]), content


def read_archeryreg(pdf_path):
    """Lee el PDF y devuelve (resultados, cabecera de competición, avisos).

    Cabecera: {(nombre, lugar, fecha ISO)}. Los avisos son filas o recuentos que no cuadran.
    Las filas sin puntuación llevan scored=False.
    """
    rows, warnings, headers = [], [], set()
    section, columns, buffer, section_rows, declared = None, 0, "", 0, None

    def close_section(title):
        nonlocal section_rows, declared
        if declared is not None and declared != section_rows:
            warnings.append(f"{title}: el PDF declara {declared} arqueros y se leyeron {section_rows}")
        section_rows, declared = 0, None

    for page_number, page in enumerate(PdfReader(str(pdf_path)).pages, start=1):
        name, place_date, content = _page_lines(page)
        headers.add((name, place_date))
        for line in content:
            title = TITLE_PATTERN.match(line)
            header = TABLE_HEADER_PATTERN.match(line)
            total = TOTAL_LINE.match(line)
            if title and not buffer:
                section = title.groupdict()
                continue
            if header:
                columns = 3 + (1 if header.group(1) else 0) + (1 if header.group(2) else 0)
                continue
            if total:
                declared = int(total.group(1))
                close_section(f"{section['division']} - {section['age_class']} - {section['sex']}")
                continue
            if not section or not columns:
                warnings.append(f"Línea fuera de un bloque: {line!r}")
                continue

            buffer = f"{buffer} {line}".strip()
            if not (ROW_START.match(buffer) and _tail_pattern(columns).match(buffer)):
                continue                    # la fila continúa en la línea siguiente
            row = _parse_row(buffer, columns, section, page_number, warnings)
            buffer = ""
            if row:
                rows.append(row)
                section_rows += 1
    if buffer:
        warnings.append(f"Fila incompleta al final del PDF: {buffer!r}")
    if len(headers) != 1:
        raise ValueError(f"Se esperaba una sola competición y hay {len(headers)}.")
    if not rows:
        raise ValueError(f"No se encontró ninguna fila de resultados en {pdf_path}.")

    (name, place_date), = headers
    venue = place_date.split("|")[0].strip()
    date = parse_date(place_date.split("|")[-1])
    if date is None:
        raise ValueError(f"Fecha no reconocida: {place_date!r}")
    df = pd.DataFrame(rows)
    return df, {(name, venue, date.isoformat())}, warnings


def _parse_row(text, columns, section, page_number, warnings):
    """Convierte el texto completo de una fila en un diccionario; None si no se interpreta."""
    start = ROW_START.match(text)
    tail = _tail_pattern(columns).match(start.group("rest"))
    try:
        archer_name, club_name = split_name_and_club(tail.group("head"))
    except ValueError as error:
        warnings.append(str(error))
        return None
    values = [None if v == "-" else int(v) for v in tail.group("tail").split()]
    scores, x_count, tens = values[:-2], values[-2], values[-1]
    # Columnas de la tabla: [S1] [S2] Total; la ausencia de S1/S2 deja esas rondas vacías
    total = scores[-1]
    rounds = scores[:-1] + [None] * (2 - len(scores[:-1]))
    return {"source_page": page_number, "division_name": section["division"],
            "class_sex": f"{section['age_class']} {section['sex']}",
            "position": None if start.group("position") == "-" else int(start.group("position")),
            "licence": start.group("licence"), "archer_name": archer_name,
            "club_name": club_name, "round1_score": rounds[0], "round2_score": rounds[1],
            "total_score": total, "tiebreak_1": 0 if total is not None and x_count is None else x_count,
            "tiebreak_2": 0 if total is not None and tens is None else tens,
            "scored": total is not None}
