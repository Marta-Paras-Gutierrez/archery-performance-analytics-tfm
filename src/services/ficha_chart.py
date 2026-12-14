"""Gráfica de evolución de la ficha: periodo, entrenamientos propios y escala por rondas.

Mismas reglas que el prototipo HTML (periodCutoff, trainingPoints y renderSheet).
"""

import logging
from datetime import date

from src.services import scoring

logger = logging.getLogger(__name__)

PERIODS = {"all": "Todas las temporadas", "season": "Última temporada (año natural)", "6m": "Últimos 6 meses", "3m": "Últimos 3 meses"}
# Entrenamientos comparables con una modalidad: formato oficial, o libre a esa distancia
TRAINING = {
    "outdoor": {"format": "wa70", "distance": 70, "arrows": 36, "label": "aire libre (70 m)"},
    "indoor": {"format": "wa18", "distance": 18, "arrows": 30, "label": "sala (18 m)"},
}


def _minus_months(day, months):
    """Resta meses a una fecha ISO ajustando el día al último del mes si hace falta."""
    d = date.fromisoformat(day)
    month = d.month - months
    year = d.year + (month - 1) // 12
    month = (month - 1) % 12 + 1
    last = (date(year + (month == 12), month % 12 + 1, 1) - date.resolution).day
    return date(year, month, min(d.day, last)).isoformat()


def period_cutoff(period, last_day):
    """Fecha ISO desde la que se muestra; '' = sin límite."""
    if period not in PERIODS:
        raise ValueError(f"Periodo desconocido: {period}")
    if period == "all" or not last_day:
        return ""
    if period == "season":
        return f"{last_day[:4]}-01-01"
    return _minus_months(last_day, 6 if period == "6m" else 3)


def training_points(sessions, discipline):
    """Una marca por entrenamiento propio: media por flecha de la parte oficial × flechas de una ronda."""
    spec = TRAINING.get(discipline)
    if not spec:
        return []
    out = []
    for s in sessions:
        if s["format"] == spec["format"] or (s["format"] == "free" and s["distance"] == spec["distance"]):
            st = scoring.stats(s["ends"], s["face"])
            if st["arrows"]:
                out.append({"day": s["day"], "per_round": round(st["mean"] * spec["arrows"])})
    return sorted(out, key=lambda p: p["day"])


def scale(value, rounds):
    return round(value * rounds, 1)


def chart_rows(evolution, sessions, discipline, period, rounds, with_training, own):
    """Filas de la gráfica: [{day, series ('Liga'/'Entrenamientos'), value}] ya escaladas, y la nota de entrenamientos.

    evolution: lista de dicts con day (ISO) y per_round de la liga; own: solo el propio arquero ve sus entrenamientos."""
    cutoff = period_cutoff(period, evolution[-1]["day"] if evolution else "")
    rows = [{"day": e["day"], "series": "Liga", "value": scale(e["per_round"], rounds)} for e in evolution if e["day"] >= cutoff]
    trains = []
    if own and with_training and discipline in TRAINING:
        trains = [t for t in training_points(sessions, discipline) if t["day"] >= cutoff]
        rows += [{"day": t["day"], "series": "Entrenamientos", "value": scale(t["per_round"], rounds)} for t in trains]
    note = None
    if trains:
        spec = TRAINING[discipline]
        note = f"Entrenamientos de {spec['label']}: media por flecha de la parte oficial × {spec['arrows']} flechas, para compararla con las rondas elegidas."
    return {"rows": sorted(rows, key=lambda r: r["day"]), "trainings": len(trains), "note": note, "cutoff": cutoff}
