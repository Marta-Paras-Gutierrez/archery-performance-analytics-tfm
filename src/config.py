"""Configuración del proyecto: rutas, librerías necesarias y carpetas."""

# Comprobar librerías sin importarlas / Check libraries without importing them
import logging
import os
from importlib.util import find_spec
from pathlib import Path

logger = logging.getLogger(__name__)

# Raíz del proyecto (src/config.py -> src -> raíz). Si el paquete está instalado en otro sitio, la variable
# de entorno ARCHERY_HOME indica dónde están data/, models/ y logs/.
PROJECT_ROOT = Path(os.environ.get("ARCHERY_HOME") or Path(__file__).resolve().parent.parent)

# Modo demostración (python main.py --demo): trabaja en data_demo/, con la misma estructura que
# data/. Sus PDF (data_demo/raw/) son ficticios y se suben al repositorio; el resto se genera.
DEMO = os.environ.get("ARCHERY_DEMO") == "1"

DATA_DIR = PROJECT_ROOT / ("data_demo" if DEMO else "data")
RAW_DIR = DATA_DIR / "raw"              # Datos originales / Original data
SILVER_DIR = DATA_DIR / "silver"        # Datos limpios / Clean data
GOLD_DIR = DATA_DIR / "gold"            # Datos procesados / Processed data
REFERENCE_DIR = DATA_DIR / "reference"  # Referencias / Reference data
PRIVATE_DIR = DATA_DIR / "private"      # Datos sensibles, fuera del repositorio / Sensitive data

SOURCES_PATH = REFERENCE_DIR / "sources.xlsx"   # Inventario de fuentes / Source inventory
LEGACY_SOURCES_CSV = REFERENCE_DIR / "competition_sources.csv"   # versión anterior del notebook 01
ALIASES_PATH = REFERENCE_DIR / "club_aliases.xlsx"         # nombre oficial de cada club (editable)
DATES_PATH = REFERENCE_DIR / "competition_dates.xlsx"   # fechas que el PDF no trae (la rellena la administradora)
CALENDAR_PATH = REFERENCE_DIR / "calendar.xlsx"   # calendario de competiciones leído del PDF y revisado por la administradora
NOT_LOADED_PATH = PRIVATE_DIR / "rows_not_loaded.xlsx"      # filas omitidas con su motivo (tiene nombres)
REGISTRY_PATH = PRIVATE_DIR / "archer_registry.xlsx"   # nombre <-> archer_id
DB_PATH = DATA_DIR / "archery.db"               # Base de datos SQLite / SQLite database

# Puntuación máxima por ronda (flechas x 10; la X vale 10 al sumar): sala 30 x 10, aire libre 36 x 10
MAX_ROUND_SCORE = {"indoor": 300, "outdoor": 360}

# nombre para importar : nombre para instalar con pip
REQUIRED_PACKAGES = {
    "pandas": "pandas",
    "pypdf": "pypdf",
    "openpyxl": "openpyxl",
    "requests": "requests",
}


def check_libraries():
    """Detiene la ejecución si falta alguna librería / Stop if a library is missing."""
    missing = [pip_name for module, pip_name in REQUIRED_PACKAGES.items()
               if find_spec(module) is None]
    if missing:
        raise SystemExit("Faltan librerías. Instalar con:\n"
                         f"    pip install {' '.join(missing)}")
    logger.info("Librerías necesarias: OK")


def create_folders():
    """Crea las carpetas de datos que no existan / Create missing data folders."""
    for folder in [RAW_DIR, SILVER_DIR, GOLD_DIR, REFERENCE_DIR, PRIVATE_DIR]:
        folder.mkdir(parents=True, exist_ok=True)
