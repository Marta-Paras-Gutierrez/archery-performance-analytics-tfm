import tempfile
import unittest
from datetime import date
from pathlib import Path

import pandas as pd

from src.data.read_calendar import COLUMNS
from src.services import calendar_store as cs


def row(name, start, status="ok", reviewed="sí"):
    base = {c: "" for c in COLUMNS}
    base.update(name=name, start_date=start, end_date=start, status=status, reviewed=reviewed, venue="Pabellón", place="Santander")
    return base


class CalendarStoreTest(unittest.TestCase):
    def setUp(self):
        self.df = pd.DataFrame([row("Pasada", "2026-01-01"), row("Próxima", "2026-12-20"), row("Anulada", "2026-12-27", "cancelled"),
                                row("Sin revisar", "2026-12-21", reviewed="no")], columns=COLUMNS)
        self.today = date(2026, 12, 6)

    def test_only_reviewed_future_rows(self):
        self.assertEqual(list(cs.upcoming(self.df, self.today)["name"]), ["Próxima", "Anulada"])

    def test_changes(self):
        self.assertEqual(list(cs.changes(self.df, self.today)["name"]), ["Anulada"])

    def test_save_and_load_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sub" / "calendar.xlsx"
            self.assertTrue(cs.load(path).empty)
            cs.save(self.df, path)
            self.assertEqual(len(cs.load(path)), 4)

    def test_maps_url(self):
        self.assertIn("query=Pabell%C3%B3n%2C+Santander", cs.maps_url("Pabellón", "Santander"))
        self.assertEqual(cs.maps_url("", ""), "")


if __name__ == "__main__":
    unittest.main()
