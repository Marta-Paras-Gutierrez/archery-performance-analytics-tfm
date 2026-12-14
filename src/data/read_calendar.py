"""Lector de calendarios de competiciones (PDF de la RFETA y de la Federación Cántabra).

Formatos (se reconocen por el texto de la primera página):

- RFETA : tabla "MES / SEMANA / DÍAS DE ACTIVIDAD / COMPETICIONES / FORMATO / SEDE". Trae los días exactos.
- FCTA  : calendario por semanas (Lu a Do) con "Competición / Organizador / Campo-Sala". Marca la semana,
          no el día: la fecha se pone en el domingo de esa semana y se señala como supuesta, salvo que el
          propio calendario indique los días (por ejemplo "9y10").

Nunca se guarda un resultado sin revisar: cada fila lleva `date_is_assumed` y `warnings` para que la
administradora los confirme antes de publicar el calendario.
"""

import logging
import re
import unicodedata
from datetime import date, timedelta

logger = logging.getLogger(__name__)

RFETA, FCTA = "rfeta", "fcta"
COLUMNS = ["federation", "name", "start_date", "end_date", "venue", "place", "organizer", "format", "type",
           "status", "date_is_assumed", "source_file", "source_note", "warnings", "source_start", "reviewed"]
FCTA_FIRST_MONDAY = date(2026, 8, 31)        # el calendario FCTA 2026-2027 empieza en la semana del lunes 31/08/2026
TYPE_WORDS = [("3d", "3d"), ("sala", "indoor"), ("aire libre", "outdoor"), ("campo", "field")]


def fold(text):
    return "".join(c for c in unicodedata.normalize("NFD", str(text).lower()) if unicodedata.category(c) != "Mn")


def event_type(name):
    """Modalidad según la primera palabra clave del nombre; vacía si no hay ninguna (se revisa a mano)."""
    low = fold(name)
    found = [(low.find(word), kind) for word, kind in TYPE_WORDS if word in low]
    return min(found)[1] if found else ""


def _open(path):
    """pdfplumber se importa aquí para que el resto de la aplicación funcione sin él."""
    import pdfplumber
    return pdfplumber.open(path)


def detect(path):
    with _open(path) as pdf:
        text = (pdf.pages[0].extract_text() or "").upper()
    if "CALENDARIO DE COMPETICIONES RFETA" in text:
        return RFETA
    if "CALENDARIO DE COMPETICIONES FCTA" in text:
        return FCTA
    return None


# ---------- RFETA ----------
def parse_week(text):
    """'18 al 24/01/27' o '29/03 al 04/04/27' -> (inicio, fin, aviso). Si el fin no existe (31/02) se usa el día 1 + 6."""
    m = re.match(r"\s*(\d{1,2})(?:/(\d{1,2}))?\s+al\s+(\d{1,2})/(\d{1,2})/(\d{2,4})", text or "")
    if not m:
        return None
    d1, m1, d2, m2, y = int(m.group(1)), m.group(2), int(m.group(3)), int(m.group(4)), int(m.group(5))
    year = 2000 + y if y < 100 else y
    month_start = int(m1) if m1 else m2
    warning = ""
    try:
        end = date(year, m2, d2)
    except ValueError:
        warning = f"La semana «{text.strip()}» tiene una fecha que no existe en el original."
        end = None
    ystart = year - 1 if month_start > m2 else year
    try:
        start = date(ystart, month_start, d1)
    except ValueError:
        return None
    if end is None:
        end = start + timedelta(days=6)
    return start, end, warning


def parse_days(text):
    """'22, 23 y 24' -> [22, 23, 24]; '4 al 7' -> [4, 5, 6, 7]; '6 y 7' -> [6, 7]."""
    text = (text or "").strip()
    rng = re.match(r"^(\d{1,2})\s+al\s+(\d{1,2})$", text)
    if rng:
        return list(range(int(rng.group(1)), int(rng.group(2)) + 1))
    return [int(n) for n in re.findall(r"\d{1,2}", text)]


def day_to_date(day, start, end):
    """El día pertenece al mes de inicio de la semana si es mayor o igual que el día de inicio; si no, al del final."""
    for month_ref in (start, end):
        try:
            candidate = date(month_ref.year, month_ref.month, day)
        except ValueError:
            continue
        if start <= candidate <= end:
            return candidate
    return None


