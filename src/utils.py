"""Funciones compartidas por varios módulos."""

import logging
import pandas as pd

logger = logging.getLogger(__name__)


def save_excel(tables, path, append=False):
    """Guarda {nombre_hoja: DataFrame} en un Excel; append=True conserva las demás hojas."""
    if append and path.exists():
        writer = pd.ExcelWriter(path, engine="openpyxl", mode="a", if_sheet_exists="replace")
    else:
        writer = pd.ExcelWriter(path, engine="openpyxl")
    with writer:
        for name, table in tables.items():
            table.to_excel(writer, sheet_name=name, index=False)
    logger.info(f"Guardado: {path.name}")
