"""Tests de datos sobre la base de la demo: esquema, forma, rangos e integridad del catálogo de datos."""

import json
import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path

import pandas as pd

from src.config import MAX_ROUND_SCORE
from src.mlops.lineage import file_hash

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data_demo" / "archery.db"
CATALOG = ROOT / "data_demo" / "catalog.json"
GOLD_COLUMNS = {"competition_id", "competition", "discipline", "start_date", "division_code", "sex_code", "age_class",
                "club_name", "position", "group_size", "gap_to_first", "total_score", "archer_id"}


@unittest.skipUnless(list((ROOT / "data_demo" / "raw").glob("*.pdf")), "faltan los PDF de la demo")
class DataContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, "main.py", "--demo"], cwd=ROOT, capture_output=True)
        cls.conn = sqlite3.connect(DB)
        cls.gold = pd.read_sql_query("SELECT * FROM gold_results", cls.conn)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_schema(self):
        self.assertTrue(GOLD_COLUMNS <= set(self.gold.columns), GOLD_COLUMNS - set(self.gold.columns))

    def test_shape_and_integrity(self):
        self.assertGreater(len(self.gold), 0)
        self.assertFalse(self.gold["archer_id"].isna().any())
        self.assertFalse(self.gold.duplicated(["competition_id", "archer_id", "division_code"]).any())

    def test_ranges(self):
        self.assertTrue((self.gold["position"] >= 1).all())
        self.assertTrue((self.gold["position"] <= self.gold["group_size"]).all())
        for discipline, maximum in MAX_ROUND_SCORE.items():
            part = self.gold[self.gold["discipline"] == discipline]
            self.assertTrue((part["total_score"] <= 2 * maximum).all(), discipline)

    def test_no_names_only_pseudonyms(self):
        self.assertTrue(self.gold["archer_id"].str.match(r"^[A-Z]+-\d{4}$").all())

    def test_catalog_matches_the_raw_files_and_tables(self):
        catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
        for name, digest in catalog["raw_pdf_sha256"].items():
            self.assertEqual(file_hash(ROOT / "data_demo" / "raw" / name), digest, name)
        for table, expected in catalog["tables"].items():
            frame = pd.read_sql_query(f"SELECT * FROM {table}", self.conn)
            self.assertEqual(sorted(frame.columns), expected["columns"], table)
            self.assertEqual(len(frame), expected["rows"], table)


if __name__ == "__main__":
    unittest.main()
