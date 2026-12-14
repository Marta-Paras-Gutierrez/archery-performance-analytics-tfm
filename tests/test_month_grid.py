import unittest

from src.services import month_grid


class MonthGridTests(unittest.TestCase):
    def test_shift_and_title(self):
        self.assertEqual(month_grid.shift(2026, 12, 1), (2027, 1))
        self.assertEqual(month_grid.shift(2026, 1, -1), (2025, 12))
        self.assertEqual(month_grid.month_title(2026, 12), "Diciembre 2026")

    def test_weeks_start_on_monday(self):
        weeks = month_grid.weeks(2026, 12)            # el 1 de diciembre de 2026 es martes
        self.assertEqual(weeks[0][:3], [0, 1, 2])
        self.assertTrue(all(len(w) == 7 for w in weeks))

    def test_events_by_day_with_ranges(self):
        events = [{"name": "A", "start": "2026-12-05", "end": "2026-12-05", "status": "ok"},
                  {"name": "B", "start": "2026-12-30", "end": "2027-01-02", "status": "ok"},
                  {"name": "C", "start": "mal", "end": ""}]
        dec = month_grid.events_by_day(events, 2026, 12)
        self.assertEqual([e["name"] for e in dec[5]], ["A"])
        self.assertEqual(sorted(d for d in dec if d >= 30), [30, 31])
        self.assertEqual(sorted(month_grid.events_by_day(events, 2027, 1)), [1, 2])
        self.assertEqual(month_grid.events_by_day([], 2026, 12), {})


if __name__ == "__main__":
    unittest.main()
