import unittest
from datetime import date

from src.data import read_calendar as rc


class WeekTest(unittest.TestCase):
    def test_week_within_month(self):
        self.assertEqual(rc.parse_week("18 al 24/01/27")[:2], (date(2027, 1, 18), date(2027, 1, 24)))

    def test_week_across_months(self):
        self.assertEqual(rc.parse_week("29/03 al 04/04/27")[:2], (date(2027, 3, 29), date(2027, 4, 4)))

    def test_invalid_end_date_is_flagged(self):
        start, end, warning = rc.parse_week("25/01 al 31/02/27")
        self.assertEqual((start, end), (date(2027, 1, 25), date(2027, 1, 31)))
        self.assertTrue(warning)


class DaysTest(unittest.TestCase):
    def test_lists_and_ranges(self):
        self.assertEqual(rc.parse_days("22, 23 y 24"), [22, 23, 24])
        self.assertEqual(rc.parse_days("4 al 7"), [4, 5, 6, 7])
        self.assertEqual(rc.parse_days(""), [])

    def test_day_belongs_to_week(self):
        start, end = date(2027, 3, 29), date(2027, 4, 4)
        self.assertEqual(rc.day_to_date(3, start, end), date(2027, 4, 3))
        self.assertEqual(rc.day_to_date(30, start, end), date(2027, 3, 30))
        self.assertIsNone(rc.day_to_date(10, start, end))


class TypeTest(unittest.TestCase):
    def test_event_type(self):
        self.assertEqual(rc.event_type("II Liga de Sala"), "indoor")
        self.assertEqual(rc.event_type("I 3D Indoor o 3D Línea"), "3d")
        self.assertEqual(rc.event_type("V Liga de Aire Libre"), "outdoor")
        self.assertEqual(rc.event_type("Campeonato de Clubes"), "")


class MergeTest(unittest.TestCase):
    def ev(self, start, reviewed="no", venue=""):
        return {"federation": "FCTA", "name": "I Liga", "start_date": start, "source_start": "2026-10-11",
                "reviewed": reviewed, "venue": venue}

    def test_reviewed_row_is_kept(self):
        merged = rc.merge_events([self.ev("2026-10-10", "sí", "Mi sede")], [self.ev("2026-10-11")])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["venue"], "Mi sede")

    def test_unreviewed_row_is_replaced(self):
        merged = rc.merge_events([self.ev("2026-10-10", "no", "Vieja")], [self.ev("2026-10-11", "no", "Nueva")])
        self.assertEqual(merged[0]["venue"], "Nueva")


if __name__ == "__main__":
    unittest.main()
