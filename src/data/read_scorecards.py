"""Apartado 1 - Capa Raw: lectura de las hojas de puntuación de un PDF."""

import re

import pandas as pd
from pypdf import PdfReader

# Fila de diana: nº de diana, 3 flechas, suma, acumulado, nº de 6 y nº de 5
SCORECARD_ROW_PATTERN = re.compile(r"(\d+) ([\dM]) ([\dM]) ([\dM]) (\d+) (\d+) (\d+) (\d+)")
# Fila de totales de la hoja: total, nº de 6 y nº de 5
SCORECARD_TOTAL_PATTERN = re.compile(r"Total (\d+) (\d+) (\d+)")


def read_scorecards(pdf_path):
    """Lee el PDF y devuelve (cabeceras, filas de dianas, datos de competición).

    Las flechas se conservan como texto para no perder la 'M' (fallo).
    """
    reader = PdfReader(str(pdf_path))
    headers, arrows = [], []
    competition_lines = set()    # (nombre, lugar y fechas) repetidos en cada hoja

    for page_number, page in enumerate(reader.pages, start=1):
        lines = page.extract_text().splitlines()
        if len(lines) < 9:
            raise ValueError(f"Página {page_number}: formato inesperado ({len(lines)} líneas).")

        competition_lines.add((lines[2], lines[3]))
        division, sex = lines[7].split()          # p. ej. "R M"

        # Totales impresos de la hoja (None en hojas en blanco) / Printed totals
        total_match = next((m for m in map(SCORECARD_TOTAL_PATTERN.fullmatch, lines) if m), None)

        headers.append({
            "page": page_number,
            "scorecard_code": lines[1],
            "archer": lines[4].split(":", 1)[1].strip(),
            "region": lines[5].split(":", 1)[1].strip(),
            "target_group": lines[6],
            "division_code": division,
            "sex_code": sex,
            "sheet_total": int(total_match.group(1)) if total_match else None,
            "sheet_n6": int(total_match.group(2)) if total_match else None,
            "sheet_n5": int(total_match.group(3)) if total_match else None,
        })

        # Filas de dianas, numeradas por orden de aparición (= orden de tiro)
        row_order = 0
        for line in lines:
            match = SCORECARD_ROW_PATTERN.fullmatch(line)
            if match:
                row_order += 1
                target, a1, a2, a3, target_sum, cumulative, n6, n5 = match.groups()
                arrows.append({
                    "page": page_number, "row_order": row_order, "target": int(target),
                    "arrow_1": a1, "arrow_2": a2, "arrow_3": a3,
                    "target_sum": int(target_sum), "cumulative": int(cumulative),
                    "n6": int(n6), "n5": int(n5),
                })

    headers_df = pd.DataFrame(headers)
    arrows_df = pd.DataFrame(arrows)
    headers_df["has_scores"] = headers_df["page"].isin(arrows_df["page"])
    return headers_df, arrows_df, competition_lines
