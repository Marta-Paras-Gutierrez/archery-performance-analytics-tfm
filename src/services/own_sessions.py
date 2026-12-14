"""Tiradas propias del arquero (anotadas en la aplicación): guardar, listar y borrar.

Se guardan en la base privada (data/private/access.db, tabla own_sessions), fuera del repositorio. Solo las ve su dueño:
el entrenador no tiene acceso a ellas, igual que en el prototipo.
"""

import json
import logging
from datetime import datetime

from src.services import scoring

logger = logging.getLogger(__name__)


def save(conn, archer_id, day, fmt, distance, face, ends):
    """Guarda una tirada y devuelve su identificador. Falla si el formato o la diana no existen."""
    if fmt not in scoring.FORMATS or face not in scoring.FACES:
        raise ValueError("Formato o diana desconocidos.")
    if not scoring.official(ends) or not any(e["arrows"] for e in ends):
        raise ValueError("No hay ninguna tanda que guardar.")
    cur = conn.execute("INSERT INTO own_sessions (archer_id, day, format, distance, face, ends, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (archer_id, str(day), fmt, distance, face, json.dumps(ends), datetime.now().replace(microsecond=0).isoformat()))
    conn.commit()
    logger.info("tirada guardada", extra={"archer": archer_id, "format": fmt, "distance": distance})
    return cur.lastrowid


def _row(r):
    return {"session_id": r["session_id"], "day": r["day"], "format": r["format"], "distance": r["distance"], "face": r["face"], "ends": json.loads(r["ends"])}


def list_for(conn, archer_id):
    rows = conn.execute("SELECT * FROM own_sessions WHERE archer_id = ? ORDER BY day, session_id", (archer_id,)).fetchall()
    return [_row(r) for r in rows]


def delete(conn, archer_id, session_id):
    """Borra una tirada solo si es del arquero. Devuelve True si existía."""
    cur = conn.execute("DELETE FROM own_sessions WHERE session_id = ? AND archer_id = ?", (session_id, archer_id))
    conn.commit()
    return cur.rowcount > 0


MAX_IMPORT_SESSIONS = 300
MAX_IMPORT_ENDS = 120


def _clean_ends(face, ends):
    """Tandas del archivo de la PWA con las flechas validadas contra la diana; lanza ValueError con el motivo."""
    if not isinstance(ends, list) or not ends or len(ends) > MAX_IMPORT_ENDS:
        raise ValueError("tandas ausentes o demasiadas")
    valid, clean = set(scoring.labels_for(face)), []
    for end in ends:
        arrows = end.get("arrows") if isinstance(end, dict) else None
        if not isinstance(arrows, list) or not arrows or len(arrows) > 12 or any(a not in valid for a in arrows):
            raise ValueError("flechas no válidas para esa diana")
        shots = [{"label": s["label"], "x": float(s["x"]), "y": float(s["y"]), "spot": int(s.get("spot", 0))}
                 for s in end.get("shots") or [] if isinstance(s, dict) and s.get("label") in valid and s.get("x") is not None and s.get("y") is not None]
        clean.append({"arrows": list(arrows), "shots": shots, "extra": bool(end.get("extra"))})
    return clean


def import_json(conn, archer_id, data):
    """Importa las tiradas exportadas por la PWA. Devuelve (importadas, repetidas, [motivo de cada rechazada]).
    Una tirada ya guardada (mismo día, formato, distancia y flechas) se salta, así que se puede importar el mismo archivo varias veces."""
    if not isinstance(data, dict) or data.get("app") != "archery-performance-analytics" or data.get("version") != 1 or not isinstance(data.get("sessions"), list):
        raise ValueError("El archivo no es una exportación de la aplicación.")
    if len(data["sessions"]) > MAX_IMPORT_SESSIONS:
        raise ValueError("El archivo tiene demasiadas tiradas.")
    existing = {(s["day"], s["format"], s["distance"], json.dumps([e["arrows"] for e in s["ends"]])) for s in list_for(conn, archer_id)}
    done, repeated, rejected = 0, 0, []
    for n, raw in enumerate(data["sessions"], 1):
        try:
            if not isinstance(raw, dict) or raw.get("format") not in scoring.FORMATS or raw.get("face") not in scoring.FACES:
                raise ValueError("formato o diana que esta aplicación no admite")
            day = str(raw.get("date", ""))[:10]
            datetime.strptime(day, "%Y-%m-%d")
            distance = raw.get("distance")
            distance = int(distance) if distance is not None else None
            ends = _clean_ends(raw["face"], raw.get("ends"))
            key = (day, raw["format"], distance, json.dumps([e["arrows"] for e in ends]))
            if key in existing:
                repeated += 1
                continue
            save(conn, archer_id, day, raw["format"], distance, raw["face"], ends)
            existing.add(key)
            done += 1
        except (ValueError, TypeError, KeyError) as exc:
            rejected.append(f"Tirada {n}: {exc}")
    return done, repeated, rejected
