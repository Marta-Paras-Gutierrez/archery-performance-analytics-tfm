"""Genera una copia limpia del proyecto para publicarla en un repositorio público nuevo (sin historial).

Uso:  python tools/export_public.py CARPETA_DE_SALIDA [--names nombres.txt]

- Con .git usa los archivos que Git conoce (versionados o nuevos no ignorados); sin .git recorre la carpeta.
- Deja fuera lo que no debe publicarse: datos reales, PDF y Word ajenos, enunciados, guion y preguntas de la defensa,
  claves, modelos entrenados con datos reales y la configuración del entorno de desarrollo.
- Borra las salidas guardadas de los notebooks.
- Revisa el resultado (PDF no permitidos, claves, correos y, si se da `--names`, los apellidos reales del archivo).
  `nombres.txt` lleva una palabra o apellido por línea, vive solo en tu ordenador y nunca se sube.
"""

import argparse
import json
import logging
import re
import shutil
import subprocess
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
EXCLUDED_PREFIXES = (
    "data/", "logs/", "models/", "site/", "site_demo/", ".devcontainer/", ".streamlit/secrets", ".venv/",
    "docs/enunciados/", "docs/referencias/", "data_demo/private/", "data_demo/silver/", "data_demo/gold/", "data_demo/reference/",
)
EXCLUDED_FILES = {
    "docs/guion_presentacion.md", "docs/preguntas_defensa.md", "docs/mockup/prototipo/datos_reales.js",
    "docs/mockup/prototipo/acta_prueba.pdf", "tools/subir_a_github.sh", "data_demo/archery.db",
}
EXCLUDED_PARTS = {"__pycache__", ".pytest_cache", ".ruff_cache", ".ipynb_checkpoints", ".git", ".venv"}
ALLOWED_PDF = re.compile(r"^(data_demo/raw/[^/]+\.pdf|docs/mockup/acta_ejemplo_datos_ficticios\.pdf)$")
BAD_NAME = re.compile(r"(^|/)\.env($|\.)|\.(docx|xlsx|db|pkl|sqlite3?)$|(^|/)datos_reales\.js$")
SECRET = re.compile(r"AIza[0-9A-Za-z_-]{30,}|sk-[A-Za-z0-9]{30,}|ghp_[A-Za-z0-9]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----")
EMAIL = re.compile(r"[\w.+-]+@(?!example\.|users\.noreply\.github\.com|noreply\.)[\w-]+\.(?:com|es|org|net|edu)\b")
TEXT_SUFFIXES = {".py", ".md", ".txt", ".toml", ".yml", ".yaml", ".json", ".js", ".html", ".css", ".ipynb", ".sh", ".cfg", ".webmanifest"}


def list_files(root):
    """Rutas relativas (con /) de los archivos candidatos."""
    if (root / ".git").exists():
        out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=root, capture_output=True, text=True, check=True).stdout
        return sorted({line for line in out.splitlines() if line and (root / line).is_file()})
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def keep(path):
    """True si el archivo puede publicarse."""
    if any(part in EXCLUDED_PARTS for part in path.split("/")):
        return False
    if path in EXCLUDED_FILES or path.startswith(EXCLUDED_PREFIXES):
        return False
    if path.lower().endswith(".pdf"):
        return bool(ALLOWED_PDF.match(path))
    return not BAD_NAME.search(path)


def clear_notebook(path):
    """Quita las salidas y los números de ejecución de un notebook."""
    nb = json.loads(path.read_text(encoding="utf-8"))
    for cell in nb.get("cells", []):
        if cell.get("cell_type") == "code":
            cell["outputs"] = []
            cell["execution_count"] = None
    path.write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def scan(out_dir, names=()):
    """Problemas que quedan en la copia: claves, correos, PDF no permitidos y nombres reales."""
    problems = []
    patterns = [re.compile(rf"\b{re.escape(n)}\b", re.I) for n in names if n.strip()]
    for path in sorted(p for p in out_dir.rglob("*") if p.is_file()):
        rel = path.relative_to(out_dir).as_posix()
        if rel.lower().endswith(".pdf") and not ALLOWED_PDF.match(rel):
            problems.append(f"{rel}: PDF no permitido")
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for label, regex in (("clave", SECRET), ("correo", EMAIL)):
            for found in regex.finditer(text):
                problems.append(f"{rel}: posible {label} ({found.group(0)[:12]}…)")
        for regex in patterns:
            if regex.search(text):
                problems.append(f"{rel}: contiene «{regex.pattern[2:-2].replace(chr(92), '')}» de la lista de nombres")
    return problems


def export(root, out_dir, names=()):
    """Copia lo publicable a out_dir. Devuelve (copiados, excluidos, problemas)."""
    out_dir = Path(out_dir)
    if out_dir.exists() and any(out_dir.iterdir()):
        raise SystemExit(f"La carpeta de salida {out_dir} no está vacía")
    copied, skipped = [], []
    for rel in list_files(root):
        if not keep(rel):
            skipped.append(rel)
            continue
        target = out_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / rel, target)
        if rel.endswith(".ipynb"):
            clear_notebook(target)
        copied.append(rel)
    logger.info("Copiados %d archivos; excluidos %d", len(copied), len(skipped))
    return copied, skipped, scan(out_dir, names)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", help="carpeta nueva donde dejar la copia limpia")
    parser.add_argument("--names", help="archivo de texto con apellidos o palabras que no deben aparecer (uno por línea)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    names = Path(args.names).read_text(encoding="utf-8").splitlines() if args.names else []
    copied, skipped, problems = export(ROOT, args.output, names)
    for path in skipped:
        logger.info("excluido: %s", path)
    for problem in problems:
        logger.error(problem)
    if problems:
        logger.error("%d problema(s): revisar antes de publicar", len(problems))
        return 1
    logger.info("Copia limpia lista en %s", args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