def parse_rfeta(path):
    events, last_week = [], None
    with _open(path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                for row in table:
                    cells = [(c or "").replace("\n", " ").strip() for c in row]
                    if len(cells) < 6 or cells[0] == "MES" or any("NO COMPETICI" in c for c in cells):
                        continue
                    week_text, days_text, name, fmt, place = cells[1], cells[2], cells[3], cells[4], cells[5]
                    week = parse_week(week_text) if week_text else last_week
                    if week_text and week:
                        last_week = week
                    if not name or week is None:
                        continue
                    start, end, warning = week
                    days = parse_days(days_text)
                    dates = [day_to_date(d, start, end) for d in days]
                    dates = [d for d in dates if d]
                    warnings = [warning] if warning else []
                    if not dates:
                        if days:
                            warnings.append(f"Los días «{days_text}» no encajan con la semana; se ha puesto la semana entera.")
                        else:
                            warnings.append("Sin días de actividad: se ha puesto la semana entera.")
                        dates = [start, end]
                    events.append({
                        "federation": "RFETA", "name": name, "start_date": min(dates).isoformat(), "end_date": max(dates).isoformat(),
                        "venue": "", "place": place, "organizer": "", "format": fmt, "type": event_type(name),
                        "status": "ok", "date_is_assumed": "no", "source_file": path.name if hasattr(path, "name") else str(path),
                        "source_note": "calendario RFETA", "warnings": " ".join(warnings)})
    logger.info(f"{path}: {len(events)} competiciones RFETA")
    return events


# ---------- FCTA ----------
def parse_fcta(path):
    events = []
    with _open(path) as pdf:
        page = pdf.pages[0]
        words = page.extract_words()
    day_words = [w for w in words if w["x0"] < 194 and w["top"] > 112 and re.fullmatch(r"\d{1,2}", w["text"])]
    # una semana por cada fila de siete números: se agrupan por posición vertical
    day_words.sort(key=lambda w: w["top"])
    weeks = []
    for w in day_words:
        if weeks and abs(w["top"] - weeks[-1]["top"]) <= 4:
            weeks[-1]["words"].append(w)
            weeks[-1]["top"] = min(weeks[-1]["top"], w["top"])
        else:
            weeks.append({"top": w["top"], "words": [w]})
    weeks = [wk for wk in weeks if len(wk["words"]) >= 6]
    for k, wk in enumerate(weeks):
        monday = FCTA_FIRST_MONDAY + timedelta(days=7 * k)
        top = wk["top"] - 3
        bottom = weeks[k + 1]["top"] - 3 if k + 1 < len(weeks) else top + 15
        row = [w for w in words if top <= w["top"] < bottom]
        postponed = "aplazado" in fold("".join(w["text"] for w in sorted(row, key=lambda w: w["x0"]) if w["x0"] >= 194))
        if postponed:                             # «A P L A Z A D O» viene letra a letra y se cuela en las columnas
            row = [w for w in row if not (w["x0"] >= 194 and w["text"] in tuple("APLAZDO"))]
        name = " ".join(w["text"] for w in sorted(row, key=lambda w: (round(w["top"]), w["x0"])) if 194 <= w["x0"] < 351)
        organizer = " ".join(w["text"] for w in sorted(row, key=lambda w: (round(w["top"]), w["x0"])) if 351 <= w["x0"] < 474)
        place = " ".join(w["text"] for w in sorted(row, key=lambda w: (round(w["top"]), w["x0"])) if w["x0"] >= 474)
        explicit = [w["text"] for w in row if 166 <= w["x0"] < 194 and re.fullmatch(r"\d{1,2}y\d{1,2}", w["text"])]
        if not name:
            continue
        warnings, assumed = [], "no"
        if explicit:
            a, b = (int(n) for n in explicit[0].split("y"))
            candidates = [d for d in (monday + timedelta(days=i) for i in range(7)) if d.day in (a, b)]
            start, end = (min(candidates), max(candidates)) if candidates else (monday + timedelta(days=6),) * 2
            if not candidates:
                warnings.append(f"Los días «{explicit[0]}» no encajan con la semana; se ha puesto el domingo.")
                assumed = "sí"
        else:
            start = end = monday + timedelta(days=6)
            assumed = "sí"
            warnings.append("El calendario marca la semana, no el día: se ha puesto el domingo; confirmar.")
        events.append({
            "federation": "FCTA", "name": name, "start_date": start.isoformat(), "end_date": end.isoformat(),
            "venue": place, "place": "", "organizer": organizer, "format": "", "type": event_type(name),
            "status": "postponed" if postponed else "ok", "date_is_assumed": assumed,
            "source_file": path.name if hasattr(path, "name") else str(path), "source_note": "calendario FCTA", "warnings": " ".join(warnings)})
    logger.info(f"{path}: {len(events)} competiciones FCTA")
    return events


def read_calendar(path):
    kind = detect(path)
    events = parse_rfeta(path) if kind == RFETA else parse_fcta(path) if kind == FCTA else None
    if events is not None:
        for e in events:                          # fecha leída del PDF: sirve para no duplicar al releer
            e["source_start"], e["reviewed"] = e["start_date"], "no"
        return events
    raise ValueError(f"{path}: no es un calendario RFETA ni FCTA conocido")


def merge_events(existing, new):
    """Une lo ya guardado con lo recién leído. Las filas revisadas («sí») no se tocan; el resto se renueva."""
    def key(e):
        return (e["federation"], e["name"], e["source_start"])
    kept = {key(e): e for e in existing}
    added = 0
    for e in new:
        k = key(e)
        if k in kept and str(kept[k].get("reviewed")) == "sí":
            continue
        added += k not in kept
        kept[k] = e
    logger.info(f"Calendario: {len(kept)} filas ({added} nuevas)")
    return sorted(kept.values(), key=lambda e: (e["start_date"], e["name"]))
