import json
import tempfile
import unittest
from pathlib import Path

from tools import export_public as ep


def write(root, rel, text="x"):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class ExportPublicTests(unittest.TestCase):
    def test_keep_rules(self):
        self.assertTrue(ep.keep("src/a.py"))
        self.assertTrue(ep.keep("data_demo/raw/demo.pdf"))
        self.assertTrue(ep.keep("docs/mockup/acta_ejemplo_datos_ficticios.pdf"))
        for bad in ("data/private/x.txt", "docs/enunciados/a.pdf", "docs/guion_presentacion.md", "docs/preguntas_defensa.md", "x/.env",
                    "informe.pdf", "listado.xlsx", "models/score_forecaster/v001/model.pkl", ".devcontainer/devcontainer.json",
                    "docs/mockup/prototipo/datos_reales.js", "src/__pycache__/a.pyc"):
            self.assertFalse(ep.keep(bad), bad)

    def test_export_clears_notebooks_and_reports_problems(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as dst:
            write(src, "README.md", "hola")
            write(src, "docs/guion_presentacion.md")
            write(src, "src/leak.py", "KEY = 'AIza" + "a" * 35 + "'\n# apellidoraro\n")
            nb = {"cells": [{"cell_type": "code", "source": ["1"], "outputs": [{"text": "dato"}], "execution_count": 3, "metadata": {}}], "metadata": {}}
            write(src, "notebooks/n.ipynb", json.dumps(nb))
            out = Path(dst) / "pub"
            copied, skipped, problems = ep.export(Path(src), out, ["ApellidoRaro"])
            self.assertIn("docs/guion_presentacion.md", skipped)
            self.assertNotIn("docs/guion_presentacion.md", copied)
            cleaned = json.loads((out / "notebooks/n.ipynb").read_text(encoding="utf-8"))
            self.assertEqual(cleaned["cells"][0]["outputs"], [])
            self.assertIsNone(cleaned["cells"][0]["execution_count"])
            self.assertTrue(any("clave" in p for p in problems))
            self.assertTrue(any("lista de nombres" in p for p in problems))

    def test_refuses_non_empty_output(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as dst:
            write(dst, "a.txt")
            with self.assertRaises(SystemExit):
                ep.export(Path(src), Path(dst))


if __name__ == "__main__":
    unittest.main()
