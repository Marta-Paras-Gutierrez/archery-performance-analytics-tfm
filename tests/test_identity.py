"""Identidad de los arqueros: seudónimos, licencias, duplicados y supresión."""

import tempfile
import unittest
from pathlib import Path

from src.security.pseudonyms import (assign_archer_ids, canonical_key, clean_licence, forget_archer,
                                     load_possible_duplicates, normalize_name)


class NameTest(unittest.TestCase):
    def test_normalize_name(self):
        self.assertEqual(normalize_name("Martín  RUIZ,"), "martin ruiz")

    def test_key_does_not_depend_on_name_order(self):
        self.assertEqual(canonical_key("Pérez, Ana"), canonical_key("Ana Perez"))

    def test_clean_licence(self):
        self.assertEqual(clean_licence(117826.0), "117826")
        self.assertIsNone(clean_licence("sin licencia"))
        self.assertIsNone(clean_licence(None))


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.registry = Path(tempfile.mkdtemp()) / "registry.xlsx"

    def test_same_licence_is_the_same_person_even_with_another_name(self):
        ids = assign_archer_ids(["Ana Perez Ruiz", "Perez Ruiz, Ana M."], self.registry, licences=[111, 111])
        self.assertEqual(ids[0], ids[1])

    def test_same_name_is_the_same_person(self):
        ids = assign_archer_ids(["Ana Perez", "perez ana"], self.registry)
        self.assertEqual(ids[0], ids[1])

    def test_ids_are_sequential_and_start_with_initials(self):
        ids = assign_archer_ids(["Ana Perez Ruiz", "Luis Gil Mora"], self.registry)
        self.assertTrue(ids[0].endswith("-0001") and ids[1].endswith("-0002"))
        self.assertNotIn("Ana", ids[0])

    def test_same_name_other_licence_and_other_club_goes_to_review(self):
        assign_archer_ids(["Ana Perez"], self.registry, licences=[111], clubs=["Club A"])
        ids = assign_archer_ids(["Ana Perez"], self.registry, licences=[222], clubs=["Club B"])
        duplicates = load_possible_duplicates(self.registry)
        self.assertEqual(len(duplicates), 1)
        self.assertNotEqual(ids[0], duplicates.iloc[0]["archer_id_a"])

    def test_same_name_other_licence_same_club_is_the_same_person(self):
        first = assign_archer_ids(["Ana Perez"], self.registry, licences=[111], clubs=["Club A"])
        second = assign_archer_ids(["Ana Perez"], self.registry, licences=[222], clubs=["Club A"])
        self.assertEqual(list(first), list(second))

    def test_forgetting_an_archer_removes_the_name(self):
        ids = assign_archer_ids(["Ana Perez Ruiz"], self.registry)
        forget_archer(self.registry, ids[0])
        again = assign_archer_ids(["Ana Perez Ruiz"], self.registry)
        self.assertNotEqual(ids[0], again[0])


if __name__ == "__main__":
    unittest.main()
