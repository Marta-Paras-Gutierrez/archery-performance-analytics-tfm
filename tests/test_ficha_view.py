"""Ficha del frontal sobre la base de la demo."""

import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path

from src.services import ficha_view

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data_demo" / "archery.db"


@unittest.skipUnless(list((ROOT / "data_demo" / "raw").glob("*.pdf")), "faltan los PDF de la demo")
class FichaViewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, "main.py", "--demo"], cwd=ROOT, capture_output=True)
        cls.conn = sqlite3.connect(DB)
        cls.conn.row_factory = None
        cls.archers = [r[0] for r in cls.conn.execute("SELECT archer_id FROM gold_results GROUP BY archer_id ORDER BY COUNT(*) DESC")]

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_edad_sin_confirmar_solo_en_campo(self):
        view = ficha_view.ficha(self.conn, self.archers[0])
        if not view["empty"]:
            self.assertEqual(view["age_unconfirmed"], view["discipline"] == "field")

    def test_ficha_por_defecto(self):
        view = ficha_view.ficha(self.conn, self.archers[0])
        if view["empty"]:
            self.skipTest("sin resultados con fecha")
        self.assertIn(view["planned"], (1, 2))
        self.assertFalse(view["evolution"].empty)
        self.assertIn(view["forecast_state"], ("ok", "none", "not-outdoor"))

    def test_competicion_inexistente(self):
        with self.assertRaises(ValueError):
            ficha_view.ficha(self.conn, self.archers[0], competition_id=99999)

    def test_planned_rounds_maximo_dos(self):
        for (cid,) in self.conn.execute("SELECT DISTINCT competition_id FROM gold_results"):
            self.assertIn(ficha_view.planned_rounds(self.conn, cid), (1, 2))


class CoachLabelTest(unittest.TestCase):
    def test_orden_alias_nombre_codigo(self):
        c = {"archer_id": "AAA-0001", "alias": "", "share_name": 0}
        self.assertEqual(ficha_view.coach_label(None, c), "AAA-0001")
        self.assertEqual(ficha_view.coach_label(None, {**c, "alias": "Lucía"}), "Lucía")
        self.assertEqual(ficha_view.coach_label(None, {**c, "share_name": 1}, registry_path=None), "AAA-0001")
