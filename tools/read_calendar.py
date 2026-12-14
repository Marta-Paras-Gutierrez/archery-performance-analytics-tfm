"""Lee calendarios de competiciones en PDF (RFETA y Federación Cántabra) y los vuelca a un Excel para revisar.

Uso (desde la raíz):  python tools/read_calendar.py ruta/calendario1.pdf [ruta/calendario2.pdf ...]
Escribe data/reference/calendar.xlsx. Si ya existe, conserva las filas con reviewed = «sí» y renueva el resto.
Revisión: abrir el Excel, corregir fechas/sede/estado y poner «sí» en la columna reviewed.
Los avisos (fecha supuesta, día inexistente, aplazada) quedan en la columna warnings y en el registro.
"""

import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd   # noqa: E402

from src.data import read_calendar   # noqa: E402
from src.log import setup_logging    # noqa: E402

logger = logging.getLogger(__name__)
OUT = ROOT / "data" / "reference" / "calendar.xlsx"


def main(paths):
    setup_logging(verbose=False)
    if not paths:
        logger.error("Indica al menos un PDF de calendario")
        return 1
    new = []
    for p in paths:
        try:
            new += read_calendar.read_calendar(Path(p))
        except (ValueError, OSError) as exc:
            logger.error(f"{p}: {exc}")
    if not new:
        return 1
    existing = pd.read_excel(OUT).fillna("").to_dict("records") if OUT.exists() else []
    rows = read_calendar.merge_events(existing, new)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=read_calendar.COLUMNS).to_excel(OUT, index=False)
    flagged = sum(1 for r in rows if r.get("warnings"))
    logger.info(f"{OUT.name}: {len(rows)} filas, {flagged} con aviso; revisar y marcar reviewed = «sí»")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
