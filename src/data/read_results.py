"""Apartado 1b - Capa Raw: lectura de PDF de resultados ("Clasificación por Clase y División")."""

import re

import pandas as pd
from pypdf import PdfReader

RESULTS_MARKER = "Clasificación por Clase y División"

# Título de cada bloque: "Recurvo - Sub 18 Hombre"
SECTION_PATTERN = re.compile(r"^(Recurvo|Compuesto|Desnudo|Tradicional|Longbow) - (.+)$")

# Fila de arquero. Puesto, sesión-diana+turno, nombre, categoría, club y dos rondas con
# "puntos/posición" en ancho fijo (3 y 2 caracteres), por eso pueden aparecer pegadas.
RESULT_ROW_PATTERN = re.compile(
    r"^(?P<position>\d+) (?P<session>\d)- ?(?P<start_target>\d+)(?P<turn_letter>[A-D])"
    r"(?P<archer_name>.+?) (?P<cat>\d+) (?P<club_code>\d+) (?P<club_name>.+?) "
    r"(?P<round1_score>[ \d]{3})/(?P<round1_rank>[ \d]{2})"
    r"(?P<round2_score>[ \d]{3})/(?P<round2_rank>[ \d]{2})"
    r"(?P<total_score>\d+) (?P<tiebreak_1>\d+) (?P<tiebreak_2>\d+)$")
# Misma fila cuando la versión de pypdf separa los campos con espacios ("1- 4D NOMBRE",
# "266/ 1 271/ 1 537"); los grupos tienen los mismos nombres que en RESULT_ROW_PATTERN.
RESULT_ROW_PATTERN_SPACED = re.compile(
    r"^(?P<position>\d+) (?P<session>\d)- ?(?P<start_target>\d+)(?P<turn_letter>[A-D]) +"
    r"(?P<archer_name>.+?) (?P<cat>\d+) (?P<club_code>\d+) (?P<club_name>.+?) +"
    r"(?P<round1_score>\d+)/ ?(?P<round1_rank>\d+) +"
    r"(?P<round2_score>\d+)/ ?(?P<round2_rank>\d+) +"
    r"(?P<total_score>\d+) (?P<tiebreak_1>\d+) (?P<tiebreak_2>\d+)$")
ROW_START = re.compile(r"^\d+ \d- ")

NUMERIC_COLS = ["position", "session", "start_target", "round1_score", "round1_rank",
                "round2_score", "round2_rank", "total_score", "tiebreak_1", "tiebreak_2"]


def is_results_pdf(pdf_path):
    """True si la primera página es un listado de resultados y no hojas de puntuación."""
    first_page = PdfReader(str(pdf_path)).pages[0].extract_text()
    return RESULTS_MARKER in first_page


def read_results(pdf_path):
    """Lee el PDF y devuelve (resultados, cabeceras de competición, líneas sin interpretar).

    La línea "Jueces:" no se guarda: contiene nombres de personas que no hacen falta.
    """
    rows, unparsed = [], []
    competition_lines = set()
    for page_number, page in enumerate(PdfReader(str(pdf_path)).pages, start=1):
        lines = page.extract_text().splitlines()
        if len(lines) < 6:
            raise ValueError(f"Página {page_number}: formato inesperado ({len(lines)} líneas).")
        competition_lines.add(tuple(lines[:4]))     # nombre, organizador, lugar, fecha

        section = None
        for line in lines[5:]:
            match = SECTION_PATTERN.match(line.strip())
            if match:
                section = match.groups()
                continue
            match = RESULT_ROW_PATTERN.match(line) or RESULT_ROW_PATTERN_SPACED.match(line)
            if match and section:
                rows.append({"source_page": page_number, "division_name": section[0],
                             "class_sex": section[1], **match.groupdict()})
            elif ROW_START.match(line):
                unparsed.append(line)

    if not rows:
        raise ValueError(f"No se encontró ninguna fila de resultados en {pdf_path}.")
    df = pd.DataFrame(rows)
    df[NUMERIC_COLS] = df[NUMERIC_COLS].astype(int)
    df["archer_name"] = df["archer_name"].str.strip()
    return df.drop(columns="cat"), competition_lines, unparsed
