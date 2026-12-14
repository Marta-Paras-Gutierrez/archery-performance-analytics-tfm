"""Flujo de anotación de una tirada, flecha a flecha: tanda en curso, tandas completas, deshacer y tanda extra.

Es lógica pura (sin Streamlit) para poder probarla. El borrador (draft) es un dict que la pantalla guarda en la sesión:
  format, face, distance, per_end, day, ends, current, extra_mode
Cada tanda completa es {"arrows": [etiquetas finales], "shots": [flechas originales con x, y y diana], "extra": bool}.
"""

import logging

from src.services import scoring

logger = logging.getLogger(__name__)


def new_draft(fmt, face, distance, per_end, day):
    return {"format": fmt, "face": face, "distance": distance, "per_end": per_end, "day": str(day), "ends": [], "current": [], "extra_mode": False}


def committed(draft):
    """Flechas ya anotadas en la parte oficial."""
    return sum(len(e["arrows"]) for e in scoring.official(draft["ends"]))


def locked(draft):
    """La parte oficial está completa y no se ha pedido una tanda extra."""
    need = scoring.FORMATS[draft["format"]]["arrows"]
    return need is not None and committed(draft) >= need and not draft["extra_mode"]


def start_extra(draft):
    need = scoring.FORMATS[draft["format"]]["arrows"]
    if need is not None and committed(draft) >= need:
        draft["extra_mode"] = True


def add_arrow(draft, label, point=None):
    """Anota una flecha (teclado: solo la etiqueta; diana: con x, y y diana). Devuelve False si el teclado está bloqueado."""
    if draft["format"] in scoring.NO_X_FORMATS and label == "X":
        label = "10"                                   # sala: no hay X, es un 10
    if locked(draft) or label not in scoring.labels_for(draft["face"], draft["format"]):
        return False
    shot = {"label": label}
    if point:
        shot.update(x=round(point["x"], 1), y=round(point["y"], 1), spot=point.get("spot", 0))
    draft["current"].append(shot)
    if len(draft["current"]) == draft["per_end"]:
        need = scoring.FORMATS[draft["format"]]["arrows"]
        extra = need is not None and committed(draft) >= need
        resolved = scoring.resolve_spots(draft["face"], draft["current"])
        draft["ends"].append({"arrows": [r["label"] for r in resolved], "shots": [dict(s) for s in draft["current"]], "extra": extra})
        draft["current"] = []
        if extra:
            draft["extra_mode"] = False
    return True


def undo(draft):
    """Quita la última flecha anotada; si la tanda en curso está vacía, reabre la última tanda completa sin su última flecha."""
    if draft["current"]:
        draft["current"].pop()
        return True
    if not draft["ends"]:
        return False
    last = draft["ends"].pop()
    shots = last.get("shots") or [{"label": a} for a in last["arrows"]]
    draft["current"] = [dict(s) for s in shots[:-1]]
    draft["extra_mode"] = bool(last.get("extra"))
    return True


def current_view(draft):
    """Flechas de la tanda en curso tal como se muestran: de mayor a menor, con las repetidas en una diana del triple como M."""
    resolved = scoring.resolve_spots(draft["face"], draft["current"])
    order = sorted(range(len(resolved)), key=lambda i: (-scoring.value_of(resolved[i]["label"]) * 2 - (resolved[i]["label"] in ("X", "5X")), i))
    return [resolved[i] for i in order]


def duplicates(draft):
    """Flechas que cuentan como M por caer dos en la misma diana del triple (tandas completas y en curso)."""
    shots = [s for e in draft["ends"] for s in scoring.resolve_spots(draft["face"], e.get("shots") or [])]
    shots += scoring.resolve_spots(draft["face"], draft["current"])
    return sum(1 for s in shots if s.get("dup"))


def has_points(draft):
    return any(s.get("x") is not None for e in draft["ends"] for s in e.get("shots", [])) or any(s.get("x") is not None for s in draft["current"])
