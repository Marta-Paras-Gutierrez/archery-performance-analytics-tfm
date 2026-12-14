"""Datos de la ficha del arquero sobre la base de la demo."""

import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path

from src.services import archer_sheet

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data_demo" / "archery.db"


@unittest.skipUnless(list((ROOT / "data_demo" / "raw").glob("*.pdf")), "faltan los PDF de la demo")
class ArcherSheetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, "main.py", "--demo"], cwd=ROOT, capture_output=True)
        cls.conn = sqlite3.connect(DB)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_archers_and_results(self):
        ids = archer_sheet.archer_ids(self.conn)
        self.assertTrue(ids)
        results = archer_sheet.results_of(self.conn, ids[0])
        self.assertFalse(results.empty)
        self.assertTrue({"position", "group_size", "score_round"} <= set(results.columns))

    def test_competitions_and_table(self):
        comps = archer_sheet.competitions(self.conn)
        tables = [archer_sheet.competition_table(self.conn, int(c)) for c in comps["competition_id"]]
        self.assertTrue(any(not t.empty for t in tables))      # las de campo solo tienen hojas de puntuación, no clasificación

    def test_interval_always_has_a_value(self):
        interval, _ = archer_sheet.range_interval(self.conn)
        self.assertGreater(interval, 0)

    def test_forecast_scales_with_rounds(self):
        import pandas as pd
        results = pd.DataFrame({"division_code": ["R"] * 3, "discipline": ["outdoor"] * 3,
                                "start_date": pd.to_datetime(["2026-01-01", "2026-02-01", "2026-03-01"]),
                                "score_round": [230.0, 240.0, 250.0]})
        two = archer_sheet.forecast(results, "R", 2, 28.3)
        one = archer_sheet.forecast(results, "R", 1, 28.3)
        self.assertEqual((one["per_round"], two["esperada"]), (240.0, 480))
        self.assertTrue(two["reliable"])
        self.assertFalse(archer_sheet.forecast(results.iloc[:2], "R", 2, 28.3)["reliable"])
        self.assertIsNone(archer_sheet.forecast(results, "C", 2, 28.3))


if __name__ == "__main__":
    unittest.main()
