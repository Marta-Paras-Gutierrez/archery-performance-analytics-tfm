"""Puntuación de una tirada anotada con teclado y comparación con las últimas del mismo formato y distancia.

Trabaja con etiquetas ("X", "10", ..., "1", "M"); en la NFAA el aro interior es "5X" (vale 5 y cuenta como X).
Una tirada es una lista de tandas: {"arrows": [etiquetas], "extra": bool}. Solo la parte oficial puntúa y cuenta para comparar.
Las reglas coinciden con las del prototipo HTML (docs/mockup/prototipo/target.js).
"""

import logging
from statistics import mean

logger = logging.getLogger(__name__)

FULL = ["X", "10", "9", "8", "7", "6", "5", "4", "3", "2", "1", "M"]
SIX_X = ["X", "10", "9", "8", "7", "6", "M"]
NFAA = ["5X", "5", "4", "M"]

# Dianas con teclado: etiqueta visible, teclas y valor máximo por flecha
FACES = {
    "wa18": ("Diana de 40 cm completa", FULL, 10),
    "wa60": ("Diana de 60 cm", FULL, 10),
    "wa80": ("Diana de 80 cm reducida", FULL, 10),
    "wa40x5": ("Diana de 40 cm, 5 zonas (6-X)", SIX_X, 10),
    "triple40": ("Triple vertical de 40 cm (6-X)", SIX_X, 10),
    "vegas40": ("Vegas, 3 dianas de 40 cm (6-X)", SIX_X, 10),
    "wa70": ("Diana de 122 cm", FULL, 10),
    "nfaa5": ("NFAA 5 manchas (5-4)", NFAA, 5),
}

# arrows: flechas de la parte oficial (None = libre); round_arrows: flechas de una ronda para comparar rondas
FORMATS = {
    "wa18": {"label": "Sala (18 m)", "arrows": 60, "per_end": 3, "distance": 18, "faces": ["wa18", "wa40x5", "wa60", "wa80", "wa70", "triple40", "vegas40"], "round_arrows": 30, "gold_min": 10, "series": 2},
    "wa70": {"label": "Aire libre (70 m)", "arrows": 72, "per_end": 6, "distance": 70, "faces": ["wa70", "wa80", "wa60", "wa18", "wa40x5"], "round_arrows": 36, "gold_min": 9, "series": 2},
    "nfaa": {"label": "Sala NFAA (5 manchas)", "arrows": 60, "per_end": 5, "distance": 18, "faces": ["nfaa5"], "round_arrows": None, "gold_min": 5, "series": 1},
    "free": {"label": "Entrenamiento libre", "arrows": None, "per_end": None, "distance": None, "faces": ["wa18", "wa40x5", "wa60", "wa80", "wa70", "triple40", "vegas40", "nfaa5"], "round_arrows": None, "gold_min": 9, "series": 1},
}
FREE_DISTANCES = [10, 15, 18, 20, 25, 30, 40, 50, 60, 70, 90]
LAST_N = 5          # con cuántas tiradas anteriores se compara
FEW = 3             # por debajo de este número de tiradas previas, la comparación es poco fiable


NO_X_FORMATS = {"wa18"}      # en sala el aro interior no se anota aparte: la flecha vale 10


def labels_for(face, fmt=None):
    labels = list(FACES[face][1])
    return [x for x in labels if x != "X"] if fmt in NO_X_FORMATS else labels


def value_of(label):
    if label == "X":
        return 10
    if label == "5X":
        return 5
    if label in ("M", "", None):
        return 0
    return int(label)


# Colores de las zonas (los mismos que el prototipo): (fondo, texto)
ZONES = [(1, 2, "#f4f4ef", "#111111"), (3, 4, "#222222", "#ffffff"), (5, 6, "#1f6fb5", "#ffffff"), (7, 8, "#c9302c", "#ffffff"), (9, 10, "#f2c230", "#111111")]
MISS_COLORS = ("#d9dde2", "#111111")
MULTI_SPOT = ("triple40", "vegas40")      # dianas con varias manchas: dos flechas en la misma, puntúa la menor


def style_of(label, face):
    """Colores (fondo, texto) de una etiqueta en una diana."""
    if label == "M":
        return MISS_COLORS
    if face == "nfaa5":
        return ("#f4f4ef", "#111111") if value_of(label) == 5 else ("#1f6fb5", "#ffffff")
    v = value_of(label)
    return next(((bg, fg) for lo, hi, bg, fg in ZONES if lo <= v <= hi), MISS_COLORS)


def chip_html(label, face):
    bg, fg = style_of(label, face)
    return f'<span style="display:inline-block;min-width:1.9em;text-align:center;padding:2px 6px;margin:0 2px;border-radius:6px;border:1px solid #17202b33;background:{bg};color:{fg};font-weight:700">{label}</span>'


