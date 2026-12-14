"""Registro de la competición del juez: horas de inicio, entrenamientos oficiales, entradas a tanda y suspensión.

Port de las reglas del prototipo HTML (nextEntry, judgeFormSubmit y actaScheduleText). El registro es un dict
{starts, training, entries, per_series, suspension, has_bracket}; no se guarda en la base: vive en la sesión y alimenta el acta.
"""

import logging

logger = logging.getLogger(__name__)

TURNS = {"AB": "AB", "CD": "CD", "-": "Sin letra"}
SUSPENSION_REASONS = ["Meteorología", "Seguridad en la línea de tiro", "Fallo del material de la instalación", "Otro (indicar)"]
ROUNDS = ["Ronda 1", "Ronda 2"]
PER_SERIES = {6: "6 tandas (aire libre)", 10: "10 tandas (sala)"}


def new_log(install="sala"):
    return {"starts": {}, "training": [], "entries": [], "per_series": 10 if install in ("sala", "indoor") else 6, "suspension": None, "has_bracket": True}


def stages(log):
    return ROUNDS + (["Eliminatorias"] if log["has_bracket"] else [])


def turn_order(series):
    """La serie 1 empieza por AB y luego CD; la serie 2, por CD y luego AB."""
    return ["AB", "CD"] if series % 2 == 1 else ["CD", "AB"]


def next_entry(last, per_series):
    """Siguiente entrada prevista: mismo número de tanda con el otro turno, o la tanda siguiente; al acabar la serie 1 se pasa a la 2."""
    if not last:
        return {"series": 1, "end": 1, "turn": turn_order(1)[0]}
    order = turn_order(last["series"])
    if last["turn"] == "-":
        if last["end"] >= per_series:
            return {"series": last["series"] + 1, "end": 1, "turn": "-"}
        return {"series": last["series"], "end": last["end"] + 1, "turn": "-"}
    if last["turn"] == order[0]:
        return {"series": last["series"], "end": last["end"], "turn": order[1]}
    if last["end"] >= per_series:
        series = last["series"] + 1
        return {"series": series, "end": 1, "turn": turn_order(series)[0]}
    return {"series": last["series"], "end": last["end"] + 1, "turn": order[0]}


def add_entry(log, series, end, turn, time):
    """Añade una entrada. Devuelve None si va bien o el texto del error."""
    if not time:
        return "Indica la hora de entrada."
    if not 1 <= end <= log["per_series"]:
        return f"El número de tanda va de 1 a {log['per_series']}."
    if any(x["series"] == series and x["end"] == end and x["turn"] == turn for x in log["entries"]):
        return "Esa entrada ya está registrada."
    log["entries"].append({"series": series, "end": end, "turn": turn, "time": time})
    return None


def add_training(log, time, note=""):
    if not time:
        return "Indica la hora de la ronda de entrenamiento."
    log["training"].append({"time": time, "note": note})
    return None


def suspend(log, reason, detail, time):
    if reason.startswith("Otro") and not detail:
        return "Con el motivo «Otro» hay que escribir el detalle."
    log["suspension"] = {"active": True, "reason": reason, "detail": detail, "time": time}
    return None


def resume(log, time):
    if log["suspension"]:
        log["suspension"].update(active=False, resumed=time)


def schedule_text(log, retired=0):
    """Texto de horarios para el acta."""
    lines = ["HORARIOS DE LA COMPETICIÓN:"]
    lines += [f"  {t['note'] or 'Práctica oficial'}: {t['time']}" for t in log["training"]]
    lines += [f"  {s}: {log['starts'].get(s) or 'hh:mm (sin registrar)'}" for s in stages(log)]
    sp = log["suspension"]
    if sp:
        detail = f" ({sp['detail']})" if sp["detail"] else ""
        end = f" hasta las {sp['resumed']}" if sp.get("resumed") else " (sin reanudar)" if sp["active"] else ""
        lines.append(f"  Suspensión: {sp['reason']}{detail} desde las {sp['time']}{end}.")
    lines.append(f"Se retiran {retired} arqueros.")
    return "\n".join(lines)
