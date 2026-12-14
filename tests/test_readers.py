"""Lectores de PDF y comprobaciones de las hojas, directamente sobre los PDF ficticios de la demo."""

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.data.read_archeryreg import is_archeryreg_results_pdf, parse_date, read_archeryreg, split_name_and_club
from src.data.read_results import is_results_pdf, read_results
from src.data.read_scorecards import read_scorecards
from src.processing.quality_checks import print_quality_report, run_quality_checks
from src.utils import save_excel

RAW = Path(__file__).resolve().parents[1] / "data_demo" / "raw"


@unittest.skipUnless(list(RAW.glob("*.pdf")), "faltan los PDF de la demo")
class ReadersTest(unittest.TestCase):
    def test_scorecards_give_sheets_and_one_row_per_target(self):
        headers, arrows, _ = read_scorecards(RAW / "demo_campo_hojas_puntuacion.pdf")
        self.assertEqual(len(headers), 23)
        self.assertEqual(len(arrows), 552)

    def test_scorecards_pass_every_quality_check(self):
        headers, arrows, _ = read_scorecards(RAW / "demo_campo_hojas_puntuacion.pdf")
        self.assertEqual(sum(run_quality_checks(headers, arrows).values()), 0)

    def test_quality_check_detects_a_wrong_target_sum(self):
        headers, arrows, _ = read_scorecards(RAW / "demo_campo_hojas_puntuacion.pdf")
        broken = arrows.copy()
        column = next(c for c in broken.columns if "sum" in c.lower() or "score" in c.lower())
        broken.loc[broken.index[0], column] = broken.loc[broken.index[0], column] + 7
        self.assertGreater(sum(run_quality_checks(headers, broken).values()), 0)

    def test_results_by_class_and_division(self):
        self.assertTrue(is_results_pdf(RAW / "demo_sala_resultados.pdf"))
        results, lines, unparsed = read_results(RAW / "demo_sala_resultados.pdf")
        self.assertEqual((len(results), len(unparsed)), (22, 0))
        self.assertTrue(lines)

    def test_archeryreg_results(self):
        self.assertTrue(is_archeryreg_results_pdf(RAW / "demo_aire_libre_resultados.pdf"))
        results, lines, unparsed = read_archeryreg(RAW / "demo_aire_libre_resultados.pdf")
        self.assertEqual((len(results), len(unparsed)), (11, 0))
        self.assertFalse(is_archeryreg_results_pdf(RAW / "demo_sala_resultados.pdf"))

    def test_date_and_name_helpers(self):
        self.assertEqual(str(parse_date("Santander, 11 de enero de 2026")), "2026-01-11")
        self.assertEqual(split_name_and_club("Pérez Ruiz, Ana CDE Club"), ("Pérez Ruiz, Ana", "CDE Club"))

    def test_quality_report_does_not_fail(self):
        print_quality_report({"Suma incorrecta": 0, "Total incorrecto": 2})


class UtilsTest(unittest.TestCase):
    def test_save_excel_writes_every_sheet(self):
        path = Path(tempfile.mkdtemp()) / "t.xlsx"
        save_excel({"a": pd.DataFrame({"x": [1, 2]}), "b": pd.DataFrame({"y": ["u"]})}, path)
        sheets = pd.read_excel(path, sheet_name=None)
        self.assertEqual(set(sheets), {"a", "b"})
        self.assertEqual(len(sheets["a"]), 2)


if __name__ == "__main__":
    unittest.main()
