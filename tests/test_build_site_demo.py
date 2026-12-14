"""La página publicable no lleva datos reales ni imágenes de la federación."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import build_site_demo   # noqa: E402


class BuildSiteDemoTest(unittest.TestCase):
    def test_no_incluye_datos_reales_ni_escudo(self):
        out = build_site_demo.build(Path(tempfile.mkdtemp()) / "site")
        names = {p.name for p in out.rglob("*") if p.is_file()}
        self.assertTrue({"index.html", "app.js", "data.js", "target.js", "sw.js", "manifest.webmanifest"} <= names)
        self.assertEqual({n for n in names if n.endswith((".png", ".jpg", ".jpeg"))}, {"icon-192.png", "icon-512.png"})      # solo los iconos propios
        self.assertNotIn("prueba_humo.py", names)
        self.assertNotIn("acta_prueba.pdf", names)
        self.assertNotIn("sin datos reales", (out / "app.js").read_text(encoding="utf-8"))
        self.assertIn("sin datos reales", (out / "datos_reales.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
