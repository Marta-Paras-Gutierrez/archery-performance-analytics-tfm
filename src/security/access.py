"""Acceso a las fichas: perfiles, códigos privados, consentimientos y registro de cambios.

- Arquero: ve su ficha con su identificador y su código privado.
- Entrenador: ve la ficha de un arquero solo si este le da su consentimiento; el consentimiento
  caduca y el arquero lo puede retirar en cualquier momento.
- Juez: ve competiciones, no fichas individuales.
- Administradora: gestiona todo; cada acción queda en el registro de cambios.
Los códigos se guardan con hash y sal: no se pueden leer, solo comprobar. Esta base va en
data/private/ (fuera del repositorio).
"""

import hashlib
import hmac
import secrets
import sqlite3
from datetime import datetime, timedelta

ROLES = ("archer", "coach", "judge", "admin")
CONSENT_MONTHS = 12

SCHEMA = """
CREATE TABLE IF NOT EXISTS archer_codes (
    archer_id TEXT PRIMARY KEY, salt TEXT NOT NULL, code_hash TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS consents (
    consent_id INTEGER PRIMARY KEY AUTOINCREMENT, archer_id TEXT NOT NULL, coach TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'granted', 'revoked', 'denied')),
    requested_at TEXT NOT NULL, decided_at TEXT, expires_at TEXT,
    alias TEXT, share_name INTEGER NOT NULL DEFAULT 0, guardian_status TEXT, archer_ok INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS notes (
    note_id INTEGER PRIMARY KEY AUTOINCREMENT, archer_id TEXT NOT NULL, coach TEXT NOT NULL, kind TEXT NOT NULL,
    text TEXT NOT NULL, created_at TEXT NOT NULL, read INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS own_sessions (
    session_id INTEGER PRIMARY KEY AUTOINCREMENT, archer_id TEXT NOT NULL, day TEXT NOT NULL, format TEXT NOT NULL,
    distance INTEGER, face TEXT NOT NULL, ends TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS uploads (
    upload_id INTEGER PRIMARY KEY AUTOINCREMENT, archer_id TEXT NOT NULL, kind TEXT NOT NULL, region TEXT NOT NULL,
    competition TEXT NOT NULL, file_name TEXT NOT NULL, sha256 TEXT NOT NULL, size INTEGER NOT NULL, content BLOB NOT NULL,
    created_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    decided_at TEXT, decided_by TEXT);
CREATE TABLE IF NOT EXISTS audit_log (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, actor TEXT NOT NULL,
    action TEXT NOT NULL, detail TEXT);
"""


# Columnas añadidas después de la primera versión: se crean si la base ya existía sin ellas.
NEW_COLUMNS = {"alias": "TEXT", "share_name": "INTEGER NOT NULL DEFAULT 0", "guardian_status": "TEXT",
               "archer_ok": "INTEGER NOT NULL DEFAULT 0"}


def connect(path, shared=False):
    """shared=True permite usar la conexión desde varios hilos (Streamlit atiende cada recarga en uno distinto)."""
    conn = sqlite3.connect(path, check_same_thread=not shared)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    have = {r["name"] for r in conn.execute("PRAGMA table_info(consents)")}
    for column, kind in NEW_COLUMNS.items():
        if column not in have:
            conn.execute(f"ALTER TABLE consents ADD COLUMN {column} {kind}")
    conn.commit()
    return conn


def _now():
    return datetime.now().replace(microsecond=0)


def _hash(code, salt):
    return hashlib.sha256((salt + code.strip().upper()).encode("utf-8")).hexdigest()


def audit(conn, actor, action, detail=""):
    conn.execute("INSERT INTO audit_log (at, actor, action, detail) VALUES (?, ?, ?, ?)",
                 (_now().isoformat(), actor, action, detail))
    conn.commit()


def create_archer_code(conn, archer_id, actor="admin"):
    """Genera un código privado nuevo (se enseña una sola vez); sustituye al anterior."""
    code = "-".join(secrets.token_hex(2).upper() for _ in range(2))
    salt = secrets.token_hex(8)
    conn.execute("INSERT OR REPLACE INTO archer_codes VALUES (?, ?, ?, ?)",
                 (archer_id, salt, _hash(code, salt), _now().isoformat()))
    conn.commit()
    audit(conn, actor, "código privado generado", archer_id)
    return code


def check_archer_code(conn, archer_id, code):
    row = conn.execute("SELECT salt, code_hash FROM archer_codes WHERE archer_id = ?", (archer_id,)).fetchone()
    return bool(row) and hmac.compare_digest(row["code_hash"], _hash(code or "", row["salt"]))


