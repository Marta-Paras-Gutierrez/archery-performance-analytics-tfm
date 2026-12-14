"""Lectores de la Federación Cántabra: patrones, cifras, clubes y emparejamiento con la liga acumulada."""

import unittest

import pandas as pd

from src.data import read_federation as rf


class SeriesNumberTest(unittest.TestCase):
    def test_title_with_ordinal_sign(self):
        self.assertEqual(rf._series_number("RESULTADOS 4ª TIRADA LIGA SALA"), 4)

    def test_title_with_curly_quote_written_by_pypdf_6(self):
        self.assertEqual(rf._series_number("RESULTADOS 4“ TIRADA LIGA SALA"), 4)

    def test_jornada(self):
        self.assertEqual(rf._series_number("RESULTADOS 2ª JORNADA LIGA 3D"), 2)

    def test_no_number(self):
        self.assertIsNone(rf._series_number("CLASIFICACIÓN FINAL"))


class NumbersTest(unittest.TestCase):
    def test_consistent_row(self):
        self.assertEqual(rf._numbers(" 288 18 12 282 12 18 570 30 30"), [288, 18, 12, 282, 12, 18, 570, 30, 30])

    def test_sums_that_do_not_add_up_are_rejected(self):
        self.assertIsNone(rf._numbers(" 288 18 12 282 12 18 571 30 30"))

    def test_split_figure_is_repaired_only_if_the_sums_match(self):
        # '27 8' era 278 y '26 5' era 265: una sola unión hace cuadrar las sumas
        self.assertEqual(rf._numbers(" 27 8 12 15 281 16 12 559 28 27"), [278, 12, 15, 281, 16, 12, 559, 28, 27])

    def test_missing_figure_is_not_invented(self):
        self.assertIsNone(rf._numbers(" 136 0 2 157 0 4 293 6"))


class ClubTest(unittest.TestCase):
    def setUp(self):
        rf.KNOWN_CLUBS.clear()
        rf.register_clubs(["CDE Arqueros del Norte"])

    def test_known_club_is_split_from_the_name(self):
        self.assertEqual(rf.split_name_club("Eduardo Cruz Gutiérrez CDE Arqueros del Norte"),
                         ("Eduardo Cruz Gutiérrez", "CDE Arqueros del Norte"))

    def test_club_with_cde_prefix_is_found_even_if_unknown(self):
        self.assertEqual(rf.split_name_club("Ana Gil CDE Otro Club"), ("Ana Gil", "CDE Otro Club"))

    def test_split_words_in_club_use_the_variant_with_fewest_spaces(self):
        clubs = pd.Series(["Ar queros de Xabali", "Arqueros de Xabali", "Arque ros de Xabali", None])
        unified = rf._unify_club_variants(clubs)
        self.assertEqual(set(unified.dropna()), {"Arqueros de Xabali"})


class AccumulatedMatchTest(unittest.TestCase):
    def setUp(self):
        self.accumulated = pd.DataFrame({
            "archer_name": ["Mariano Terán González", "Mónica Pérez Echevarría", "Luis Gil"],
            "division_name": ["Recurvo", "Recurvo", "Compuesto"],
            "club_name": ["Club A", "Club B", "Club C"], "tirada_4": [570, 540, 590]})

    def test_broken_accents_still_match_when_the_total_is_equal(self):
        tirada = pd.DataFrame({"archer_name": ["Mariano Ter`N Gonz`Lez", "Monica Perez Echevarr A", "Luis Gil"],
                               "division_name": ["Recurvo", "Recurvo", "Compuesto"], "total_score": [570, 540, 590]})
        matches, approximate = rf._match_sala(tirada, self.accumulated, 4)
        self.assertEqual(len(matches), 3)
        self.assertEqual(approximate, 2)

    def test_similar_name_with_another_total_is_not_matched(self):
        tirada = pd.DataFrame({"archer_name": ["Mariano Ter`N Gonz`Lez"], "division_name": ["Recurvo"], "total_score": [500]})
        matches, _ = rf._match_sala(tirada, self.accumulated, 4)
        self.assertEqual(matches, {})

    def test_cross_check_counts_equal_and_different_totals(self):
        tirada = pd.DataFrame({"archer_name": ["Luis Gil", "Mónica Pérez Echevarría"],
                               "division_name": ["Compuesto", "Recurvo"], "total_score": [590, 541]})
        same, different, missing, _ = rf._cross_check_sala(tirada, 4, self.accumulated)
        self.assertEqual((same, different, missing), (1, 1, 1))


if __name__ == "__main__":
    unittest.main()
