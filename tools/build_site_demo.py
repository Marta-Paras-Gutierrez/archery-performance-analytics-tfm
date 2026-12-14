"""Prepara la carpeta del prototipo HTML para publicarla como página estática (datos ficticios).

Uso: python tools/build_site_demo.py [carpeta_de_salida]   (por defecto, site_demo/)
Copia solo lo necesario y deja fuera datos_reales.js, y las pruebas (el escudo ya no forma parte del repositorio: se inserta al generar el acta).
"""

import logging
import shutil
import sys
from pathlib import Path

logger = logging.getLogger("build_site_demo")
SRC = Path(__file__).resolve().parent.parent / "docs" / "mockup" / "prototipo"
FILES = ["index.html", "styles.css", "data.js", "target.js", "bracket.js", "real.js", "app.js", "sw.js", "manifest.webmanifest", "assets/icon-192.png", "assets/icon-512.png"]


def build(out):
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for name in FILES:
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SRC / name, out / name)
    # el HTML pide datos_reales.js como opcional: se deja un archivo vacío para que no dé error de carga
    (out / "datos_reales.js").write_text("// sin datos reales en la versión publicada\n", encoding="utf-8")
    logger.info("página preparada en %s (%d archivos)", out, len(list(out.iterdir())))
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    build(sys.argv[1] if len(sys.argv) > 1 else "site_demo")