def resolve_spots(face, shots):
    """En el triple vertical y Vegas, si dos flechas de una tanda caen en la misma diana solo puntúa la de menor valor;
    las demás pasan a M (con raw = etiqueta original y dup = True). Las flechas sin diana (teclado) no se tocan."""
    if face not in MULTI_SPOT:
        return [dict(s) for s in shots]
    orig = [dict(s, label=s["raw"]) if s.get("dup") else dict(s) for s in shots]
    out = [{k: v for k, v in o.items() if k not in ("raw", "dup")} for o in orig]
    by_spot = {}
    for i, o in enumerate(orig):
        if o.get("spot") is not None:
            by_spot.setdefault(o["spot"], []).append(i)
    for idx in by_spot.values():
        if len(idx) < 2:
            continue
        keep = idx[0]
        for i in idx:
            if value_of(orig[i]["label"]) < value_of(orig[keep]["label"]):
                keep = i
        for i in idx:
            if i != keep:
                out[i] = dict(out[i], label="M", raw=orig[i]["label"], dup=True)
    return out


def sorted_labels(labels):
    """Flechas de una tanda de mayor a menor valor (la X antes que el 10); solo para mostrarlas."""
    return sorted(labels, key=lambda a: (value_of(a), a in ("X", "5X")), reverse=True)


def official(ends):
    return [e for e in ends if not e.get("extra")]


def stats(ends, face):
    """Totales de la parte oficial: puntos, flechas, X, dieces, aciertos, fallos y media por flecha."""
    labels = [a for e in official(ends) for a in e["arrows"]]
    total = sum(value_of(a) for a in labels)
    n = len(labels)
    misses = sum(1 for a in labels if a == "M")
    return {"total": total, "arrows": n, "xs": sum(1 for a in labels if a in ("X", "5X")), "tens": sum(1 for a in labels if a in ("X", "10")),
            "hits": n - misses, "misses": misses, "mean": total / n if n else 0.0, "max": n * FACES[face][2]}


def check_end(face, arrows, per_end):
    """Devuelve un texto de error si la tanda no es válida, o None."""
    if len(arrows) != per_end:
        return f"La tanda necesita {per_end} flechas."
    bad = [a for a in arrows if a not in FACES[face][1]]
    if bad:
        return "Falta anotar alguna flecha." if "—" in bad else f"Valor no válido para esta diana: {bad[0]}."
    return None


def is_complete(fmt, ends):
    need = FORMATS[fmt]["arrows"]
    return need is not None and sum(len(e["arrows"]) for e in official(ends)) == need


def round_equivalent(fmt, mean_per_arrow):
    """Puntos que sumaría una ronda al ritmo de esa media (solo en aire libre y sala de World Archery)."""
    n = FORMATS[fmt]["round_arrows"]
    return None if n is None else round(mean_per_arrow * n)


def compare(previous, current, last_n=LAST_N):
    """Compara una tirada con las últimas anteriores del mismo formato y distancia (por media por flecha, para que
    una tirada incompleta no se castigue). previous y current: dicts con format, distance, face, day, ends."""
    same = [s for s in previous if s["format"] == current["format"] and s["distance"] == current["distance"] and s["day"] <= current["day"]]
    rows = []
    for s in sorted(same, key=lambda s: s["day"], reverse=True)[:last_n]:
        st = stats(s["ends"], s["face"])
        if st["arrows"]:
            rows.append({"id": s.get("session_id"), "day": s["day"], "mean": st["mean"], "total": st["total"], "complete": is_complete(s["format"], s["ends"])})
    now = stats(current["ends"], current["face"])
    out = {"n": len(rows), "rows": rows, "now": now, "state": "none", "diff": None, "avg": None, "best": None, "rank": None,
           "personal_best": False, "reliable": len(rows) >= FEW}
    if not rows or not now["arrows"]:
        return out
    avg = mean(r["mean"] for r in rows)
    out.update(state="ok", avg=avg, diff=now["mean"] - avg, best=max(r["mean"] for r in rows),
               rank=1 + sum(1 for r in rows if r["mean"] > now["mean"]))
    # récord personal: solo con tiradas completas del formato oficial
    if current["format"] != "free" and is_complete(current["format"], current["ends"]):
        done = [r["total"] for r in rows if r["complete"]]
        out["personal_best"] = bool(done) and now["total"] > max(done)
    logger.debug("comparación: %d previas, media %.2f frente a %.2f", len(rows), now["mean"], avg)
    return out


def scorecard(fmt, ends):
    """Hoja por series como la de la competición: una fila por tanda con las flechas de mayor a menor, total de la tanda y acumulado."""
    spec = FORMATS[fmt]
    main = official(ends)
    n_series = max(1, spec.get("series") or 1)
    size = -(-len(main) // n_series) if main else 0
    width = max([len(e["arrows"]) for e in main] or [1])
    series = []
    for k in range(n_series):
        acc, rows = 0, []
        for i, e in enumerate(main[k * size:(k + 1) * size], 1):
            total = sum(value_of(a) for a in e["arrows"])
            acc += total
            rows.append({"n": i, "arrows": sorted_labels(e["arrows"]) + [""] * (width - len(e["arrows"])), "total": total, "acc": acc,
                         "xs": sum(1 for a in e["arrows"] if a in ("X", "5X")), "tens": sum(1 for a in e["arrows"] if a in ("X", "10"))})
        series.append({"rows": rows, "total": acc, "xs": sum(r["xs"] for r in rows), "tens": sum(r["tens"] for r in rows)})
    extra = [{"arrows": sorted_labels(e["arrows"]), "total": sum(value_of(a) for a in e["arrows"])} for e in ends if e.get("extra")]
    return {"series": series, "width": width, "extra": extra}
