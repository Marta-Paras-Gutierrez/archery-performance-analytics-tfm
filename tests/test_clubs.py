"""Normalización de nombres de club y tabla de alias."""

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.processing.clubs import apply_club_aliases, club_key, update_alias_table


class ClubKeyTest(unittest.TestCase):
    def test_case_accents_and_prefix_do_not_change_the_club(self):
        self.assertEqual(club_key("CDE ARQUEROS CANTABROS"), club_key("Arqueros Cántabros"))

    def test_punctuation_is_ignored(self):
        self.assertEqual(club_key("C.T. Arco Hierro"), club_key("CT Arco Hierro"))

    def test_different_clubs_stay_different(self):
        self.assertNotEqual(club_key("Arqueros del Norte"), club_key("Arqueros del Sur"))


class AliasTableTest(unittest.TestCase):
    def setUp(self):
        self.path = Path(tempfile.mkdtemp()) / "club_aliases.xlsx"
        self.results = pd.DataFrame({"club_name": ["CDE ARQUEROS CANTABROS", "Arqueros Cántabros",
                                                    "Arqueros Cántabros", "Club Sur"]})

    def test_one_official_name_per_club_and_the_most_readable_one(self):
        table, new = update_alias_table(self.results, self.path)
        self.assertEqual(len(table), 2)
        self.assertEqual(new, 2)
        official = table.set_index("club_key")["club_name"]
        self.assertEqual(official[club_key("Arqueros Cántabros")], "Arqueros Cántabros")

    def test_manual_edits_are_not_overwritten(self):
        table, _ = update_alias_table(self.results, self.path)
        table.loc[table["club_key"] == club_key("Club Sur"), ["club_name", "status"]] = ["Club del Sur", "confirmado"]
        table.to_excel(self.path, index=False)
        again, new = update_alias_table(self.results, self.path)
        self.assertEqual(new, 0)
        self.assertEqual(again.set_index("club_key").loc[club_key("Club Sur"), "club_name"], "Club del Sur")

    def test_apply_keeps_the_original_name(self):
        table, _ = update_alias_table(self.results, self.path)
        applied = apply_club_aliases(self.results, table)
        self.assertEqual(applied["club_name"].nunique(), 2)
        self.assertIn("CDE ARQUEROS CANTABROS", set(applied["club_name_raw"]))


if __name__ == "__main__":
    unittest.main()
