"""Alias de club, carga de PDF y duplicados de arqueros (administración)."""

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.security import pseudonyms
from src.services import admin_tools as at
from src.utils import save_excel


class AliasTest(unittest.TestCase):
    def setUp(self):
        self.path = Path(tempfile.mkdtemp()) / "club_aliases.xlsx"

    def test_tabla_inexistente_vacia(self):
        self.assertEqual(len(at.load_aliases(self.path)), 0)

    def test_anadir_editar_y_quitar(self):
        self.assertIsNone(at.add_alias(self.path, "C.A. Ficticio", "Club Ficticio de Tiro"))
        table = at.load_aliases(self.path)
        self.assertEqual((table.iloc[0]["club_key"], table.iloc[0]["status"]), ("ca ficticio", "confirmado"))
        self.assertIn("ya existe", at.add_alias(self.path, "C.A  FICTICIO", "Otro"))
        self.assertIn("Escribe", at.add_alias(self.path, " ", "Otro"))
        self.assertIn("letras", at.add_alias(self.path, "...", "Otro"))
        self.assertTrue(at.set_official(self.path, "ca ficticio", "Club Ficticio", "propuesto"))
        self.assertEqual(at.load_aliases(self.path).iloc[0]["club_name"], "Club Ficticio")
        self.assertFalse(at.set_official(self.path, "no existe", "x"))
        self.assertFalse(at.set_official(self.path, "ca ficticio", " "))
        self.assertTrue(at.remove_alias(self.path, "ca ficticio"))
        self.assertFalse(at.remove_alias(self.path, "ca ficticio"))
        self.assertEqual(len(at.load_aliases(self.path)), 0)


class PdfTest(unittest.TestCase):
    def test_nombres_seguros(self):
        self.assertEqual(at.safe_pdf_name("../../etc/liga 1.pdf"), "liga 1.pdf")
        self.assertEqual(at.safe_pdf_name("C:\\datos\\res.PDF"), "res.PDF")
        self.assertIsNone(at.safe_pdf_name("notas.txt"))
        self.assertIsNone(at.safe_pdf_name(".pdf"))
        self.assertEqual(at.safe_pdf_name("a<b>.pdf"), "a_b_.pdf")

    def test_guardar_sin_pisar_y_rechazar(self):
        folder = Path(tempfile.mkdtemp()) / "raw"
        saved, rejected = at.save_pdfs([("a.pdf", b"%PDF-1"), ("a.pdf", b"%PDF-2"), ("b.pdf", b"texto"), ("c.txt", b"%PDF-3")], folder)
        self.assertEqual(saved, ["a.pdf", "a_2.pdf"])
        self.assertEqual([r[1] for r in rejected], ["no es un PDF", "no es un nombre de PDF"])
        self.assertEqual((folder / "a.pdf").read_bytes(), b"%PDF-1")
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["a.pdf", "a_2.pdf"])

    def test_proceso(self):
        root = Path(tempfile.mkdtemp())
        (root / "main.py").write_text("print('hecho')\n", encoding="utf-8")
        self.assertEqual(at.run_pipeline(root), (0, "hecho\n"))
        (root / "main.py").write_text("import sys; sys.exit('mal')\n", encoding="utf-8")
        code, out = at.run_pipeline(root)
        self.assertEqual(code, 1)
        self.assertIn("mal", out)
        (root / "main.py").write_text("import time; time.sleep(5)\n", encoding="utf-8")
        self.assertEqual(at.run_pipeline(root, timeout=1)[0], 124)


class DuplicatesTest(unittest.TestCase):
    def setUp(self):
        self.path = Path(tempfile.mkdtemp()) / "registry.xlsx"
        registry = pd.DataFrame([{"archer_id": i, "name_key": i.lower(), "full_name": f"Nombre {i}", "status": "active", "created_at": "2026-01-01",
                                  "merged_into": "", "licences": "", "clubs": ""} for i in ("ABC-0001", "ABC-0002", "XYZ-0003")])
        pairs = pd.DataFrame([{"archer_id_a": "ABC-0001", "archer_id_b": "ABC-0002", "name_a": "a", "name_b": "b", "detected_at": "2026-01-01", "reason": "iniciales"},
                              {"archer_id_a": "ABC-0001", "archer_id_b": "XYZ-0003", "name_a": "a", "name_b": "c", "detected_at": "2026-01-01", "reason": "iniciales"}])
        save_excel({"registry": registry, "possible_duplicates": pairs}, self.path)

    def test_son_distintos_quita_el_par_sin_unir(self):
        self.assertTrue(pseudonyms.dismiss_duplicate(self.path, "ABC-0002", "ABC-0001"))          # el orden da igual
        left = pseudonyms.load_possible_duplicates(self.path)
        self.assertEqual(list(left["archer_id_b"]), ["XYZ-0003"])
        reg = pseudonyms.load_registry(self.path)
        self.assertEqual(set(reg["status"]), {"active"})
        self.assertFalse(pseudonyms.dismiss_duplicate(self.path, "ABC-0001", "ABC-0002"))

    def test_fusionar(self):
        self.assertTrue(pseudonyms.merge_archers(self.path, "ABC-0001", "ABC-0002"))
        reg = pseudonyms.load_registry(self.path).set_index("archer_id")
        self.assertEqual((reg.loc["ABC-0002", "status"], reg.loc["ABC-0002", "merged_into"]), ("merged", "ABC-0001"))
        self.assertEqual(len(pseudonyms.load_possible_duplicates(self.path)), 1)


if __name__ == "__main__":
    unittest.main()
