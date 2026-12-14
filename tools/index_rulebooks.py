"""Indexa los libros del reglamento de World Archery para el asistente normativo.

Uso (desde la raíz del proyecto):  python tools/index_rulebooks.py
  --purgar    además elimina de la base los fragmentos que ya no corresponden a ningún PDF o están repetidos
Deja los PDF de los libros en data/rulebooks/ (no se suben al repositorio) y la clave de Gemini en
el archivo .env (GEMINI_API_KEY=...). No hace falta escribir el título ni el idioma de cada libro.
"""

import logging
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv
    import langchain_chroma  # noqa: F401
    import langchain_google_genai  # noqa: F401
    import langchain_text_splitters  # noqa: F401
except ImportError as error:
    raise SystemExit(f"Falta una librería: {error.name}. Instálala con: pip install -r requirements-assistant.txt")

from src.assistant.indexing import build_chunks, indexar   # noqa: E402
from src.log import setup_logging                         # noqa: E402

logger = logging.getLogger(__name__)

CARPETA_LIBROS = ROOT / "data" / "rulebooks"
CARPETA_CHROMA = ROOT / "data" / "chroma_rulebooks"


def main():
    setup_logging(verbose="--verbose" in sys.argv)
    load_dotenv(ROOT / ".env")
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("Falta GEMINI_API_KEY en el archivo .env")
    if not list(CARPETA_LIBROS.glob("*.pdf")):
        raise SystemExit(f"No hay PDF en {CARPETA_LIBROS}")
    logger.info("[1/2] Detección y troceado de los libros")
    try:
        libros, fragmentos = build_chunks(CARPETA_LIBROS)
    except ValueError as error:
        raise SystemExit(f"Error: {error}")
    logger.info("[2/2] Indexación en ChromaDB")
    indexar(libros, fragmentos, CARPETA_CHROMA, api_key, purgar="--purgar" in sys.argv)


if __name__ == "__main__":
    main()
