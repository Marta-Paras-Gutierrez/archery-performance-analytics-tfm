import unittest

from src.services import ficha_chart


def session(day, fmt, distance, labels):
    return {"day": day, "format": fmt, "distance": distance, "face": "wa70", "ends": [{"arrows": labels}]}


class FichaChartTests(unittest.TestCase):
    def test_cutoffs(self):
        self.assertEqual(ficha_chart.period_cutoff("all", "2026-05-31"), "")
        self.assertEqual(ficha_chart.period_cutoff("season", "2026-05-31"), "2026-01-01")
        self.assertEqual(ficha_chart.period_cutoff("3m", "2026-05-31"), "2026-02-28")
        self.assertEqual(ficha_chart.period_cutoff("6m", "2026-02-15"), "2025-08-15")
        self.assertEqual(ficha_chart.period_cutoff("6m", "2026-08-31"), "2026-02-28")
        self.assertEqual(ficha_chart.period_cutoff("3m", ""), "")
        with self.assertRaises(ValueError):
            ficha_chart.period_cutoff("1y", "2026-01-01")

    def test_training_points_scale_to_round(self):
        sessions = [session("2026-03-01", "wa70", 70, ["9"] * 6), session("2026-03-02", "free", 70, ["10"] * 6),
                    session("2026-03-03", "free", 50, ["10"] * 6), session("2026-03-04", "wa18", 18, ["10"] * 3)]
        pts = ficha_chart.training_points(sessions, "outdoor")
        self.assertEqual([(p["day"], p["per_round"]) for p in pts], [("2026-03-01", 324), ("2026-03-02", 360)])
        self.assertEqual(ficha_chart.training_points(sessions, "field"), [])

    def test_chart_rows_period_scale_and_privacy(self):
        evolution = [{"day": "2025-10-01", "per_round": 300.0}, {"day": "2026-04-01", "per_round": 310.0}]
        sessions = [session("2026-04-10", "wa70", 70, ["9"] * 6)]
        out = ficha_chart.chart_rows(evolution, sessions, "outdoor", "season", 2, True, True)
        self.assertEqual([(r["series"], r["value"]) for r in out["rows"]], [("Liga", 620.0), ("Entrenamientos", 648.0)])
        self.assertEqual(out["trainings"], 1)
        self.assertIn("36 flechas", out["note"])
        hidden = ficha_chart.chart_rows(evolution, sessions, "outdoor", "all", 1, True, False)
        self.assertEqual(hidden["trainings"], 0)
        self.assertEqual(len(hidden["rows"]), 2)
        self.assertEqual(ficha_chart.chart_rows(evolution, sessions, "outdoor", "all", 1, False, True)["trainings"], 0)
        self.assertEqual(ficha_chart.chart_rows([], [], "outdoor", "all", 1, True, True)["rows"], [])


if __name__ == "__main__":
    unittest.main()
