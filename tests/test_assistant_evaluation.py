"""Métricas de la evaluación del asistente (con un buscador de mentira y preguntas inventadas)."""

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.assistant import evaluation

QUESTIONS = pd.DataFrame({"pregunta": ["p1", "p2", "p3"], "libro": ["Libro A", "Libro A", ""], "articulo": ["7.3", "2.1.1", "9.9"], "idioma": ["", "", ""]})

FAKE = {
    "p1": [{"libro": "Libro A", "articulo": "7.3.1"}, {"libro": "Libro A", "articulo": "1.1"}],          # acierta en el rango 1 (apartado de 7.3)
    "p2": [{"libro": "Libro A", "articulo": "1.1"}, {"libro": "Libro B", "articulo": "2.1.1"}, {"libro": "Libro A", "articulo": "2.1.1"}],   # rango 3
    "p3": [{"libro": "Libro A", "articulo": "1.1"}],                                                 # no acierta
}


class EvaluationTest(unittest.TestCase):
    def test_normalizar_articulo(self):
        self.assertEqual(evaluation.normalize_article("Artículo 7.3.1."), "7.3.1")
        self.assertEqual(evaluation.normalize_article("AD-2.1"), "ad2.1")

    def test_acierto_exige_libro_y_apartado(self):
        self.assertTrue(evaluation.is_hit({"libro": "Libro A", "articulo": "7.3.1"}, "Libro A", "7.3"))
        self.assertFalse(evaluation.is_hit({"libro": "Libro A", "articulo": "7.30"}, "Libro A", "7.3"))     # 7.30 no es un apartado de 7.3
        self.assertFalse(evaluation.is_hit({"libro": "Libro B", "articulo": "7.3"}, "Libro A", "7.3"))
        self.assertFalse(evaluation.is_hit({"libro": "Libro A", "articulo": ""}, "Libro A", ""))

    def test_metricas(self):
        results = evaluation.evaluate(lambda q, k: FAKE[q][:k], QUESTIONS, k=6)
        self.assertEqual(results["rango"].tolist()[:2], [1, 3])
        self.assertTrue(pd.isna(results["rango"].iloc[2]))
        s = evaluation.summary(results, ks=(1, 3))
        self.assertEqual((s["acierto@1"], s["acierto@3"]), (0.333, 0.667))
        self.assertEqual(s["MRR"], round((1 + 1 / 3 + 0) / 3, 3))

    def test_sin_preguntas_devuelve_las_columnas(self):
        results = evaluation.evaluate(lambda q, k: [], QUESTIONS.iloc[0:0], k=6)
        self.assertTrue(results.empty)
        self.assertIn("acierto", results.columns)
        self.assertEqual(evaluation.summary(results)["preguntas"], 0)
        self.assertTrue(results[~results["acierto"]][["pregunta", "libro", "articulo"]].empty)      # lo que hace el notebook

    def test_k_limita_lo_que_se_mira(self):
        results = evaluation.evaluate(lambda q, k: FAKE[q][:k], QUESTIONS, k=2)
        self.assertTrue(pd.isna(results["rango"].iloc[1]))

    def test_cargar_preguntas(self):
        path = Path(tempfile.mkdtemp()) / "q.xlsx"
        pd.DataFrame({"pregunta": ["a", " "], "libro": ["L", ""], "articulo": ["1.1", ""]}).to_excel(path, index=False)
        table = evaluation.load_questions(path)
        self.assertEqual(len(table), 1)
        pd.DataFrame({"pregunta": ["a"]}).to_excel(path, index=False)
        with self.assertRaises(ValueError):
            evaluation.load_questions(path)
