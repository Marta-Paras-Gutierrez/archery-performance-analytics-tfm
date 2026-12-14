"""Configuración del registro de mensajes (logging).

- Consola: INFO o superior (DEBUG con --verbose), con hora y nivel.
- Archivo logs/tfm.log: siempre DEBUG, con el módulo de origen. Rota a 1 MB (3 copias).
Niveles: DEBUG detalle (cada comprobación superada), INFO progreso, WARNING algo a revisar
(avisos de calidad, archivos excluidos), ERROR algo que no se pudo hacer.
Los resultados que pide la persona (por ejemplo la ficha de --archer) no son mensajes de registro y
se siguen mostrando con print.
"""

import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from src.config import PROJECT_ROOT

LOG_FILE = PROJECT_ROOT / "logs" / "tfm.log"
JSON_LOG_FILE = LOG_FILE.with_name("tfm.jsonl")
_STANDARD = set(vars(logging.makeLogRecord({}))) | {"message", "asctime"}


class JsonFormatter(logging.Formatter):
    """Una línea JSON por mensaje: hora, nivel, módulo, mensaje y los datos extra (extra={...}) que lleve."""

    def format(self, record):
        data = {"ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"), "level": record.levelname,
                "logger": record.name, "message": record.getMessage()}
        data.update({k: v for k, v in vars(record).items() if k not in _STANDARD and not k.startswith("_")})
        if record.exc_info:
            data["exception"] = self.formatException(record.exc_info)
        return json.dumps(data, ensure_ascii=False, default=str)


def setup_logging(verbose=False, log_file=LOG_FILE, json_file=JSON_LOG_FILE):
    """Configura el registro; se llama una vez al empezar el programa."""
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(logging.DEBUG)
    console = logging.StreamHandler()
    console.setLevel(logging.DEBUG if verbose else logging.INFO)
    console.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%H:%M:%S"))
    root.addHandler(console)
    if log_file is not None:
        try:
            Path(log_file).parent.mkdir(parents=True, exist_ok=True)
            file = RotatingFileHandler(log_file, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
            file.setLevel(logging.DEBUG)
            file.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s"))
            root.addHandler(file)
            if json_file is not None:           # el mismo registro en formato legible por máquina (una línea JSON)
                structured = RotatingFileHandler(json_file, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
                structured.setLevel(logging.DEBUG)
                structured.setFormatter(JsonFormatter())
                root.addHandler(structured)
        except OSError as error:             # sin permiso de escritura: solo consola
            root.warning("No se puede escribir el archivo de registro: %s", error)
    logging.getLogger("matplotlib").setLevel(logging.WARNING)      # sus avisos informativos no interesan
    logging.captureWarnings(True)
