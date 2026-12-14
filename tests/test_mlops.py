"""Ciclo del modelo: hash de datos, registro, promoción, contrato de entrada, latencia y alertas."""

import json
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.ml import serving
from src.ml.forecaster import ForecastInputError, ForecastRequest, MeanScoreForecaster
from src.mlops import drift, registry
from src.mlops.lineage import dataframe_hash, dataframe_signature
from src.mlops.train import MODEL_NAME, synthetic_history, train_and_register


class LineageTest(unittest.TestCase):
    def test_hash_does_not_depend_on_row_order_but_does_on_content(self):
        df = pd.DataFrame({"a": [1, 2, 3], "b": [0.5, 1.5, 2.5]})
        self.assertEqual(dataframe_hash(df), dataframe_hash(df.iloc[::-1]))
        changed = df.copy()
        changed.loc[0, "b"] = 9.0
        self.assertNotEqual(dataframe_hash(df), dataframe_hash(changed))

    def test_signature_lists_field_and_type(self):
        self.assertEqual(dataframe_signature(pd.DataFrame({"a": [1], "b": ["x"]})), {"a": "int64", "b": "str"} if str(pd.Series(["x"]).dtype) == "str" else {"a": "int64", "b": "object"})


class TrainingRegistryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp())
        cls.history = synthetic_history()
        cls.summary = train_and_register(cls.history, cls.dir)

    def test_two_versions_with_all_the_artifacts(self):
        self.assertEqual(self.summary["registered"], ["v001", "v002"])
        for name in ("model.pkl", "metrics.json", "signature.json", "data_snapshot.json", "run.json", "model_card.md"):
            self.assertTrue((self.dir / MODEL_NAME / "v001" / name).exists(), name)

    def test_aliases_baseline_champion_challenger(self):
        aliases = self.summary["aliases"]
        self.assertEqual((aliases["baseline"], aliases["champion"]), ("v001", "v001"))
        self.assertEqual(aliases["challenger"], "v002")

    def test_training_records_the_data_version(self):
        snap = json.loads((self.dir / MODEL_NAME / "v001" / "data_snapshot.json").read_text(encoding="utf-8"))
        self.assertEqual(len(snap["sha256"]), 64)
        self.assertIn("score_round", snap["signature"])
        run = json.loads((self.dir / MODEL_NAME / "v001" / "run.json").read_text(encoding="utf-8"))
        self.assertIn("seed", run)
        self.assertIn("python", run["environment"])

    def test_same_data_does_not_create_a_new_version(self):
        again = train_and_register(self.history, self.dir)
        self.assertEqual(again["registered"], [])

    def test_ml_challenger_that_does_not_improve_is_not_promoted(self):
        decision = registry.promote(self.dir, MODEL_NAME)
        self.assertFalse(decision["promoted"])
        self.assertEqual(registry.resolve(self.dir, MODEL_NAME, "champion"), "v001")
        self.assertTrue((self.dir / MODEL_NAME / "promotions.jsonl").exists())

    def test_manual_rollback_to_a_previous_version_is_recorded(self):
        decision = registry.set_champion_manually(self.dir, MODEL_NAME, "v001")
        self.assertTrue(decision["promoted"])
        with self.assertRaises(registry.RegistryError):
            registry.set_champion_manually(self.dir, MODEL_NAME, "v002")      # no se puede servir
        with self.assertRaises(registry.RegistryError):
            registry.set_champion_manually(self.dir, MODEL_NAME, "v099")

    def test_a_non_servable_version_cannot_be_loaded(self):
        with self.assertRaises(registry.RegistryError):
            registry.load_model(self.dir, MODEL_NAME, "v002")

    def test_unknown_alias_is_a_controlled_error(self):
        with self.assertRaises(registry.RegistryError):
            registry.resolve(self.dir, MODEL_NAME, "producción")


