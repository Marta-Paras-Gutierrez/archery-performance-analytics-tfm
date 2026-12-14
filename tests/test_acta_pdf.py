"""Acta en PDF: cuatro páginas y texto presente (datos inventados)."""

import io
import unittest

from pypdf import PdfReader

from src.services import acta_pdf

ACTA = {
    "info": {"name": "Liga de Sala 2ª tirada", "place": "Pabellón de ejemplo", "install": "sala", "start": "06-12-2026", "end": "06-12-2026", "president": "Presidente Ficticio"},
    "rating": {"0": {"score": "4", "comment": "Bien"}, "1": {"score": "5"}},
    "checks": {"0": {"state": "ok", "note": "Se cumplen las normas."}},
    "text": {"worked": "La organización."},
    "warnings": [{"type": "Infracciones de equipo", "name": "Arquero Ficticio"}],
    "appeal": "no", "schedule": "HORARIOS DE LA COMPETICIÓN:\n  Ronda 1: 09:00", "adapted": "", "field3d": "", "other": "Sin más.",
    "judges": [{"name": "Juez Ficticio", "role": "Juez", "licence": "0000", "category": "Juez Nivel I"}],
    "sign": {"name": "Presidente Ficticio", "date": "06-12-2026"},
    "participation": [("Sénior", 8, 6), ("Veterano", 2, 1)],
}


class ActaPdfTest(unittest.TestCase):
    def test_cuatro_paginas_y_contenido(self):
        buffer = io.BytesIO()
        pages = acta_pdf.build_acta_pdf(ACTA, buffer)
        self.assertEqual(pages, 4)
        reader = PdfReader(io.BytesIO(buffer.getvalue()))
        self.assertEqual(len(reader.pages), 4)
        text = "\n".join(p.extract_text() for p in reader.pages)
        for expected in ("Liga de Sala 2ª tirada", "Se cumplen las normas.", "Infracciones de equipo", "Juez Ficticio", "Sin más.", "Página 4"):
            self.assertIn(expected, text)

    def test_escudo_insertado_en_las_paginas(self):
        png = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0f01f0005000201a5f645400000000049454e44ae426082")
        con, sin = io.BytesIO(), io.BytesIO()
        self.assertEqual(acta_pdf.build_acta_pdf(ACTA, con, logo_png=png), 4)
        acta_pdf.build_acta_pdf(ACTA, sin)
        self.assertGreater(len(con.getvalue()), len(sin.getvalue()))

    def test_promedio_de_valoraciones(self):
        self.assertEqual(acta_pdf.average_rating(ACTA), 4.5)
        self.assertIsNone(acta_pdf.average_rating({}))

    def test_acta_vacia_no_falla(self):
        self.assertEqual(acta_pdf.build_acta_pdf({}, io.BytesIO()), 4)
