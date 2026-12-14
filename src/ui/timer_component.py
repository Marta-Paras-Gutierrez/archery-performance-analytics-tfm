"""Cronómetro de tanda y cronómetro libre como página HTML autónoma dentro de Streamlit.

Todo el reloj corre en el navegador (Streamlit no puede dar pitidos ni contar décimas); no hay nada que guardar en el servidor.
"""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

HTML_PATH = Path(__file__).resolve().parent / "timer_frontend" / "timer.html"


def html():
    return HTML_PATH.read_text(encoding="utf-8")


def show(height=1100):
    """Dibuja el cronómetro. Devuelve False si este Streamlit no puede incrustar HTML."""
    try:
        import streamlit.components.v1 as components
        components.html(html(), height=height, scrolling=True)
        return True
    except Exception as exc:        # sin Streamlit real (pruebas)
        logger.warning("cronómetro no disponible: %s", exc)
        return False
