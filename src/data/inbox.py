"""Apartado 0 - Bandeja de entrada: clasifica los PDF de data/raw/ por su contenido.

Los nombres de archivo cambian de una competición a otra, así que el tipo de documento se
deduce del texto de la primera página y no del nombre ni de la carpeta.
"""

import re

from pypdf import PdfReader

from src.data.read_archeryreg import is_archeryreg_results_pdf
from src.data.read_federation import (detect_3d_format, detect_federation_format,
                                      is_liga_3d_acumulada, is_liga_sala_acumulada)
from src.data.read_results import RESULTS_MARKER

SCORECARDS, RESULTS, ARCHERYREG, OTHER = "scorecards", "results", "results_archeryreg", "other"
FEDERATION = "federation"      # resultados de la Federación Cántabra (sala, aire libre manual, 3D)
ACCUMULATED = "accumulated"    # ligas acumuladas: validan las tiradas, no se cargan como competición
BRACKETS = "brackets"          # eliminatorias y equipos: reconocidos, sin lector todavía (extra)
REFERENCE = "reference"        # libros de reglas: documentos de referencia, no resultados


def classify_pdf(pdf_path):
    """Devuelve SCORECARDS, RESULTS, ARCHERYREG u OTHER (reglamentos, PDF ilegibles, formatos nuevos)."""
    try:
        text = PdfReader(str(pdf_path)).pages[0].extract_text()
    except Exception:           # PDF dañado o protegido: se informa como "otro"
        return OTHER
    lines = text.splitlines()
    if "Effective from" in text and re.search(r"\bBook \d\b", text):
        return REFERENCE
    if RESULTS_MARKER in text:
        return RESULTS
    if is_archeryreg_results_pdf(pdf_path):      # tabla "Pos. Lic. Atleta Club ... Total X 10"
        return ARCHERYREG
    # Hoja de puntuación: "Arquero: ..." y "P/A/C: ..." en las primeras líneas
    if any(line.startswith("Arquero:") for line in lines[:8]) and \
            any(line.startswith("P/A/C:") for line in lines[:8]):
        return SCORECARDS
    if detect_federation_format(pdf_path) or detect_3d_format(pdf_path):
        return FEDERATION
    if is_liga_sala_acumulada(pdf_path) or is_liga_3d_acumulada(pdf_path):
        return ACCUMULATED
    upper = text.upper()
    if "EQUIPOS" in lines[0].upper() or "SEMIFINAL" in upper or \
            (any(txt.strip().startswith("Pos. Lic. Atleta Club") for txt in lines) and "Elaborado con Archery Reg" in text
             and "Total" not in text):
        return BRACKETS
    return OTHER


def scan_inbox(folder):
    """Clasifica todos los PDF de la carpeta (y subcarpetas) -> {tipo: [rutas]}."""
    found = {SCORECARDS: [], RESULTS: [], ARCHERYREG: [], FEDERATION: [], ACCUMULATED: [],
             BRACKETS: [], REFERENCE: [], OTHER: []}
    for path in sorted(folder.rglob("*.pdf")):
        found[classify_pdf(path)].append(path)
    return found
