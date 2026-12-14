"""Apartado 1d - Capa Raw: PDF de la Federación Cántabra (arcocantabria.es) en formato propio.

Formatos (se reconocen por el texto de la primera página, no por el nombre del archivo):

- SALA_TIRADA   : tiradas de la Liga de Sala (3ª, 4ª, 5ª). "NOMBRE CATEGORÍA DIVISIÓN SEXO" y 9
                  números (ronda 1, ronda 2 y total, cada una con puntos, 10 y 9). Sin puesto ni club.
- SALA_CAMP     : Campeonato de Sala, clasificación. Igual, con puesto y club.
- AIRE_MANUAL   : 1ª tirada de Liga de Aire Libre. "Pos. NOMBRE DIVISIÓN CATEGORÍA SEXO CLUB" y
                  9 números (total, ronda 1 y ronda 2, cada una con puntos, 10+X y X).

El puesto de SALA_TIRADA se calcula (el PDF solo da el orden); se comprueba que el orden del PDF
coincide con el calculado. Las fechas que el PDF no trae se leen de competition_dates.xlsx
(nunca se inventan): sin fecha, la competición se carga con la fecha vacía y se avisa.
"""

import difflib
import re
import unicodedata

import pandas as pd
from pypdf import PdfReader

from src.data.read_archeryreg import parse_date

SALA_TIRADA, SALA_CAMP, AIRE_MANUAL = "fed_sala_tirada", "fed_sala_campeonato", "fed_aire_manual"
TD_JORNADA, TD_BOSQUE, TD_CAMP = "fed_3d_jornada", "fed_3d_bosque", "fed_3d_campeonato"

DIVISION = r"(?P<division>Recurvo|Compuesto|Desnudo|Longbow|Tradicional)"
SEX = r"(?: (?P<sex>Hombre|Mujer|Mixto)(?= |$))?"   # las clases infantiles no indican sexo
NINE = r"(?P<nums>(?: \d+){8,10})\s*$"     # 9 números; 8 o 10 si el PDF pierde o parte una cifra
CATEGORIES = ["Senior", "Sénior", "Veterano", "Veterana", "Cadete", "Junior", "Juvenil", "Sub15",
              "Sub 15", "U15", "U18", "Sub18", "Alevin", "Alevín", "Benjamin", "Benjamín", "Infantil",
              "Novel", "AS2", "AS1", "Sub21", "General"]
CATEGORY = r"(?P<category>" + "|".join(sorted(map(re.escape, CATEGORIES), key=len, reverse=True)) + r")"

ROW_SALA_TIRADA = re.compile(rf"^(?P<name>.+?) {CATEGORY} {DIVISION}{SEX}{NINE}", re.I)
ROW_SALA_CAMP = re.compile(rf"^(?P<position>\d+) (?P<head>.+?) {DIVISION} {CATEGORY}{SEX}{NINE}", re.I)
ROW_AIRE = re.compile(rf"^(?P<position>\d+)[^\d\s]? (?P<name>.+?) {DIVISION} {CATEGORY}{SEX} "
                      rf"(?P<club>.+?){NINE}", re.I)

KNOWN_CLUBS = {}         # {nombre sin acentos ni mayúsculas: nombre tal como se vio}