def archer_of_code(conn, code):
    """Arquero al que corresponde un código (para que el entrenador lo pida sin saber el identificador)."""
    for row in conn.execute("SELECT archer_id, salt, code_hash FROM archer_codes"):
        if hmac.compare_digest(row["code_hash"], _hash(code or "", row["salt"])):
            return row["archer_id"]
    return None


class QuotaExceeded(Exception):
    """El entrenador ya tiene el máximo de arqueros (accesos vigentes y solicitudes pendientes)."""


def coach_slots(conn, coach):
    now = _now().isoformat()
    return conn.execute("SELECT COUNT(*) FROM consents WHERE coach = ? AND (status = 'pending' OR (status = 'granted' AND expires_at > ?))",
                        (coach, now)).fetchone()[0]


def request_access(conn, coach, code, is_minor=False, max_archers=None):
    """El entrenador pide acceso con el código del arquero. Devuelve el consentimiento o None si el código no vale.

    Si el arquero es menor, hace falta además la aceptación de su padre, madre o tutor (guardian_status)."""
    archer_id = archer_of_code(conn, code)
    if archer_id is None:
        audit(conn, coach, "solicitud de acceso rechazada", "código no válido")
        return None
    existing = conn.execute("SELECT consent_id FROM consents WHERE archer_id = ? AND coach = ? AND status IN ('pending', 'granted')",
                            (archer_id, coach)).fetchone()
    if existing:
        return existing["consent_id"]
    if max_archers is not None and coach_slots(conn, coach) >= max_archers:
        raise QuotaExceeded(f"Límite de {max_archers} arqueros por entrenador alcanzado.")
    cursor = conn.execute("INSERT INTO consents (archer_id, coach, status, requested_at, guardian_status) VALUES (?, ?, 'pending', ?, ?)",
                          (archer_id, coach, _now().isoformat(), "pending" if is_minor else None))
    conn.commit()
    audit(conn, coach, "acceso solicitado", archer_id)
    return cursor.lastrowid


def pending_for(conn, archer_id):
    return conn.execute("SELECT * FROM consents WHERE archer_id = ? AND status = 'pending'", (archer_id,)).fetchall()


def _grant(conn, consent_id, actor, share_name=False):
    now = _now()
    conn.execute("UPDATE consents SET status = 'granted', decided_at = ?, expires_at = ?, share_name = ? WHERE consent_id = ? AND status = 'pending'",
                 (now.isoformat(), (now + timedelta(days=30 * CONSENT_MONTHS)).isoformat(), int(share_name), consent_id))
    conn.commit()
    audit(conn, actor, "consentimiento concedido", str(consent_id))


def decide(conn, consent_id, grant, actor, share_name=False):
    """El arquero acepta (con caducidad) o deniega una solicitud.

    En un menor, aceptar solo no basta: el consentimiento se concede cuando también acepta su tutor."""
    row = conn.execute("SELECT guardian_status FROM consents WHERE consent_id = ? AND status = 'pending'", (consent_id,)).fetchone()
    if row is None:
        return "ignored"
    if not grant:
        conn.execute("UPDATE consents SET status = 'denied', decided_at = ? WHERE consent_id = ?", (_now().isoformat(), consent_id))
        conn.commit()
        audit(conn, actor, "consentimiento denegado", str(consent_id))
        return "denied"
    if row["guardian_status"] == "pending":
        conn.execute("UPDATE consents SET archer_ok = 1, share_name = ? WHERE consent_id = ?", (int(share_name), consent_id))
        conn.commit()
        audit(conn, actor, "aceptado por el arquero; falta el tutor", str(consent_id))
        return "waiting_guardian"
    _grant(conn, consent_id, actor, share_name)
    return "granted"


def guardian_decide(conn, consent_id, grant, actor):
    """El padre, madre o tutor acepta o deniega. Si ya aceptó el menor, se concede."""
    row = conn.execute("SELECT archer_ok, share_name FROM consents WHERE consent_id = ? AND status = 'pending' AND guardian_status = 'pending'",
                       (consent_id,)).fetchone()
    if row is None:
        return "ignored"
    if not grant:
        conn.execute("UPDATE consents SET guardian_status = 'denied', status = 'denied', decided_at = ? WHERE consent_id = ?",
                     (_now().isoformat(), consent_id))
        conn.commit()
        audit(conn, actor, "tutor deniega", str(consent_id))
        return "denied"
    conn.execute("UPDATE consents SET guardian_status = 'granted' WHERE consent_id = ?", (consent_id,))
    conn.commit()
    audit(conn, actor, "tutor acepta", str(consent_id))
    if row["archer_ok"]:
        _grant(conn, consent_id, actor, bool(row["share_name"]))
        return "granted"
    return "waiting_archer"


