"""Vista «Mis tiradas»: orden, filtro, récords personales, comparación por periodos y descripción de los impactos.

Mismas reglas que el prototipo HTML (renderSessions, renderTrainingComparison y describeScatter). Solo describe: no da consejos.
"""

import logging
from datetime import date, timedelta
from math import hypot, sqrt
from statistics import mean

from src.services import scoring

logger = logging.getLogger(__name__)

SORTS = {
    "date-desc": "Fecha: más reciente primero",
    "date-asc": "Fecha: más antigua primero",
    "score-desc": "Puntuación: de mayor a menor",
    "format": "Tipo de competición",
}
CHANGE_MIN = 0.05       # diferencia de media por flecha a partir de la cual se habla de mejora o bajada


def total(session):
    return scoring.stats(session["ends"], session["face"])["total"]


def sort_sessions(sessions, order="date-desc"):
    """Ordena sin tocar la lista original. Desempata por identificador, como el prototipo."""
    if order not in SORTS:
        raise ValueError(f"Orden desconocido: {order}")
    key_id = lambda s: s["session_id"]          # noqa: E731
    if order == "date-asc":
        return sorted(sessions, key=lambda s: (s["day"], key_id(s)))
    if order == "score-desc":
        return sorted(sessions, key=total, reverse=True)
    if order == "format":
        by_date = sorted(sessions, key=lambda s: (s["day"], key_id(s)), reverse=True)
        return sorted(by_date, key=lambda s: scoring.FORMATS[s["format"]]["label"])
    return sorted(sessions, key=lambda s: (s["day"], key_id(s)), reverse=True)


def filter_sessions(sessions, fmt="all"):
    return [s for s in sessions if fmt == "all" or s["format"] == fmt]


def personal_bests(sessions):
    """Mejor tirada de cada formato: solo parte oficial completa y de formato con número de flechas. {formato: {id, total}}."""
    best = {}
    for s in sorted(sessions, key=lambda s: (s["day"], s["session_id"])):
        if scoring.FORMATS[s["format"]]["arrows"] is None or not scoring.is_complete(s["format"], s["ends"]):
            continue
        t = total(s)
        if s["format"] not in best or t > best[s["format"]]["total"]:
            best[s["format"]] = {"id": s["session_id"], "total": t}
    return best


def status_of(session):
    """('libre'|'completa'|'incompleta', flechas oficiales, flechas extra)."""
    official = sum(len(e["arrows"]) for e in scoring.official(session["ends"]))
    extra = sum(len(e["arrows"]) for e in session["ends"] if e.get("extra"))
    if scoring.FORMATS[session["format"]]["arrows"] is None:
        return "libre", official, extra
    return ("completa" if scoring.is_complete(session["format"], session["ends"]) else "incompleta"), official, extra


def default_compare_format(sessions):
    """Formato con más tiradas (empate: orden alfabético de la clave); solo formatos con número de flechas."""
    count = {}
    for s in sessions:
        if scoring.FORMATS[s["format"]]["arrows"] is not None and scoring.stats(s["ends"], s["face"])["arrows"]:
            count[s["format"]] = count.get(s["format"], 0) + 1
    return sorted(count, key=lambda f: (-count[f], f))[0] if count else None


def training_windows(sessions, fmt, days=30, periods=4):
    """Periodos de `days` días hacia atrás desde la última tirada del formato. Cada uno: from, to, n, arrows, mean y
    cambio frente al anterior ('mejora', 'baja', 'igual' o None) con `few` si alguno tiene menos de 2 tiradas."""
    data = []
    for s in sessions:
        if s["format"] != fmt or scoring.FORMATS[fmt]["arrows"] is None:
            continue
        st = scoring.stats(s["ends"], s["face"])
        if st["arrows"]:
            data.append((s["day"], st["arrows"], st["total"]))
    if not data:
        return []
    anchor = date.fromisoformat(max(d[0] for d in data)[:10])
    out = []
    for k in range(periods - 1, -1, -1):
        end, start = anchor - timedelta(days=k * days), anchor - timedelta(days=(k + 1) * days)
        inside = [d for d in data if start < date.fromisoformat(d[0][:10]) <= end]
        arrows, points = sum(d[1] for d in inside), sum(d[2] for d in inside)
        out.append({"from": start + timedelta(days=1), "to": end, "n": len(inside), "arrows": arrows, "mean": points / arrows if arrows else None,
                    "change": None, "diff": None, "few": False})
    for prev, cur in zip(out, out[1:]):
        if cur["mean"] is not None and prev["mean"] is not None:
            diff = cur["mean"] - prev["mean"]
            cur["diff"] = diff
            cur["change"] = "mejora" if diff >= CHANGE_MIN else "baja" if diff <= -CHANGE_MIN else "igual"
            cur["few"] = cur["n"] < 2 or prev["n"] < 2
    return out


def _sd(values):
    if len(values) < 2:
        return 0.0
    m = mean(values)
    return sqrt(sum((v - m) ** 2 for v in values) / (len(values) - 1))


def scatter(points):
    """Resumen de posiciones (x, y en cm desde el centro). None si no hay puntos."""
    if not points:
        return None
    cx, cy = mean(p["x"] for p in points), mean(p["y"] for p in points)
    spread = max((hypot(a["x"] - b["x"], a["y"] - b["y"]) for i, a in enumerate(points) for b in points[i + 1:]), default=0.0)
    return {"n": len(points), "cx": cx, "cy": cy, "sd_x": _sd([p["x"] for p in points]), "sd_y": _sd([p["y"] for p in points]),
            "mean_radius": mean(hypot(p["x"] - cx, p["y"] - cy) for p in points), "max_spread": spread, "few": len(points) < 6}


def _f1(n):
    return f"{n:.1f}".replace(".", ",")


def describe_scatter(points):
    """Frases solo descriptivas: dónde está el centro del grupo y cuánto se abre."""
    s = scatter(points)
    if not s:
        return []

    def side(v, neg, pos):
        return "sin desvío" if abs(v) < 0.05 else f"{_f1(abs(v))} cm {neg if v < 0 else pos}"
    lines = [f"Flechas con posición: {s['n']}.",
             f"Centro del grupo: {side(s['cx'], 'a la izquierda', 'a la derecha')} y {side(s['cy'], 'por debajo', 'por encima')} del centro de la diana.",
             f"Apertura: desviación típica de {_f1(s['sd_x'])} cm en horizontal y {_f1(s['sd_y'])} cm en vertical.",
             f"Radio medio del grupo: {_f1(s['mean_radius'])} cm; separación máxima entre dos flechas: {_f1(s['max_spread'])} cm."]
    if s["few"]:
        lines.append("Hay menos de 6 flechas: estos valores son poco estables.")
    return lines


def positions(session):
    """Flechas con posición de una tirada (las anotadas con teclado no la tienen) y total de flechas anotadas."""
    shots = [x for e in session["ends"] for x in (e.get("shots") or [])]
    pts = [{"x": x["x"], "y": x["y"]} for x in shots if x.get("x") is not None and x.get("y") is not None]
    return pts, sum(len(e["arrows"]) for e in session["ends"])
