"""Cuentas de usuario: contraseña con hash, perfiles que concede la administradora y arquero vinculado.

Una cuenta puede tener varios perfiles (arquero, entrenador, juez, administración) y la app deja
elegir con cuál se mira («Ver como»). La contraseña nunca se guarda: solo su hash con sal (PBKDF2).
Vive en la misma base privada que los consentimientos (data/private/access.db, fuera del repositorio).
"""

import hashlib
import hmac
import logging
import secrets

from src.security import access

logger = logging.getLogger(__name__)

PROFILES = ("archer", "coach", "judge", "admin")
PROFILE_LABELS = {"archer": "Arquero", "coach": "Entrenador", "judge": "Juez", "admin": "Administración"}
ITERATIONS = 200_000
MIN_PASSWORD = 8
MAX_ARCHERS_PER_COACH = 10      # cupo de un cursillo; una familia ya son varios arqueros

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    username TEXT PRIMARY KEY, salt TEXT NOT NULL, password_hash TEXT NOT NULL,
    profiles TEXT NOT NULL, archer_id TEXT, created_at TEXT NOT NULL);
"""


def init(conn):
    conn.executescript(SCHEMA)
    conn.commit()


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), ITERATIONS).hex()


def _clean_profiles(profiles):
    unknown = [p for p in profiles if p not in PROFILES]
    if unknown or not profiles:
        raise ValueError(f"Perfiles no válidos: {unknown or 'ninguno'}")
    return [p for p in PROFILES if p in profiles]       # orden fijo y sin repetir


def create_account(conn, username, password, profiles, archer_id=None, actor="admin"):
    """Crea una cuenta. Un perfil de arquero exige el archer_id vinculado."""
    username = username.strip().lower()
    if not username:
        raise ValueError("Falta el nombre de usuario.")
    if len(password) < MIN_PASSWORD:
        raise ValueError(f"La contraseña necesita al menos {MIN_PASSWORD} caracteres.")
    profiles = _clean_profiles(profiles)
    if "archer" in profiles and not archer_id:
        raise ValueError("Un perfil de arquero necesita su identificador de arquero.")
    if conn.execute("SELECT 1 FROM accounts WHERE username = ?", (username,)).fetchone():
        raise ValueError("Ese usuario ya existe.")
    salt = secrets.token_hex(16)
    conn.execute("INSERT INTO accounts VALUES (?, ?, ?, ?, ?, ?)",
                 (username, salt, _hash(password, salt), ",".join(profiles), archer_id, access._now().isoformat()))
    conn.commit()
    access.audit(conn, actor, "cuenta creada", f"{username}: {','.join(profiles)}")


def authenticate(conn, username, password):
    """Cuenta (diccionario) si usuario y contraseña son correctos; None si no. El motivo del fallo no se distingue."""
    row = conn.execute("SELECT * FROM accounts WHERE username = ?", ((username or "").strip().lower(),)).fetchone()
    ok = bool(row) and hmac.compare_digest(row["password_hash"], _hash(password or "", row["salt"]))
    if not ok:
        access.audit(conn, (username or "?").strip().lower(), "inicio de sesión fallido")
        return None
    return {"username": row["username"], "profiles": row["profiles"].split(","), "archer_id": row["archer_id"]}


def set_profiles(conn, username, profiles, actor="admin"):
    """La administradora concede o quita perfiles."""
    profiles = _clean_profiles(profiles)
    row = conn.execute("SELECT archer_id FROM accounts WHERE username = ?", (username,)).fetchone()
    if row is None:
        raise ValueError("No existe esa cuenta.")
    if "archer" in profiles and not row["archer_id"]:
        raise ValueError("Un perfil de arquero necesita su identificador de arquero.")
    conn.execute("UPDATE accounts SET profiles = ? WHERE username = ?", (",".join(profiles), username))
    conn.commit()
    access.audit(conn, actor, "perfiles cambiados", f"{username}: {','.join(profiles)}")


def change_password(conn, username, old, new):
    if authenticate(conn, username, old) is None:
        raise ValueError("La contraseña actual no es correcta.")
    if len(new) < MIN_PASSWORD:
        raise ValueError(f"La contraseña necesita al menos {MIN_PASSWORD} caracteres.")
    salt = secrets.token_hex(16)
    conn.execute("UPDATE accounts SET salt = ?, password_hash = ? WHERE username = ?", (salt, _hash(new, salt), username))
    conn.commit()
    access.audit(conn, username, "contraseña cambiada")


def list_accounts(conn):
    return [dict(r) for r in conn.execute("SELECT username, profiles, archer_id, created_at FROM accounts ORDER BY username")]