def set_alias(conn, consent_id, coach, alias):
    """Alias que el entrenador pone a su alumno (solo lo ve él)."""
    conn.execute("UPDATE consents SET alias = ? WHERE consent_id = ? AND coach = ?", ((alias or "").strip()[:30] or None, consent_id, coach))
    conn.commit()
    audit(conn, coach, "alias de alumno actualizado", str(consent_id))


def consents_of_coach(conn, coach):
    return [dict(r) for r in conn.execute("SELECT * FROM consents WHERE coach = ? ORDER BY consent_id DESC", (coach,))]


def consents_of_archer(conn, archer_id):
    return [dict(r) for r in conn.execute("SELECT * FROM consents WHERE archer_id = ? ORDER BY consent_id DESC", (archer_id,))]


def revoke(conn, consent_id, actor):
    conn.execute("UPDATE consents SET status = 'revoked', decided_at = ? WHERE consent_id = ? AND status = 'granted'",
                 (_now().isoformat(), consent_id))
    conn.commit()
    audit(conn, actor, "consentimiento retirado", str(consent_id))


def renew(conn, consent_id, actor):
    expires = (_now() + timedelta(days=30 * CONSENT_MONTHS)).isoformat()
    conn.execute("UPDATE consents SET expires_at = ? WHERE consent_id = ? AND status = 'granted'", (expires, consent_id))
    conn.commit()
    audit(conn, actor, "consentimiento renovado", str(consent_id))


def granted_to(conn, coach):
    """Arqueros cuya ficha puede ver el entrenador ahora (concedido y sin caducar)."""
    now = _now().isoformat()
    rows = conn.execute("SELECT * FROM consents WHERE coach = ? AND status = 'granted' AND expires_at > ?", (coach, now)).fetchall()
    return [r["archer_id"] for r in rows]


def can_view_sheet(conn, role, user, archer_id):
    """Quién puede ver la ficha individual de un arquero."""
    if role == "admin":
        return True
    if role == "archer":
        return user == archer_id
    if role == "coach":
        return archer_id in granted_to(conn, user)
    return False                      # el juez trabaja con competiciones, no con fichas individuales


def forget_archer_access(conn, archer_id, actor="admin"):
    """Derecho de supresión: borra código, consentimientos y tiradas propias del arquero."""
    conn.execute("DELETE FROM archer_codes WHERE archer_id = ?", (archer_id,))
    conn.execute("DELETE FROM consents WHERE archer_id = ?", (archer_id,))
    conn.execute("DELETE FROM own_sessions WHERE archer_id = ?", (archer_id,))
    conn.execute("DELETE FROM uploads WHERE archer_id = ?", (archer_id,))
    conn.commit()
    audit(conn, actor, "acceso, consentimientos, tiradas propias y archivos subidos suprimidos", archer_id)


def audit_rows(conn, limit=100):
    return conn.execute("SELECT at, actor, action, detail FROM audit_log ORDER BY log_id DESC LIMIT ?", (limit,)).fetchall()


NOTE_KINDS = ("Entrenamiento", "Competición", "Material", "General")
NOTE_MAX = 140


def send_note(conn, coach, archer_id, kind, text):
    """Nota corta de un solo sentido (no hay chat: entre los arqueros hay menores). Exige acceso vigente."""
    text = (text or "").strip()
    if not text:
        raise ValueError("Escribe la nota antes de enviarla.")
    if kind not in NOTE_KINDS:
        raise ValueError("Tipo de nota no válido.")
    if archer_id not in granted_to(conn, coach):
        raise PermissionError("Ya no tienes acceso a este arquero.")
    conn.execute("INSERT INTO notes (archer_id, coach, kind, text, created_at) VALUES (?, ?, ?, ?, ?)",
                 (archer_id, coach, kind, text[:NOTE_MAX], _now().isoformat()))
    conn.commit()
    audit(conn, coach, "nota enviada", archer_id)


def notes_for(conn, archer_id):
    """Notas que ve el arquero: solo de entrenadores con acceso vigente."""
    coaches = [r["coach"] for r in conn.execute("SELECT coach FROM consents WHERE archer_id = ? AND status = 'granted' AND expires_at > ?",
                                                (archer_id, _now().isoformat()))]
    if not coaches:
        return []
    marks = ",".join("?" * len(coaches))
    return [dict(r) for r in conn.execute(f"SELECT * FROM notes WHERE archer_id = ? AND coach IN ({marks}) ORDER BY note_id DESC", (archer_id, *coaches))]


def mark_note_read(conn, note_id, archer_id):
    conn.execute("UPDATE notes SET read = 1 WHERE note_id = ? AND archer_id = ?", (note_id, archer_id))
    conn.commit()
