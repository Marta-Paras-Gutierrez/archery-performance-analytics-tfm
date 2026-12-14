"""Competiciones subidas por el arquero y revisión por excepción."""

import unittest

from src.security import access
from src.services import uploads

PDF = b"%PDF-1.4 contenido de prueba"


class UploadsTest(unittest.TestCase):
    def setUp(self):
        self.conn = access.connect(":memory:")

    def send(self, archer="ARQ-1", content=PDF, name="liga.pdf"):
        return uploads.submit(self.conn, archer, "sala", "Cantabria", "Liga de ejemplo", name, content)

    def test_validaciones(self):
        for args in (("otro", "Cantabria", "x", "a.pdf", PDF), ("sala", "Narnia", "x", "a.pdf", PDF), ("sala", "Cantabria", " ", "a.pdf", PDF),
                     ("sala", "Cantabria", "x", "a.pdf", b"")):
            with self.assertRaises(ValueError):
                uploads.submit(self.conn, "ARQ-1", *args)
        self.assertEqual(uploads.list_for(self.conn, "ARQ-1"), [])

    def test_cada_arquero_ve_solo_los_suyos(self):
        a = self.send("ARQ-1")
        self.send("ARQ-2", b"%PDF-otro")
        mine = uploads.list_for(self.conn, "ARQ-1")
        self.assertEqual([r["upload_id"] for r in mine], [a])
        self.assertEqual(mine[0]["status"], "pending")
        self.assertNotIn("content", mine[0])

    def test_controles_y_revision_por_excepcion(self):
        good = self.send()
        dup = self.send("ARQ-2")                                  # el mismo archivo otra vez
        fake = self.send("ARQ-3", b"no es un pdf")
        self.assertTrue(uploads.passes(self.conn, good))
        self.assertFalse(uploads.passes(self.conn, dup))
        self.assertFalse(uploads.passes(self.conn, fake))
        fail, ok = uploads.pending(self.conn)
        self.assertEqual([r["upload_id"] for r in ok], [good])
        self.assertEqual({r["upload_id"] for r in fail}, {dup, fake})
        self.assertIn((False, "No está duplicado"), uploads.checks(self.conn, dup))

    def test_aprobar_rechazar_y_aprobar_los_que_pasan(self):
        good = self.send()
        other = self.send("ARQ-2", b"%PDF-distinto")
        bad = self.send("ARQ-3", b"nada")
        self.assertEqual(uploads.approve_passing(self.conn, "admin"), 2)
        self.assertTrue(uploads.decide(self.conn, bad, False, "admin"))
        self.assertFalse(uploads.decide(self.conn, bad, True, "admin"))          # ya resuelto
        self.assertEqual({r["upload_id"]: r["status"] for r in uploads.resolved(self.conn)}, {good: "approved", other: "approved", bad: "rejected"})
        self.assertEqual(uploads.pending(self.conn), ([], []))
        acciones = [r["action"] for r in access.audit_rows(self.conn)]
        self.assertEqual(acciones.count("archivo subido aprobado"), 2)

    def test_un_rechazado_no_cuenta_como_original_de_un_duplicado(self):
        first = self.send(content=b"%PDF-igual")
        uploads.decide(self.conn, first, False, "admin")
        second = self.send("ARQ-2", b"%PDF-igual")
        self.assertTrue(uploads.passes(self.conn, second))

    def test_retirar_solo_pendientes_y_propios(self):
        a = self.send()
        self.assertFalse(uploads.delete_own(self.conn, "ARQ-2", a))
        self.assertTrue(uploads.delete_own(self.conn, "ARQ-1", a))
        b = self.send("ARQ-1", b"%PDF-b")
        uploads.decide(self.conn, b, True, "admin")
        self.assertFalse(uploads.delete_own(self.conn, "ARQ-1", b))

    def test_contenido_y_supresion(self):
        a = self.send()
        self.assertEqual(uploads.content_of(self.conn, a), PDF)
        self.assertIsNone(uploads.content_of(self.conn, 999))
        access.forget_archer_access(self.conn, "ARQ-1")
        self.assertEqual(uploads.list_for(self.conn, "ARQ-1"), [])

    def test_archivo_demasiado_grande(self):
        big = self.send("ARQ-1", b"%PDF-" + b"0" * (uploads.MAX_BYTES + 1))
        self.assertFalse(uploads.passes(self.conn, big))


if __name__ == "__main__":
    unittest.main()
