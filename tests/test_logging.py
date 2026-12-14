"""Registro estructurado: cada mensaje del archivo .jsonl es JSON válido con nivel, módulo y datos extra."""

import json
import logging
import tempfile
import unittest
from pathlib import Path

from src.log import setup_logging


class StructuredLoggingTest(unittest.TestCase):
    def setUp(self):
        logging.disable(logging.NOTSET)        # tests/__init__.py silencia el registro; aquí sí hace falta

    def tearDown(self):
        logging.getLogger().handlers.clear()
        logging.disable(logging.CRITICAL)

    def test_json_lines_with_level_message_and_extra_fields(self):
        folder = Path(tempfile.mkdtemp())
        setup_logging(log_file=folder / "t.log", json_file=folder / "t.jsonl")
        logging.getLogger("prueba").warning("algo a revisar", extra={"archer_id": "A-1", "n": 3})
        for handler in logging.getLogger().handlers:
            handler.flush()
        record = json.loads((folder / "t.jsonl").read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual((record["level"], record["logger"], record["message"]), ("WARNING", "prueba", "algo a revisar"))
        self.assertEqual((record["archer_id"], record["n"]), ("A-1", 3))
        self.assertIn("ts", record)


if __name__ == "__main__":
    unittest.main()
