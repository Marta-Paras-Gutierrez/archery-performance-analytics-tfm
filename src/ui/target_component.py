"""Diana táctil como componente de Streamlit (HTML + target.js, sin compilar nada).

target_input(...) devuelve el último toque {label, x, y, spot, n} o None. Cada toque trae un n único: la pantalla lo compara con
el último que ya usó para no anotar dos veces la misma flecha cuando Streamlit repite el valor en las siguientes ejecuciones.
"""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

FRONTEND = Path(__file__).resolve().parent / "target_frontend"
_component = None


def available():
    """True si este Streamlit puede cargar componentes propios."""
    return _load() is not None


def _load():
    global _component
    if _component is None:
        try:
            import streamlit.components.v1 as components
            _component = components.declare_component("target_input", path=str(FRONTEND))
        except Exception as exc:       # sin Streamlit real (pruebas) o versión sin componentes: se usa solo el teclado
            logger.warning("diana táctil no disponible: %s", exc)
            _component = False
    return _component or None


def target_input(face, arrows, disabled, key):
    """arrows: [{x, y, spot, cur}] con las flechas ya anotadas (cur = tanda en curso). None si no hay toque o no hay componente."""
    component = _load()
    if component is None:
        return None
    return component(face=face, arrows=arrows, disabled=bool(disabled), key=key, default=None)
