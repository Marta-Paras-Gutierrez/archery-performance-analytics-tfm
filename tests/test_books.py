"""Detección automática de libros del reglamento."""

import unittest

from src.assistant import books


class LanguageTest(unittest.TestCase):
    def test_spanish(self):
        self.assertEqual(books.detectar_idioma("El arquero debe tirar las flechas en el tiempo de la prueba"), "es")

    def test_english(self):
        self.assertEqual(books.detectar_idioma("The archer shall shoot the arrows within the time limit"), "en")


class TitleTest(unittest.TestCase):
    def test_title_between_dashes_goes_in_brackets(self):
        lines = ["Vigente desde 15 de agosto", "Libro 2", "Pruebas y Torneos", "-Eventos-", "Versión 1.0"]
        self.assertEqual(books._titulo(lines), "Pruebas y Torneos (Eventos)")

    def test_number_from_the_cover_or_from_the_file_name(self):
        self.assertEqual(books._numero(["Book 2", "Events"], "x.pdf"), "2")
        self.assertEqual(books._numero(["Para Archery"], "libro_5_1_clasificacion.pdf"), "5.1")
        self.assertIsNone(books._numero(["Normativa"], "2201 - Eventos RFETA.pdf"))

    def test_document_name_comes_from_the_file_without_date_or_code(self):
        self.assertEqual(books._nombre_de_archivo("2201 - Eventos RFETA - 2026-11-11"), "2201 - Eventos RFETA")
        self.assertEqual(books._nombre_de_archivo("Libro 4 - Campo y 3D - 2026-08-15  ES06"), "Libro 4 - Campo y 3D")


class DescriptionTest(unittest.TestCase):
    def test_prompt_lists_books_and_documents_by_language(self):
        libros = [{"numero": "3", "tipo": "libro", "nombre": "Libro 3 – Diana", "idioma": "es"},
                  {"numero": "1", "tipo": "libro", "nombre": "Libro 1 – Constitution (en inglés)", "idioma": "en"},
                  {"numero": None, "tipo": "documento", "nombre": "2201 - Eventos RFETA", "idioma": "es"}]
        texto = books.descripcion_libros(libros)
        self.assertIn("Libro 3 – Diana; Libro 1 – Constitution.", texto)
        self.assertIn("2201 - Eventos RFETA", texto)
        self.assertIn("Los libros 3 están en español", texto)
        self.assertIn("los libros 1 están en inglés", texto)


if __name__ == "__main__":
    unittest.main()