def fold(text):
    """Minúsculas sin acentos ni espacios repetidos (para comparar nombres)."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text).strip().lower()


def register_clubs(names):
    """Guarda nombres de club conocidos; ayudan a separar nombre y club cuando van seguidos."""
    for n in names:
        if isinstance(n, str) and n.strip():
            KNOWN_CLUBS.setdefault(fold(n), re.sub(r"\s+", " ", n.strip()))


def split_name_club(head):
    """'Eduardo Cruz Gutiérrez CDE Arqueros del Norte' -> (nombre, club).

    Prueba primero los clubes conocidos (el más largo que sea el final del texto) y después
    la palabra 'CDE'. Devuelve (head, None) si no distingue el club.
    """
    words = head.split()
    for start in range(1, len(words)):                  # el club más largo = empieza antes
        if fold(" ".join(words[start:])) in KNOWN_CLUBS:
            return " ".join(words[:start]), " ".join(words[start:])
    match = re.search(r"\s(CDE|C\.D\.E?\.?|Club|CT|C\.T\.|AD|Agrupaci[oó]n)\s", " " + head + " ")
    if match:
        cut = head.upper().find(match.group(1).upper() + " ", 1)
        if cut > 0:
            return head[:cut].strip(), head[cut:].strip()
    return head, None


def first_page_lines(pdf_path):
    return [txt for txt in PdfReader(str(pdf_path)).pages[0].extract_text().splitlines() if txt.strip()]


def detect_federation_format(pdf_path):
    """Devuelve SALA_TIRADA, SALA_CAMP, AIRE_MANUAL o None."""
    try:
        text = " ".join(first_page_lines(pdf_path)[:3]).upper()
        lines = first_page_lines(pdf_path)
    except Exception:
        return None
    if text.startswith("RESULTADOS") and "LIGA SALA" in text:
        return SALA_TIRADA
    if "CLASIFICACI" in text and "CAMPEONATO" in text and "SALA" in text:
        return SALA_CAMP
    if text.startswith("RESULTADOS") and "LIGA AIRE LIBRE" in text and \
            any(txt.startswith("Pos.") for txt in lines[:4]):
        return AIRE_MANUAL
    return None


def sex_name(match):
    """Sexo de la fila; sin dato en el PDF (clases infantiles) = Mixto."""
    return (match.group("sex") or "Mixto").capitalize()


def _consistent(v):
    """Las tres columnas (ronda 1, ronda 2, total) deben sumar entre sí."""
    return (len(v) == 9 and v[0] + v[3] == v[6] and v[1] + v[4] == v[7] and v[2] + v[5] == v[8])


def _numbers(nums, order="sala"):
    """Lee los 9 números de la fila; None si no se pueden validar.

    Si el PDF parte una cifra en dos (10 números), se une la única pareja contigua que hace
    cuadrar las sumas. Con 8 números falta uno y no se inventa.
    sala: [r1, 10, 9, r2, 10, 9, total, 10, 9]; aire: [total, 10+X, X, r1, 10+X, X, r2, 10+X, X].
    """
    raw = nums.split()
    values = [int(n) for n in raw]
    def reorder(v):                          # sala: ya en orden; aire libre: (total, r1, r2) -> (r1, r2, total) por columnas
        return [v[3], v[4], v[5], v[6], v[7], v[8], v[0], v[1], v[2]] if order == "aire" else v

    if len(values) == 9:
        return values if _consistent(reorder(values)) else None
    if len(values) == 10:
        fixes = []
        for i in range(9):
            merged = values[:i] + [int(raw[i] + raw[i + 1])] + values[i + 2:]
            if _consistent(reorder(merged)):
                fixes.append(merged)
        return fixes[0] if len(fixes) == 1 else None
    return None


def _title_and_date(lines, dates_table, pdf_path):
    """Nombre sin la fecha y fecha ISO (del PDF o de la tabla de fechas; None si no hay)."""
    title = lines[0]
    date = parse_date(title)
    if date is not None:
        title = re.sub(r"\s*\d{1,2} de [a-záéíóú]+ de \d{4}", "", title, flags=re.I).strip()
    elif dates_table is not None and pdf_path.name in dates_table:
        date = dates_table[pdf_path.name]
    return title, (date.isoformat() if date else None)


SKIP_MARK = "NO CARGADA: "


def _finish(rows, unparsed, header, pdf_path):
    """Separa las filas omitidas con motivo (df.attrs['skipped']) de las que no se entienden."""
    if not rows:
        raise ValueError(f"No se encontró ninguna fila de resultados en {pdf_path}.")
    df = pd.DataFrame(rows)
    for column in ("tiebreak_1", "tiebreak_2"):          # sin desempates en el PDF: vacío, no 0
        df[column] = pd.to_numeric(df[column] if column in df else pd.Series([None] * len(df)),
                                   errors="coerce").astype("Int64")
    df.attrs["skipped"] = [u for u in unparsed]
    return df, {header}, []


def _all_lines(pdf_path):
    return [(n, txt.strip()) for n, p in enumerate(PdfReader(str(pdf_path)).pages, start=1)
            for txt in p.extract_text().splitlines() if txt.strip()]


def read_sala_tirada(pdf_path, dates_table=None):
    """Tiradas de la Liga de Sala. Puesto calculado por división, categoría y sexo."""
    lines = _all_lines(pdf_path)
    title, date = _title_and_date([txt for _, txt in lines], dates_table, pdf_path)
    rows, unparsed = [], []
    for page, line in lines:
        m = ROW_SALA_TIRADA.match(line)
        if not m:
            if re.search(r"(?: \d+){6,}$", line):
                unparsed.append(f"sin división o formato desconocido: {line}")
            continue
        values = _numbers(m.group("nums"))
        if values is None:
            unparsed.append(f"cifras que no cuadran: {line}")
            continue
        r1, r1_10, r1_9, r2, r2_10, r2_9, total, t10, t9 = values
        rows.append({"source_page": page, "division_name": m.group("division").capitalize(),
                     "class_sex": f"{m.group('category').title()} {sex_name(m)}",
                     "archer_name": m.group("name").title(), "club_name": None,
                     "round1_score": r1, "round2_score": r2, "total_score": total,
                     "tiebreak_1": t10, "tiebreak_2": t9, "pdf_order": len(rows)})
    df, lines_set, unparsed = _finish(rows, unparsed, (title, None, date), pdf_path)
    return _add_position(df), lines_set, unparsed


def _add_position(df):
    """Puesto = 1 + nº de arqueros del grupo con mejor (total, desempates); empate = mismo puesto.

    Si el orden del PDF no coincide con el calculado se añade un aviso en la columna order_ok.
    """
    key = df["total_score"] * 1_000_000 + df["tiebreak_1"] * 1_000 + df["tiebreak_2"]
    group = [df["division_name"], df["class_sex"]]
    df["position"] = key.groupby(group).rank(method="min", ascending=False).astype(int)
    df["order_ok"] = df.groupby(group)["position"].transform(lambda s: s.is_monotonic_increasing)
    return df


def read_sala_campeonato(pdf_path, dates_table=None):
    """Campeonato de Sala (clasificación): puesto, nombre, club, división, categoría y sexo."""
    lines = _all_lines(pdf_path)
    title, date = _title_and_date([txt for _, txt in lines], dates_table, pdf_path)
    rows, unparsed = [], []
    for page, line in lines:
        m = ROW_SALA_CAMP.match(line)
        if not m:
            if re.match(r"^\d+ ", line) and re.search(r"(?: \d+){9}$", line):
                unparsed.append(line)
            continue
        name, club = split_name_club(m.group("head"))
        if club is None:
            unparsed.append(f"club no separado: {line}")
            continue
        values = _numbers(m.group("nums"))
        if values is None:
            unparsed.append(f"cifras que no cuadran: {line}")
            continue
        r1, r1_10, r1_9, r2, r2_10, r2_9, total, t10, t9 = values
        rows.append({"source_page": page, "division_name": m.group("division").capitalize(),
                     "class_sex": f"{m.group('category').title()} {sex_name(m)}",
                     "position": int(m.group("position")), "archer_name": name, "club_name": club,
                     "round1_score": r1, "round2_score": r2, "total_score": total,
                     "tiebreak_1": t10, "tiebreak_2": t9})
    return _finish(rows, unparsed, (title, None, date), pdf_path)


def read_aire_manual(pdf_path, dates_table=None):
    """1ª tirada de Aire Libre: total, ronda 1 y ronda 2 con puntos, 10+X y X.

    tiebreak_1 = 10+X y tiebreak_2 = X (orden de desempate que imprime la federación).
    """
    lines = _all_lines(pdf_path)
    title, date = _title_and_date([txt for _, txt in lines], dates_table, pdf_path)
    rows, unparsed = [], []
    for page, line in lines:
        m = ROW_AIRE.match(line)
        if not m:
            if re.match(r"^\d+[^\d\s]? ", line):
                unparsed.append(line)
            continue
        values = _numbers(m.group("nums"), "aire")
        if values is None:
            unparsed.append(f"cifras que no cuadran: {line}")
            continue
        total, t_tens, t_x, r1, r1_tens, r1_x, r2, r2_tens, r2_x = values
        rows.append({"source_page": page, "division_name": m.group("division").capitalize(),
                     "class_sex": f"{m.group('category').title()} {sex_name(m)}",
                     "position": int(m.group("position")), "archer_name": m.group("name"),
                     "club_name": m.group("club").strip(), "round1_score": r1, "round2_score": r2,
                     "total_score": total, "tiebreak_1": t_tens, "tiebreak_2": t_x})
    return _finish(rows, unparsed, (title, None, date), pdf_path)


READERS = {SALA_TIRADA: read_sala_tirada, SALA_CAMP: read_sala_campeonato,
           AIRE_MANUAL: read_aire_manual}


# ---------------------------------------------------------------------------------------------
# 3D: jornadas 1-2 (con 11 y 10), tiradas 3-5 del Bosque (solo puesto y total) y Campeonato
# ---------------------------------------------------------------------------------------------
TD_DIVISIONS = {"RECURVO CON VISOR": "Recurvo", "RECURVO DESNUDO": "Desnudo", "RECURVO": "Recurvo",
                "COMPUESTO": "Compuesto", "DESNUDO": "Desnudo", "LONGBOW": "Longbow",
                "TRADICIONAL": "Tradicional"}
TD_SEXES = {"HOMBRE": "Hombre", "MASCULINO": "Hombre", "MUJER": "Mujer", "FEMENINO": "Mujer",
            "MIXTO": "Mixto"}
_DIV_ALT = "|".join(sorted(TD_DIVISIONS, key=len, reverse=True))
TD_HEADER = re.compile(rf"^(?:PUESTO )?(?P<division>{_DIV_ALT})(?: (?P<sex>HOMBRE|MASCULINO|MUJER|"
                       rf"FEMENINO|MIXTO))?(?: (?P<category>ALEV[IÍ]N U15))? RESULTADO\b", re.I)
TD_ROW = re.compile(r"^(?:(?P<lead>\d+) )?(?P<name>[^\d]+?)(?P<nums>(?: \d+){1,4})"
                    r"(?: (?P<category>Alev[ií]n U15))?$")
TD_TITLE = re.compile(r"^RESULTADOS .*(?:JORNADA|TIRADA).*$", re.I)


def detect_3d_format(pdf_path):
    """TD_JORNADA, TD_BOSQUE, TD_CAMP o None."""
    try:
        lines = [txt.strip() for p in PdfReader(str(pdf_path)).pages for txt in p.extract_text().splitlines()]
    except Exception:
        return None
    if any(TD_HEADER.match(txt) for txt in lines[:3]):
        return TD_JORNADA if any("11S" in txt for txt in lines[:3]) else TD_BOSQUE
    if lines and re.search(r"\d{1,2} de [a-záéíóú]+ de \d{4}", lines[0], re.I) and \
            any(txt.startswith("Pues. Nombre y Apellidos") for txt in lines[:3]):
        return TD_CAMP
    return None


def _name_from_file(pdf_path):
    """Nombre de competición a partir del archivo cuando el PDF no trae título."""
    stem = re.sub(r"[_-]+", " ", pdf_path.stem).replace("resultados", "").strip()
    return re.sub(r"\s+", " ", stem).title()


def _td_title(lines, pdf_path):
    title = next((txt for txt in lines if TD_TITLE.match(txt)), None)
    return re.sub(r"\s+", " ", title) if title else _name_from_file(pdf_path)


def _td_values(kind, lead, nums):
    """(puesto, total, desempate 1, desempate 2) de una fila 3D; None si no se interpreta.

    Jornada: 'total 11S 10S puesto'. Si falta una de las dos cifras de desempate (el PDF la deja
    en blanco) se conservan puesto y total y los desempates quedan vacíos.
    Bosque: 'puesto nombre total [desempate]'; la cifra extra solo aparece en empates.
    """
    n = [int(x) for x in nums.split()]
    if kind == TD_JORNADA and len(n) == 4:
        return n[3], n[0], n[1], n[2]
    if kind == TD_JORNADA and len(n) == 3:
        return n[2], n[0], None, None
    if kind == TD_BOSQUE and lead and len(n) == 1:
        return int(lead), n[0], None, None
    if kind == TD_BOSQUE and lead and len(n) == 2:
        return int(lead), n[0], n[1], None
    return None


def _read_3d_blocks(pdf_path, kind, dates_table):
    entries = _all_lines(pdf_path)
    title = _td_title([txt for _, txt in entries], pdf_path)
    date = dates_table.get(pdf_path.name) if dates_table else None
    rows, skipped, unknown, block = [], [], [], None
    for page, line in entries:
        line = re.sub(r"\s+", " ", line)
        header = TD_HEADER.match(line)
        if header:
            sex = TD_SEXES[header.group("sex").upper()] if header.group("sex") else "Mixto"
            block = (TD_DIVISIONS[header.group("division").upper()], sex,
                     "Alevín U15" if header.group("category") else None)
            continue
        if line == "PUNTOS" or TD_TITLE.match(line) or block is None:
            continue
        m = TD_ROW.match(line)
        values = _td_values(kind, m.group("lead"), m.group("nums")) if m else None
        if values is None and m and not m.group("lead") and m.group("nums").strip() == "0":
            skipped.append(f"{SKIP_MARK}{m.group('name')} (0 puntos: no puntuó)")
            continue
        if values is None:
            unknown.append(f"formato desconocido: {line}")
            continue
        position, total, tb1, tb2 = values
        if total == 0:                                  # sin puntos ni puesto: no puntuó
            skipped.append(f"{SKIP_MARK}{m.group('name')} (0 puntos: no puntuó)")
            continue
        category = m.group("category") or block[2] or "General"
        rows.append({"source_page": page, "division_name": block[0],
                     "class_sex": f"{category} {block[1]}", "position": position,
                     "archer_name": m.group("name").strip(), "club_name": None,
                     "round1_score": None, "round2_score": None, "total_score": total,
                     "tiebreak_1": tb1, "tiebreak_2": tb2})
    df, lines_set, _ = _finish(rows, skipped, (title, None, date.isoformat() if date else None),
                               pdf_path)
    return df, lines_set, unknown


def read_3d_jornada(pdf_path, dates_table=None):
    """Jornadas 1 y 2 de 3D: total, nº de 11 y nº de 10 (desempate 11/10) y puesto."""
    return _read_3d_blocks(pdf_path, TD_JORNADA, dates_table)


def read_3d_bosque(pdf_path, dates_table=None):
    """Tiradas 3 a 5 del Bosque: puesto, nombre y total (sin club)."""
    return _read_3d_blocks(pdf_path, TD_BOSQUE, dates_table)


TD_CAMP_ROW = re.compile(rf"^(?P<position>\d+) (?P<name>.+?) {DIVISION} {CATEGORY}(?P<rest>.*)$", re.I)
TD_DIVISION_WORD = re.compile(r"Compuesto|Desnudo|Longbow|Recurvo|Tradicional", re.I)
SEX_START = re.compile(r"^(?P<sex>Hombre|Mujer|Mixto)(?P<tail>.*)$", re.I)


def _despaced(text):
    """Texto sin espacios: el PDF del Campeonato 3D parte las palabras en cualquier sitio."""
    return re.sub(r"\s+", "", text)


def read_3d_campeonato(pdf_path, dates_table=None):
    """Campeonato de Cantabria 3D: puesto, nombre, división, categoría, sexo, club y puntos.

    En este PDF las palabras y las cifras salen partidas ('Ar queros', 'H ombre', '32 7'). Tras la
    categoría se quitan los espacios: el sexo es la primera palabra, los puntos son las cifras
    finales y el club se recupera comparándolo con los clubes conocidos (sin espacios). Un club
    desconocido se deja con el texto del PDF y se avisa para la tabla de alias.
    """
    entries = _all_lines(pdf_path)
    date = parse_date(entries[0][1])
    venue = entries[0][1].split(",")[0].strip()
    title = _name_from_file(pdf_path)
    known = {_despaced(k): v for k, v in KNOWN_CLUBS.items()}
    rows, unknown, skipped = [], [], []
    for page, line in entries[1:]:
        m = TD_CAMP_ROW.match(line)
        if not m:
            if re.match(r"^\d+ ", line):
                unknown.append(f"formato desconocido: {line}")
            elif re.search(r" 0$", line) and TD_DIVISION_WORD.search(line):
                skipped.append(f"{SKIP_MARK}{line} (0 puntos: no puntuó)")
            continue
        flat = _despaced(m.group("rest"))
        sex = SEX_START.match(flat)
        tokens = m.group("rest").split()
        digits = 0                       # puntos = últimas cifras sueltas (máx. 3 dígitos: '32 7' = 327)
        while digits < len(tokens) and tokens[-1 - digits].isdigit() and \
                len("".join(tokens[len(tokens) - digits - 1:])) <= 3:
            digits += 1
        if not sex or not digits:
            unknown.append(f"formato desconocido: {line}")
            continue
        points = "".join(tokens[len(tokens) - digits:])
        club_flat = _despaced("".join(tokens[:len(tokens) - digits]))[len(sex.group("sex")):]
        club = known.get(fold(club_flat)) if club_flat else None
        if club_flat and club is None:                   # club no conocido: texto original
            raw_tail = re.sub(r"^\s*(Hombre|Mujer|Mixto)\b|^\s*(H\s*o\s*m\s*b\s*r\s*e|M\s*u\s*j\s*e\s*r|M\s*i\s*x\s*t\s*o)",
                              "", m.group("rest").strip(), flags=re.I)
            club = re.sub(r"[\s\d]+$", "", raw_tail).strip() or club_flat
        rows.append({"source_page": page, "division_name": m.group("division").capitalize(),
                     "class_sex": f"{m.group('category').title()} {sex.group('sex').capitalize()}",
                     "position": int(m.group("position")), "archer_name": m.group("name"),
                     "club_name": club, "round1_score": None, "round2_score": None,
                     "total_score": int(points)})
    df, lines_set, _ = _finish(rows, skipped, (title, venue, date.isoformat() if date else None), pdf_path)
    df["club_name"] = _unify_club_variants(df["club_name"])
    return df, lines_set, unknown


def _unify_club_variants(clubs):
    """Un mismo club puede salir con espacios partidos distintos: se usa la variante con menos espacios."""
    clean = clubs.dropna().map(lambda c: re.sub(r"\s+", " ", c).strip())
    best = {}
    for key, variants in clean.groupby(clean.map(lambda c: _despaced(c).lower())):
        # los espacios de más son aleatorios y los reales salen siempre: gana la variante con menos palabras
        counts = variants.value_counts()
        best[key] = min(counts.index, key=lambda v: (len(v.split()), -counts[v]))
    return clubs.map(lambda c: best[_despaced(re.sub(r"\s+", " ", c)).lower()] if isinstance(c, str) else c)


READERS.update({TD_JORNADA: read_3d_jornada, TD_BOSQUE: read_3d_bosque, TD_CAMP: read_3d_campeonato})


# ---------------------------------------------------------------------------------------------
# Clasificaciones acumuladas de la liga (sala y 3D): no se cargan como competición, porque
# repetirían los resultados de cada tirada; sirven para validar las tiradas y completar el club.
# ---------------------------------------------------------------------------------------------
ACUM_SALA_ROW = re.compile(rf"^(?P<position>\d+)[^\d\s]? (?P<head>.+?) {CATEGORY} {DIVISION}{SEX} "
                           r"(?P<rounds>(?:[\d.]+|-) (?:[\d.]+|-) (?:[\d.]+|-) (?:[\d.]+|-) "
                           r"(?:[\d.]+|-)) (?P<total>[\d.]+)$", re.I)
ACUM_3D_ROW = re.compile(r"^(?P<name>[^\d]+?) (?P<position>\d+)[^\d\s]? (?P<points>\d+)(?P<rest>(?: \d+)+)$")


def is_liga_sala_acumulada(pdf_path):
    lines = first_page_lines(pdf_path)
    return bool(lines) and lines[0].startswith("Puesto Arquero/a Club") and "1ªT" in lines[0]


def is_liga_3d_acumulada(pdf_path):
    lines = first_page_lines(pdf_path)
    return bool(lines) and lines[0].upper().startswith("RESULTADOS LIGA C") and "3D" in lines[0].upper()


def read_liga_sala_acumulada(pdf_path):
    """Liga de Sala acumulada: una fila por arquero con los totales de las tiradas 1ª a 5ª."""
    rows = []
    for _, line in _all_lines(pdf_path):
        m = ACUM_SALA_ROW.match(line)
        if not m:
            continue
        name, club = split_name_club(m.group("head"))
        tiradas = [None if v == "-" else int(v.replace(".", "")) for v in m.group("rounds").split()]
        rows.append({"archer_name": name, "club_name": club,
                     "division_name": m.group("division").capitalize(),
                     "sex": sex_name(m), "category": m.group("category").title(),
                     **{f"tirada_{i}": v for i, v in enumerate(tiradas, start=1)},
                     "total": int(m.group("total").replace(".", ""))})
    if not rows:
        raise ValueError(f"No se encontró ninguna fila en {pdf_path}.")
    return pd.DataFrame(rows)


def read_liga_3d_acumulada(pdf_path):
    """Liga 3D acumulada: puntuación de cada una de las 5 jornadas por arquero."""
    rows, division = [], None
    for _, line in _all_lines(pdf_path):
        block = re.match(rf"^(?P<division>{_DIV_ALT})(?: (?P<sex>HOMBRE|MUJER|MIXTO|MASCULINO|FEMENINO))?$",
                         line, re.I)
        if block:
            division = TD_DIVISIONS[block.group("division").upper()]
            continue
        m = ACUM_3D_ROW.match(line)
        if not m or division is None:
            continue
        tokens = [int(t) for t in m.group("rest").split()]
        scores, i = [], 0
        while i < len(tokens) and len(scores) < 5:     # jornada = 0 (una cifra) o puntos, puesto, clasificación
            if tokens[i] == 0:
                scores.append(0)
                i += 1
            else:
                scores.append(tokens[i])
                i += 3
        scores += [0] * (5 - len(scores))
        rows.append({"archer_name": m.group("name").strip(), "division_name": division,
                     **{f"jornada_{k}": v for k, v in enumerate(scores, start=1)}})
    if not rows:
        raise ValueError(f"No se encontró ninguna fila en {pdf_path}.")
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------------------------
# Lectura conjunta: fechas, clubes conocidos, cruce con las ligas acumuladas
# ---------------------------------------------------------------------------------------------
DATES_COLUMNS = ["file", "date", "note"]


def load_dates_table(path):
    """{archivo: fecha} de competition_dates.xlsx (la rellena la administradora)."""
    if not path.exists():
        return {}
    table = pd.read_excel(path)
    table = table.dropna(subset=["file", "date"])
    return {str(r.file): pd.Timestamp(r.date).date() for r in table.itertuples()}


def write_dates_template(path, files_without_date):
    """Añade al Excel las competiciones sin fecha para rellenarlas (sin tocar las ya rellenas)."""
    current = pd.read_excel(path) if path.exists() else pd.DataFrame(columns=DATES_COLUMNS)
    new = [f for f in files_without_date if f not in set(current["file"].astype(str))]
    if new:
        extra = pd.DataFrame({"file": new, "date": None, "note": "fecha no indicada en el PDF"})
        pd.concat([current, extra], ignore_index=True)[DATES_COLUMNS].to_excel(path, index=False)
    return new


def _series_number(title):
    match = re.search(r"(\d)\D{0,4}(?:TIRADA|JORNADA)", title, re.I)   # pypdf 6 escribe la ª como “
    return int(match.group(1)) if match else None


def _loose(name):
    """Nombre comparable: sin acentos, 'ª', '`' ni espacios (algunas versiones de pypdf rompen las tildes)."""
    return fold(re.sub(r"[ªº`]", "", name)).replace(" ", "")


def _match_sala(df, accumulated, number):
    """Empareja cada fila de la tirada con su fila de la liga acumulada.

    Exacto por nombre sin tildes ni espacios y división; si no, aproximado (parecido >= 0,85) solo
    entre filas con el mismo total de puntos. Devuelve ({fila de df: fila de accumulated}, nº aproximados).
    """
    column = f"tirada_{number}"
    acc = [(i, _loose(r.archer_name), r.division_name, getattr(r, column))
           for i, r in enumerate(accumulated.itertuples()) if pd.notna(getattr(r, column))]
    taken, matches, approximate = set(), {}, 0
    rows = [(i, _loose(r.archer_name), r.division_name, r.total_score) for i, r in enumerate(df.itertuples())]
    for i, name, division, total in rows:                       # primero los exactos
        for j, other, other_division, value in acc:
            if j not in taken and other == name and other_division == division:
                matches[i] = j
                taken.add(j)
                break
    for i, name, division, total in rows:                       # después los aproximados con el mismo total
        if i in matches:
            continue
        options = sorted(((difflib.SequenceMatcher(None, name, other).ratio(), j)
                          for j, other, other_division, value in acc
                          if j not in taken and other_division == division and value == total),
                         reverse=True)
        if options and options[0][0] >= 0.85 and (len(options) == 1 or options[0][0] > options[1][0]):
            matches[i] = options[0][1]
            taken.add(options[0][1])
            approximate += 1
    return matches, approximate


def _cross_check_sala(df, number, accumulated):
    """Compara los totales con la liga acumulada; devuelve (coinciden, distintos, sin fila, aproximados)."""
    if number is None or f"tirada_{number}" not in accumulated:
        return None
    matches, approximate = _match_sala(df, accumulated, number)
    column = accumulated[f"tirada_{number}"]
    same = sum(df.iloc[i]["total_score"] == column.iloc[j] for i, j in matches.items())
    different = len(matches) - int(same)
    missing = int(column.notna().sum()) - len(matches)
    return int(same), different, missing, approximate


def _cross_check_3d(df, number, accumulated):
    if number is None or f"jornada_{number}" not in accumulated:
        return None
    index = {(fold(r.archer_name), r.division_name): r.total_score for r in df.itertuples()}
    same = different = missing = 0
    for r in accumulated.itertuples():
        value = getattr(r, f"jornada_{number}")
        if not value:
            continue
        found = index.get((fold(r.archer_name), r.division_name))
        if found is None:
            missing += 1
        elif found == value:
            same += 1
        else:
            different += 1
    return same, different, missing


def _fill_clubs_from_accumulated(df, accumulated, number):
    """Club de las tiradas de sala (el PDF no lo trae) tomado de la fila emparejada de la liga acumulada."""
    matches, _ = _match_sala(df, accumulated, number)
    df["club_name"] = [accumulated["club_name"].iloc[matches[i]] if i in matches else None
                       for i in range(len(df))]
    return int(df["club_name"].notna().sum())


def read_federation_pdfs(federation_paths, accumulated_paths, dates_path, clubs_seen=()):
    """Lee los PDF de la Federación; devuelve (entradas, avisos, fechas_que_faltan).

    entradas: [{path, df, lines, unparsed, skipped}] igual que los demás lectores.
    avisos: textos informativos (cruces con la liga acumulada, clubes tomados de ella...).
    """
    register_clubs(clubs_seen)
    dates = load_dates_table(dates_path)
    kinds = {p: detect_federation_format(p) or detect_3d_format(p) for p in federation_paths}
    # primero el formato con club delimitado (aire libre) para conocer los clubes antes de separar
    ordered = sorted(federation_paths, key=lambda p: kinds[p] != AIRE_MANUAL)
    accumulated_sala = accumulated_3d = None
    for path in accumulated_paths:
        if is_liga_sala_acumulada(path):
            accumulated_sala = read_liga_sala_acumulada(path)
        elif is_liga_3d_acumulada(path):
            accumulated_3d = read_liga_3d_acumulada(path)
    if accumulated_sala is not None:
        register_clubs(accumulated_sala["club_name"])

    inputs, notices, missing_dates = [], [], []
    for path in ordered:
        df, lines, unparsed = READERS[kinds[path]](path, dates)
        if kinds[path] == AIRE_MANUAL:
            register_clubs(df["club_name"])
        title, _, date = next(iter(lines))
        if date is None:
            missing_dates.append(path.name)
        number = _series_number(title)
        if kinds[path] == SALA_TIRADA and accumulated_sala is not None:
            result = _cross_check_sala(df, number, accumulated_sala)
            if result:
                notices.append(f"{path.name}: totales frente a la liga acumulada: {result[0]} coinciden, "
                               f"{result[1]} distintos, {result[2]} de la acumulada sin fila en la tirada "
                               f"({result[3]} emparejados por nombre aproximado y mismo total)")
            filled = _fill_clubs_from_accumulated(df, accumulated_sala, number)
            notices.append(f"{path.name}: club tomado de la liga acumulada en {filled} de {len(df)} filas")
        if kinds[path] in (TD_JORNADA, TD_BOSQUE) and accumulated_3d is not None:
            result = _cross_check_3d(df, number, accumulated_3d)
            if result:
                notices.append(f"{path.name}: totales frente a la liga 3D acumulada: {result[0]} coinciden, "
                               f"{result[1]} distintos, {result[2]} de la acumulada sin fila en la jornada")
        inputs.append({"path": path, "df": df, "lines": lines, "unparsed": unparsed,
                       "skipped": df.attrs.get("skipped", [])})
    return inputs, notices, missing_dates
