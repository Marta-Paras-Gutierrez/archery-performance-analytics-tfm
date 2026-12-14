"""Comandos del ciclo del modelo y vigilancia con alertas."""

import tempfile
import unittest
from pathlib import Path

from src.mlops import cli
from src.mlops.monitor import run_monitor
from src.mlops.train import synthetic_history, train_and_register


class CommandsTest(unittest.TestCase):
    def test_synthetic_training_exits_ok(self):
        self.assertEqual(cli.train_main(["--synthetic"]), 0)

    def test_predict_rejects_an_invalid_division_with_exit_code_2(self):
        self.assertEqual(cli.predict_main(["--demo", "--archer-id", "A-1", "--division", "X"]), 2)

    def test_predict_rejects_invalid_rounds(self):
        self.assertEqual(cli.predict_main(["--demo", "--archer-id", "A-1", "--division", "R", "--rounds", "5"]), 2)

    def test_promote_without_a_registry_is_a_controlled_error(self):
        self.assertEqual(cli.promote_main(["--demo"]), 2)


class MonitorTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.history = synthetic_history()
        train_and_register(self.history, self.dir / "models")

    def test_stable_data_gives_no_alerts(self):
        record = run_monitor(self.dir / "models", self.history, log_file=self.dir / "monitor.jsonl")
        self.assertEqual(record["alerts"], [])
        self.assertTrue((self.dir / "monitor.jsonl").exists())

    def test_a_collapse_in_the_last_competition_raises_drift(self):
        shifted = self.history.copy()
        last = shifted["start_date"] == shifted["start_date"].max()
        shifted.loc[last, "score_round"] = shifted.loc[last, "score_round"] * 0.6
        shifted.loc[last, "total_score"] = (shifted.loc[last, "score_round"] * shifted.loc[last, "rounds_shot"]).round()
        record = run_monitor(self.dir / "models", shifted, log_file=None)
        self.assertIn("drift", [a["type"] for a in record["alerts"]])


if __name__ == "__main__":
    unittest.main()
