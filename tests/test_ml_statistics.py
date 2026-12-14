"""Validación estadística del experimento: intervalos, contrastes y cobertura."""

import unittest

import numpy as np
import pandas as pd

from src.ml.ml_statistics import cluster_bootstrap_ci, compare_with_baseline, coverage_test, descriptive
from src.ml.score_forecast import TARGET


def predictions(n=120, seed=1):
    rng = np.random.default_rng(seed)
    real = 240 + rng.normal(0, 25, n)
    return pd.DataFrame({
        "archer_id": [f"A-{i % 40:04d}" for i in range(n)], TARGET: real,
        "baseline_media": real + rng.normal(0, 15, n),          # error pequeño
        "baseline_ultima": real + rng.normal(0, 40, n),         # error mayor
        "ridge": real + rng.normal(0, 40, n), "gradient_boosting": real + rng.normal(0, 40, n)})


class BootstrapTest(unittest.TestCase):
    def test_same_seed_gives_the_same_interval(self):
        diff = pd.Series(np.random.default_rng(0).normal(3, 5, 100))
        groups = pd.Series([i % 25 for i in range(100)])
        self.assertEqual(cluster_bootstrap_ci(diff, groups), cluster_bootstrap_ci(diff, groups))

    def test_interval_contains_the_sample_mean(self):
        diff = pd.Series(np.random.default_rng(0).normal(3, 5, 100))
        groups = pd.Series([i % 25 for i in range(100)])
        low, high = cluster_bootstrap_ci(diff, groups)
        self.assertLess(low, diff.mean())
        self.assertGreater(high, diff.mean())


class ComparisonTest(unittest.TestCase):
    def test_a_clearly_worse_model_is_detected(self):
        table = compare_with_baseline(predictions(300)).set_index("modelo")
        self.assertTrue(table.loc["ridge", "peor_que_la_media"])
        self.assertLess(table.loc["ridge", "wilcoxon_p"], 0.05)
        self.assertGreater(table.loc["ridge", "diferencia_media"], 0)

    def test_the_baseline_against_itself_is_not_worse(self):
        table = compare_with_baseline(predictions(), models=["baseline_media"])
        self.assertEqual(table.iloc[0]["wilcoxon_p"], 1.0)
        self.assertFalse(table.iloc[0]["peor_que_la_media"])


class CoverageTestCase(unittest.TestCase):
    def test_138_of_169_is_compatible_with_80_percent(self):
        coverage = pd.DataFrame([{"tipo": "rondas completas", "resultados": 169, "dentro_%": 138 / 169 * 100}])
        row = coverage_test(coverage).iloc[0]
        self.assertEqual((row["dentro"], row["total"]), (138, 169))
        self.assertGreater(row["binomial_p"], 0.05)
        self.assertLess(row["ic95_bajo_%"], 80)
        self.assertGreater(row["ic95_alto_%"], 80)

    def test_partial_rounds_do_not_count(self):
        coverage = pd.DataFrame([{"tipo": "rondas completas", "resultados": 100, "dentro_%": 80.0},
                                 {"tipo": "posible ronda a medias", "resultados": 10, "dentro_%": 0.0}])
        self.assertEqual(coverage_test(coverage).iloc[0]["total"], 100)


class DescriptiveTest(unittest.TestCase):
    def test_summary(self):
        row = descriptive({"m": pd.Series([10.0, 20.0, 30.0])}).iloc[0]
        self.assertEqual((row["n"], row["media"], row["mediana"]), (3, 20.0, 20.0))


if __name__ == "__main__":
    unittest.main()
