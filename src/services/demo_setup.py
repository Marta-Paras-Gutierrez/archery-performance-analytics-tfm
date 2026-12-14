"""Arranque del modo demostración (ARCHERY_DEMO=1): base con datos ficticios y cuentas de prueba.

Sirve para desplegar la aplicación en una plataforma donde no hay datos reales ni cuentas creadas a mano.
Solo se usa con datos ficticios (data_demo/); con datos reales la primera cuenta la crea la administradora.
"""

import logging
import subprocess
import sys

from src import config
from src.security import accounts

logger = logging.getLogger(__name__)
LAST_ERROR = ""         # último fallo al crear la base de la demostración (se muestra en pantalla)

DEMO_PASSWORD = "demo-arco-2026"   # pragma: allowlist secret (contraseña de la demo con datos ficticios)
# usuario -> perfiles; el arquero de prueba se enlaza a las cuentas con perfil de arquero
DEMO_ACCOUNTS = {"arquera": ["archer"], "entrenador": ["coach"], "juez": ["judge"], "admin": ["admin"], "todo": ["archer", "coach", "judge", "admin"]}


def ensure_demo_db():
    """Crea la base de la demostración con sus PDF ficticios si todavía no existe. Devuelve True si hay base."""
    if config.DB_PATH.exists():
        return True
    logger.info("creando la base de la demostración")
    result = subprocess.run([sys.executable, "main.py", "--demo"], cwd=config.PROJECT_ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        global LAST_ERROR
        LAST_ERROR = (result.stderr or result.stdout)[-600:]
        logger.error("no se pudo crear la base de la demostración: %s", LAST_ERROR)
    return config.DB_PATH.exists()


def demo_archer(gold):
    """Arquero de la demostración con más resultados (el de la cuenta de prueba)."""
    row = gold.execute("SELECT archer_id FROM gold_results GROUP BY archer_id ORDER BY COUNT(*) DESC, archer_id LIMIT 1").fetchone()
    return row[0] if row else None


def seed_accounts(conn, gold):
    """Crea las cuentas de prueba si no hay ninguna. Devuelve los nombres de usuario creados."""
    if accounts.list_accounts(conn):
        return []
    archer = demo_archer(gold)
    created = []
    for username, profiles in DEMO_ACCOUNTS.items():
        if "archer" in profiles and not archer:
            continue
        accounts.create_account(conn, username, DEMO_PASSWORD, profiles, archer if "archer" in profiles else None, actor="demo")
        created.append(username)
    logger.info("cuentas de la demostración creadas: %s", ", ".join(created))
    return created
