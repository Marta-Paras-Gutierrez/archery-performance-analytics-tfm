"""Atajo: ver src/mlops/cli.py para la descripción y las opciones (--help)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.mlops.cli import promote_main  # noqa: E402

if __name__ == "__main__":
    sys.exit(promote_main())
