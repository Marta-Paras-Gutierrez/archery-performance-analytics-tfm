"""Comprobaciones de calidad: puntuación máxima, empates y totales."""

import unittest

import pandas as pd

from src.processing.quality_checks import count_above_maximum, run_results_checks


def results(rows):
    base = {"division_name": "Recurvo", "class_sex": "Senior Hombre", "club_name": "Club A",
            "tiebreak_1": 0, "tiebreak_2": 0}
    return pd.DataFrame([{**base, **row} for row in rows])


class MaximumScoreTest(unittest.TestCase):
    def test_low_score_is_not_an_error(self):
        df = results([{"archer_name": "A", "position": 1, "round1_score": 85, "round2_score": None, "total_score": 85}])
        self.assertEqual(count_above_maximum(df, "outdoor"), 0)

    def test_round_above_maximum_is_an_error(self):
        df = results([{"archer_name": "A", "position": 1, "round1_score": 361, "round2_score": 300, "total_score": 661}])
        self.assertEqual(count_above_maximum(df, "outdoor"), 1)

    def test_total_above_maximum_for_one_round(self):
        df = results([{"archer_name": "A", "position": 1, "round1_score": 300, "round2_score": None, "total_score": 400}])
        self.assertEqual(count_above_maximum(df, "indoor"), 1)

    def test_unknown_discipline_is_not_checked(self):
        df = results([{"archer_name": "A", "position": 1, "round1_score": 999, "round2_score": 999, "total_score": 1998}])
        self.assertEqual(count_above_maximum(df, "field"), 0)


class RankingTest(unittest.TestCase):
    def test_ties_share_the_position(self):
        df = results([
            {"archer_name": "A", "position": 1, "round1_score": 300, "round2_score": 250, "total_score": 550},
            {"archer_name": "B", "position": 1, "round1_score": 280, "round2_score": 270, "total_score": 550},
            {"archer_name": "C", "position": 3, "round1_score": 200, "round2_score": 200, "total_score": 400}])
        self.assertEqual(run_results_checks(df, [], "outdoor")["Puesto distinto del esperado por puntuación"], 0)

    def test_wrong_position_is_detected(self):
        df = results([
            {"archer_name": "A", "position": 2, "round1_score": 300, "round2_score": 250, "total_score": 550},
            {"archer_name": "B", "position": 1, "round1_score": 200, "round2_score": 200, "total_score": 400}])
        self.assertEqual(run_results_checks(df, [], "outdoor")["Puesto distinto del esperado por puntuación"], 2)

    def test_tiebreak_decides_the_order(self):
        df = results([
            {"archer_name": "A", "position": 1, "round1_score": 300, "round2_score": 250, "total_score": 550, "tiebreak_1": 5},
            {"archer_name": "B", "position": 2, "round1_score": 280, "round2_score": 270, "total_score": 550, "tiebreak_1": 3}])
        self.assertEqual(run_results_checks(df, [], "outdoor")["Puesto distinto del esperado por puntuación"], 0)

    def test_tied_scores_without_tiebreak_accept_any_position_in_the_tie(self):
        df = results([
            {"archer_name": "A", "position": 1, "round1_score": None, "round2_score": None, "total_score": 242, "tiebreak_1": None},
            {"archer_name": "B", "position": 2, "round1_score": None, "round2_score": None, "total_score": 242, "tiebreak_1": None}])
        df["tiebreak_1"] = df["tiebreak_1"].astype("float")
        self.assertEqual(run_results_checks(df, [], "3d")["Puesto distinto del esperado por puntuación"], 0)

    def test_total_must_be_the_sum_of_rounds(self):
        df = results([{"archer_name": "A", "position": 1, "round1_score": 300, "round2_score": 250, "total_score": 560}])
        self.assertEqual(run_results_checks(df, [], "outdoor")["Total distinto de la suma de rondas"], 1)

    def test_repeated_archer_in_a_group_is_detected(self):
        df = results([
            {"archer_name": "A", "position": 1, "round1_score": 300, "round2_score": 250, "total_score": 550},
            {"archer_name": "A", "position": 2, "round1_score": 200, "round2_score": 200, "total_score": 400}])
        self.assertEqual(run_results_checks(df, [], "outdoor")["Arquero repetido en un grupo"], 1)


if __name__ == "__main__":
    unittest.main()
