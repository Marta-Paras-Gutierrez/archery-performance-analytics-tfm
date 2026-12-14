"""Notebook 01 - Registro de fuentes de datos, competición y reglamentos."""

import logging
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from src.utils import save_excel

logger = logging.getLogger(__name__)

# URL de la competición en Ianseo (no figura en el PDF) / Competition URL, not in the PDF
IANSEO_COMPETITION_URL = "https://ianseo.net/Details.php?toId=28634"   # solo en source_pages

FEDERATION_RESULTS_URL = "https://arcocantabria.es/resultados-de-competiciones/"
FEDERATION_LEGAL_URL = "https://arcocantabria.es/aviso-legal/"

WA_BASE_URL = ("https://extranet.worldarchery.sport/documents/index.php/"
               "Rules/Rule_Book_versions/2026-01-27/")


def build_source_tables():
    """Inventario de fuentes, páginas localizadas y reglamentos oficiales."""
    sources_df = pd.DataFrame([
        {"source": "RFETA", "type": "Official results",
         "purpose": "Competitions, rankings and classifications", "status": "Pending exploration"},
        {"source": "Ianseo", "type": "Competition results",
         "purpose": "Results, participants and detailed scores", "status": "Used: Spanish Field Championship 2026"},
        {"source": "World Archery", "type": "Official regulations",
         "purpose": "Rules, divisions, categories and scoring systems", "status": "Book 2 downloaded"},
        {"source": "Federación Cántabra de Tiro con Arco", "type": "Official regional results (PDF)",
         "purpose": "Liga de Sala, Liga de Aire Libre, 3D y campeonatos de Cantabria",
         "status": "Used: PDF downloaded manually for personal use (see source_pages)"},
        {"source": "Todo Clasificaciones", "type": "Complementary results",
         "purpose": "Locate Spanish rankings and competition results", "status": "Pending exploration"},
        {"source": "User input", "type": "Application data",
         "purpose": "Training sessions, arrow scores and equipment", "status": "Not implemented"},
    ])
    source_pages_df = pd.DataFrame([
        {"source": "RFETA", "url": "https://live.rfeta.es/",
         "content": "Competition results and classifications", "status": "Page located"},
        {"source": "RFETA", "url": "https://clasificaciones.rfeta.es/2026/raus.php",
         "content": "RAUS indoor season rankings (2025-2026)", "status": "Page located"},
        {"source": "Federación Cántabra de Tiro con Arco", "url": FEDERATION_RESULTS_URL,
         "content": "Results of Cantabrian competitions (PDF)",
         "status": "Terms reviewed (Aviso Legal v3.0, 10/03/2021): download and storage allowed for "
                   "personal use only; distribution, modification or public communication and links "
                   "to the site need written permission. No automatic download. Permission pending."},
        {"source": "Ianseo", "url": IANSEO_COMPETITION_URL,
         "content": "Competition information and scoring sheets", "status": "Page located"},
    ])
    rulebooks_df = pd.DataFrame([
        {"organization": "World Archery", "document": "Book 2 - Events", "version": "2026-01-27",
         "scope": "Competition formats and event rules",
         "url": WA_BASE_URL + "EN-Book_2_-_2026-01-27_Version.pdf"},
        {"organization": "World Archery", "document": "Book 3 - Target Archery", "version": "2026-01-27",
         "scope": "Outdoor and indoor target archery",
         "url": WA_BASE_URL + "EN-Book_3_-_2026-01-27_Version.pdf"},
        {"organization": "World Archery", "document": "Book 4 - Field and 3D Archery", "version": "2026-01-27",
         "scope": "Field and 3D archery",
         "url": WA_BASE_URL + "EN-Book_4_-_2026-01-27_Version.pdf"},
    ])
    return {"data_sources": sources_df, "source_pages": source_pages_df, "rulebooks": rulebooks_df}


SOURCE_COLUMNS = ["source", "competition", "url", "document", "retrieved_at", "format", "pages"]


def build_competition_sources(sources_path, legacy_csv, scorecard_files):
    """Procedencia de las competiciones con hojas de puntuación, una fila por documento.

    scorecard_files: lista de (nombre de la competición, ruta del PDF, nº de páginas).
    Se conservan los registros ya existentes (así no cambia la fecha de adquisición al volver
    a ejecutar) y solo se añaden los documentos nuevos. La URL de un documento nuevo queda
    vacía: no figura en el PDF y no se inventa; puede rellenarse a mano en sources.xlsx.
    """
    table = pd.DataFrame(columns=SOURCE_COLUMNS)
    if sources_path.exists():
        with pd.ExcelFile(sources_path) as workbook:
            if "competition_sources" in workbook.sheet_names:
                table = workbook.parse("competition_sources")
    elif legacy_csv.exists():
        logger.info("Registro de la competición migrado desde el CSV anterior.")
        table = pd.read_csv(legacy_csv, encoding="utf-8-sig")

    new_rows = []
    for name, pdf_path, n_pages in scorecard_files:
        if Path(pdf_path).name in set(table["document"]):
            logger.info(f"Registro existente conservado: {Path(pdf_path).name}")
            continue
        logger.info(f"Registro nuevo: {Path(pdf_path).name}")
        new_rows.append({"source": "PDF de hojas de puntuación", "competition": name, "url": None,
                         "document": Path(pdf_path).name,
                         "retrieved_at": datetime.now(timezone.utc).isoformat(),
                         "format": "PDF", "pages": n_pages})
    if new_rows:
        table = pd.concat([table, pd.DataFrame(new_rows)], ignore_index=True)
    return table


def save_sources(tables, sources_path):
    """Guarda las tablas en sources.xlsx sin borrar otras hojas que ya contenga."""
    save_excel(tables, sources_path, append=True)


def download_rulebook(rulebooks_df, document, raw_dir):
    """Descarga un reglamento a la capa Raw si todavía no existe."""
    url = rulebooks_df.loc[rulebooks_df["document"] == document, "url"].iloc[0]
    path = raw_dir / f"world_archery_{document.split(' - ')[0].lower().replace(' ', '_')}_2026-01-27.pdf"

    if path.exists():
        logger.info(f"El documento ya existe: {path.name}")
        return path
    try:
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        if not response.content.startswith(b"%PDF"):
            raise ValueError("La respuesta no parece un PDF.")
        path.write_bytes(response.content)
        logger.info(f"Descargado: {path.name} ({path.stat().st_size:,} bytes)")
        return path
    except (requests.RequestException, OSError, ValueError) as error:
        logger.warning(f"Descarga fallida: {error}")
        logger.info(f"URL registrada: {url}")
        return None
