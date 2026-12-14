"""Prueba de principio a fin: el proceso completo con los PDF ficticios de data_demo/raw."""

import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(list((ROOT / "data_demo" / "raw").glob("*.pdf")), "faltan los PDF de la demo")
class DemoPipelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proc = subprocess.run([sys.executable, "main.py", "--demo"], cwd=ROOT, capture_output=True, text=True)

    def test_finishes_without_errors(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stderr[-500:])
        self.assertNotIn("Traceback", self.proc.stderr)

    def test_tables_are_filled_and_references_are_consistent(self):
        with sqlite3.connect(ROOT / "data_demo" / "archery.db") as conn:
            counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                      for t in ("competitions", "results", "scorecards", "arrows")}
            self.assertTrue(all(n > 0 for n in counts.values()), counts)
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_no_real_name_in_the_database(self):
        with sqlite3.connect(ROOT / "data_demo" / "archery.db") as conn:
            columns = [r[1] for r in conn.execute("PRAGMA table_info(results)")]
        self.assertNotIn("archer_name", columns)


if __name__ == "__main__":
    unittest.main()
