"""Rango de la puntuación esperada: rondas previstas, total esperado y cobertura."""

import unittest

import pandas as pd

from src.ml.range_check import add_planned_rounds, expected_total, forward_coverage
from src.ml.score_forecast import TARGET


class PlannedRoundsTest(unittest.TestCase):
    def test_planned_rounds_is_what_most_archers_shot(self):
        df = pd.DataFrame({"competition_id": [1] * 5, "rounds_shot": [2, 2, 2, 1, 2]})
        out = add_planned_rounds(df)
        self.assertTrue((out["rounds_planned"] == 2).all())
        self.assertEqual(list(out["is_complete"]), [True, True, True, False, True])


class ExpectedTotalTest(unittest.TestCase):
    def test_total_scales_with_the_planned_rounds(self):
        self.assertEqual(expected_total(242, 2, 28), {"esperada": 484, "rango_bajo": 428, "rango_alto": 540})
        self.assertEqual(expected_total(242, 1, 28), {"esperada": 242, "rango_bajo": 214, "rango_alto": 270})

    def test_lower_bound_is_never_negative(self):
        self.assertEqual(expected_total(10, 2, 28)["rango_bajo"], 0)


class CoverageTest(unittest.TestCase):
    def make(self):
        rows = []
        for date in ("2026-01-01", "2026-02-01", "2026-03-01"):
            for i in range(40):                      # error de 0 a 39 puntos por ronda
                rows.append({"start_date": pd.Timestamp(date), TARGET: 200 + i, "baseline_media": 200, "is_complete": True})
        rows.append({"start_date": pd.Timestamp("2026-03-01"), TARGET: 80, "baseline_media": 200, "is_complete": False})
        return pd.DataFrame(rows)

    def test_the_range_of_each_competition_comes_only_from_the_previous_ones(self):
        out = forward_coverage(self.make())
        # la primera fecha no tiene errores previos: no se evalúa; la segunda (40 previos) y la tercera sí
        self.assertEqual(sorted(out["competición"].astype(str).unique()), ["2026-02-01", "2026-03-01"])

    def test_complete_rounds_fall_inside_about_80_percent_and_partial_rounds_outside(self):
        out = forward_coverage(self.make())
        last = out[out["competición"].astype(str) == "2026-03-01"].set_index("tipo")
        self.assertAlmostEqual(float(last.loc["rondas completas", "dentro_%"]), 80, delta=5)
        self.assertEqual(float(last.loc["posible ronda a medias", "dentro_%"]), 0)


if __name__ == "__main__":
    unittest.main()
