"""Herramientas de administración que usa la pantalla: alias de club y carga de PDF.

Los duplicados de arqueros se resuelven con `src/security/pseudonyms.py` (merge_archers y dismiss_duplicate). Aquí solo hay
lo que no tenía función propia: editar la tabla de alias (reference/club_aliases.xlsx) y guardar PDF en la carpeta de entrada.
"""

import logging
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd

from src.processing.clubs import ALIAS_COLUMNS, club_key

logger = logging.getLogger(__name__)

PDF_MAX_BYTES = 30 * 1024 * 1024


# ---------- Alias de club ----------
def load_aliases(path):
    if not Path(path).exists():
        return pd.DataFrame(columns=ALIAS_COLUMNS)
    return pd.read_excel(path).reindex(columns=ALIAS_COLUMNS)


def _save(table, path):
    table.to_excel(path, index=False)


def add_alias(path, alias, official):
    """Añade un alias confirmado: ese nombre escrito de cualquier forma pasará al club oficial. Devuelve None o el motivo del error."""
    alias, official = str(alias).strip(), str(official).strip()
    if not alias or not official:
        return "Escribe el alias y el club oficial."
    key = club_key(alias)
    if not key:
        return "El alias no tiene letras ni números."
    table = load_aliases(path)
    if key in set(table["club_key"]):
        return "Ese alias ya existe (aunque se escriba con otras mayúsculas, acentos o puntos)."
    row = {"club_key": key, "club_name": official, "status": "confirmado", "variants": alias, "results": 0,
           "valid_from": None, "valid_to": None, "note": "alias añadido a mano"}
    _save(pd.concat([table, pd.DataFrame([row])], ignore_index=True)[ALIAS_COLUMNS], path)
    logger.info("alias de club añadido", extra={"key": key})
    return None


def set_official(path, key, official, status="confirmado"):
    """Cambia el nombre oficial de una clave y su estado. Devuelve False si la clave no existe."""
    table = load_aliases(path)
    mask = table["club_key"] == key
    if not mask.any() or not str(official).strip():
        return False
    table.loc[mask, ["club_name", "status"]] = [str(official).strip(), status]
    _save(table, path)
    return True


def remove_alias(path, key):
    """Quita una fila. Si ese club aparece en nuevos PDF, el proceso volverá a proponerla."""
    table = load_aliases(path)
    if key not in set(table["club_key"]):
        return False
    _save(table[table["club_key"] != key], path)
    return True


# ---------- Carga de PDF ----------
def safe_pdf_name(name):
    """Nombre de archivo sin carpetas ni caracteres raros; None si no acaba en .pdf."""
    base = re.sub(r"[^\w.\- ]", "_", Path(str(name).replace("\\", "/")).name).strip()
    return base if base.lower().endswith(".pdf") and len(base) > 4 else None


def save_pdfs(files, folder):
    """Guarda PDF subidos [(nombre, bytes)] en la carpeta sin pisar los que ya existen. Devuelve (guardados, rechazados[(nombre, motivo)])."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    saved, rejected = [], []
    for name, content in files:
        clean = safe_pdf_name(name)
        if clean is None:
            rejected.append((name, "no es un nombre de PDF"))
        elif not content.startswith(b"%PDF-"):
            rejected.append((name, "no es un PDF"))
        elif len(content) > PDF_MAX_BYTES:
            rejected.append((name, "pesa más de 30 MB"))
        else:
            target, n = folder / clean, 1
            while target.exists():
                n += 1
                target = folder / f"{Path(clean).stem}_{n}.pdf"
            target.write_bytes(content)
            saved.append(target.name)
    return saved, rejected


def run_pipeline(project_root, timeout=1800, python=None):
    """Ejecuta `python main.py` (Raw → Silver → Gold). Devuelve (código de salida, salida). No se ejecuta con datos que no existen."""
    try:
        done = subprocess.run([python or sys.executable, "main.py"], cwd=str(project_root), capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, f"El proceso tardó más de {timeout} s y se detuvo."
    return done.returncode, (done.stdout + done.stderr)[-6000:]
