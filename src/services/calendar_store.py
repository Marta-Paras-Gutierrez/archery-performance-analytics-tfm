"""Calendario de competiciones guardado en Excel: lectura, guardado y consultas (solo las filas revisadas se publican)."""

import logging
from datetime import date
from urllib.parse import quote_plus

import pandas as pd

from src.data.read_calendar import COLUMNS

logger = logging.getLogger(__name__)
STATUS_LABELS = {"ok": "", "postponed": "Aplazada", "venue_changed": "Sede cambiada", "cancelled": "Anulada"}
TYPE_LABELS = {"indoor": "Sala", "outdoor": "Aire libre", "3d": "3D", "field": "Campo", "": ""}


def load(path):
    """Lee el Excel; si no existe devuelve una tabla vacía con las columnas esperadas."""
    if not path.exists():
        return pd.DataFrame(columns=COLUMNS)
    df = pd.read_excel(path).fillna("")
    for col in COLUMNS:
        if col not in df.columns:
            df[col] = ""
    return df[COLUMNS]


def save(df, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_excel(path, index=False)
    logger.info(f"Calendario guardado: {len(df)} filas en {path.name}")


def published(df):
    return df[df["reviewed"].astype(str) == "sí"]


def upcoming(df, today=None):
    today = (today or date.today()).isoformat()
    pub = published(df)
    return pub[pub["end_date"].astype(str) >= today].sort_values("start_date")


def past(df, today=None):
    """Competiciones publicadas ya terminadas, las más recientes primero."""
    today = (today or date.today()).isoformat()
    pub = published(df)
    return pub[pub["end_date"].astype(str) < today].sort_values("start_date", ascending=False)


def changes(df, today=None):
    """Próximas competiciones publicadas con cambio de sede, aplazadas o anuladas."""
    up = upcoming(df, today)
    return up[up["status"] != "ok"]


def maps_url(venue, place=""):
    query = ", ".join(x for x in (str(venue).strip(), str(place).strip()) if x)
    return f"https://www.google.com/maps/search/?api=1&query={quote_plus(query)}" if query else ""
