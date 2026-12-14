"""Competiciones subidas por el arquero (PDF con el listado de resultados) y su revisión por excepción.

Se guardan en la base privada (tabla uploads de data/private/access.db), fuera del repositorio. Los controles automáticos son solo los que
se pueden comprobar sin leer el contenido: que sea un PDF, que no sea demasiado grande, que tenga nombre y comunidad y que no esté duplicado.
Leer las filas del PDF (suma de rondas, máximo posible) sigue siendo el proceso de carga de la administración; aquí no se hace.
Mientras no se aprueba, un archivo es provisional y no cambia nada de la ficha.
"""

import hashlib
import logging
from datetime import datetime

from src.security import access

logger = logging.getLogger(__name__)

KINDS = {"sala": "Sala", "aire": "Aire libre", "campo": "Campo", "3d": "3D"}
REGIONS = ["Andalucía", "Aragón", "Asturias", "Illes Balears", "Canarias", "Cantabria", "Castilla y León", "Castilla-La Mancha", "Cataluña",
           "Comunitat Valenciana", "Extremadura", "Galicia", "La Rioja", "Comunidad de Madrid", "Región de Murcia", "Navarra", "País Vasco", "Ceuta", "Melilla"]
STATUS_LABELS = {"pending": "Pendiente de revisión", "approved": "Aprobado", "rejected": "Rechazado"}
MAX_BYTES = 10 * 1024 * 1024


def submit(conn, archer_id, kind, region, competition, file_name, content):
    """Guarda un archivo pendiente. Devuelve su identificador o lanza ValueError con el motivo."""
    if kind not in KINDS:
        raise ValueError("Elige el tipo de competición.")
    if region not in REGIONS:
        raise ValueError("Elige la comunidad autónoma.")
    if not competition.strip():
        raise ValueError("Escribe el nombre de la competición.")
    if not content:
        raise ValueError("Elige un archivo PDF.")
    cur = conn.execute(
        "INSERT INTO uploads (archer_id, kind, region, competition, file_name, sha256, size, content, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (archer_id, kind, region, competition.strip(), file_name, hashlib.sha256(content).hexdigest(), len(content), content, datetime.now().replace(microsecond=0).isoformat()))
    conn.commit()
    logger.info("archivo subido", extra={"archer": archer_id, "kind": kind, "size": len(content)})
    return cur.lastrowid


_COLUMNS = "upload_id, archer_id, kind, region, competition, file_name, sha256, size, created_at, status, decided_at, decided_by"


def list_for(conn, archer_id):
    return [dict(r) for r in conn.execute(f"SELECT {_COLUMNS} FROM uploads WHERE archer_id = ? ORDER BY upload_id DESC", (archer_id,))]


def checks(conn, upload_id):
    """Controles de un archivo: lista de (superado, texto). El contenido solo se mira para ver la cabecera del PDF."""
    row = conn.execute("SELECT upload_id, sha256, size, substr(content, 1, 5) AS head, file_name FROM uploads WHERE upload_id = ?", (upload_id,)).fetchone()
    if row is None:
        raise KeyError(upload_id)
    duplicated = conn.execute("SELECT 1 FROM uploads WHERE sha256 = ? AND upload_id < ? AND status != 'rejected'", (row["sha256"], upload_id)).fetchone()
    return [(bytes(row["head"]) == b"%PDF-", "Es un PDF legible (cabecera correcta)"),
            (row["size"] <= MAX_BYTES, f"Pesa como máximo {MAX_BYTES // (1024 * 1024)} MB"),
            (duplicated is None, "No está duplicado")]


def passes(conn, upload_id):
    return all(ok for ok, _ in checks(conn, upload_id))


def pending(conn):
    """Pendientes separados: (requieren revisión, pasan los controles)."""
    rows = [dict(r) for r in conn.execute(f"SELECT {_COLUMNS} FROM uploads WHERE status = 'pending' ORDER BY upload_id")]
    return [r for r in rows if not passes(conn, r["upload_id"])], [r for r in rows if passes(conn, r["upload_id"])]


def resolved(conn):
    return [dict(r) for r in conn.execute(f"SELECT {_COLUMNS} FROM uploads WHERE status != 'pending' ORDER BY decided_at DESC, upload_id DESC")]


def decide(conn, upload_id, approve, actor):
    """Aprueba o rechaza un archivo pendiente. Devuelve False si no existe o ya estaba resuelto."""
    status = "approved" if approve else "rejected"
    cur = conn.execute("UPDATE uploads SET status = ?, decided_at = ?, decided_by = ? WHERE upload_id = ? AND status = 'pending'",
                       (status, datetime.now().replace(microsecond=0).isoformat(), actor, upload_id))
    conn.commit()
    if cur.rowcount:
        access.audit(conn, actor, "archivo subido " + ("aprobado" if approve else "rechazado"), str(upload_id))
    return cur.rowcount > 0


def approve_passing(conn, actor):
    """Aprueba de una vez los que pasan los controles. Devuelve cuántos."""
    _, ok = pending(conn)
    return sum(decide(conn, r["upload_id"], True, actor) for r in ok)


def content_of(conn, upload_id):
    row = conn.execute("SELECT content FROM uploads WHERE upload_id = ?", (upload_id,)).fetchone()
    return bytes(row["content"]) if row else None


def delete_own(conn, archer_id, upload_id):
    """El arquero retira un archivo suyo solo si sigue pendiente."""
    cur = conn.execute("DELETE FROM uploads WHERE upload_id = ? AND archer_id = ? AND status = 'pending'", (upload_id, archer_id))
    conn.commit()
    return cur.rowcount > 0