class ContractTest(unittest.TestCase):
    def setUp(self):
        self.model = MeanScoreForecaster(28.3, {"R": 230.0})
        self.history = pd.DataFrame({"score_round": [230.0, 240.0, 250.0]})

    def test_valid_request(self):
        result = self.model.predict(ForecastRequest("A-1", "R", 2), self.history)
        self.assertEqual((result.per_round, result.expected_total, result.reliable), (240.0, 480, True))

    def test_invalid_inputs_are_rejected_with_a_clear_error(self):
        for request in (ForecastRequest("", "R"), ForecastRequest("A-1", "X"), ForecastRequest("A-1", "R", 3),
                        ForecastRequest("A-1", "R", True)):
            with self.assertRaises(ForecastInputError):
                self.model.predict(request, self.history)

    def test_history_outside_the_possible_range_is_rejected(self):
        with self.assertRaises(ForecastInputError):
            self.model.predict(ForecastRequest("A-1", "R"), pd.DataFrame({"score_round": [500.0]}))

    def test_no_history_uses_the_division_mean_and_is_not_reliable(self):
        result = self.model.predict(ForecastRequest("A-1", "R"), self.history.iloc[0:0])
        self.assertTrue(result.cold_start)
        self.assertFalse(result.reliable)
        self.assertEqual(result.per_round, 230.0)

    def test_latency_is_bounded(self):
        started = time.perf_counter()
        for _ in range(200):
            self.model.predict(ForecastRequest("A-1", "R"), self.history)
        self.assertLess((time.perf_counter() - started) / 200, 0.05)     # menos de 50 ms por predicción


class ServingTest(unittest.TestCase):
    def test_prediction_from_the_registry_writes_a_structured_log(self):
        tmp = Path(tempfile.mkdtemp())
        train_and_register(synthetic_history(), tmp / "models")
        conn = sqlite3.connect(":memory:")
        conn.execute("""CREATE TABLE gold_results (competition_id INT, competition TEXT, discipline TEXT, start_date TEXT,
            division_code TEXT, sex_code TEXT, age_class TEXT, club_name TEXT, position INT, group_size INT, gap_to_first INT,
            total_score INT, round1_score INT, round2_score INT, archer_id TEXT)""")
        for i, score in enumerate((460, 480, 500)):
            conn.execute("INSERT INTO gold_results VALUES (?, 'x', 'outdoor', ?, 'R', 'M', 'Senior', 'c', 1, 5, 0, ?, ?, ?, 'A-1')",
                         (i, f"2026-0{i + 1}-01", score, score // 2, score - score // 2))
        log = tmp / "predictions.jsonl"
        result = serving.predict(conn, ForecastRequest("A-1", "R", 2), tmp / "models", log_file=log)
        self.assertEqual(result.per_round, 240.0)
        record = json.loads(log.read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual((record["event"], record["model_version"]), ("prediction", "v001"))
        self.assertIn("latency_ms", record)
        conn.close()


class DriftTest(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(0)
        self.baseline = drift.baseline_histogram(rng.normal(240, 20, 300))
        self.rng = np.random.default_rng(1)

    def test_same_distribution_gives_no_alert(self):
        self.assertEqual(drift.check_alerts(self.baseline, self.rng.normal(240, 20, 60), [82, 80]), [])

    def test_a_shifted_distribution_triggers_drift(self):
        alerts = drift.check_alerts(self.baseline, self.rng.normal(190, 20, 60), [82, 80])
        self.assertEqual([a["type"] for a in alerts], ["drift"])

    def test_too_few_recent_results_do_not_trigger_drift(self):
        self.assertEqual(drift.check_alerts(self.baseline, [120, 130, 125], [82, 80]), [])

    def test_low_coverage_in_consecutive_competitions_triggers_an_alert(self):
        alerts = drift.check_alerts(self.baseline, [], [82, 65, 60])
        self.assertEqual([a["type"] for a in alerts], ["coverage"])

    def test_one_bad_competition_is_not_enough(self):
        self.assertEqual(drift.check_alerts(self.baseline, [], [82, 80, 60]), [])


if __name__ == "__main__":
    unittest.main()


class LogMetricsTest(unittest.TestCase):
    def test_metrics_from_prediction_logs(self):
        from src.mlops.log_metrics import prediction_metrics
        log = Path(tempfile.mkdtemp()) / "p.jsonl"
        rows = [{"event": "prediction", "model_version": "v001", "latency_ms": 2.0, "per_round": 240.0, "cold_start": False, "reliable": True},
                {"event": "prediction", "model_version": "v001", "latency_ms": 4.0, "per_round": 220.0, "cold_start": True, "reliable": False}]
        log.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
        metrics = prediction_metrics(log)
        self.assertEqual((metrics["predictions"], metrics["cold_start_pct"], metrics["unreliable_pct"]), (2, 50.0, 50.0))
        self.assertEqual(metrics["per_round_mean"], 230.0)
        self.assertIsNone(prediction_metrics(log.with_name("nada.jsonl")))
