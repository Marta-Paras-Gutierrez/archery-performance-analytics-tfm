"""Guardado de tiradas propias en la base privada."""

import tempfile
import unittest
from pathlib import Path

from src.security import access
from src.services import own_sessions

ENDS = [{"arrows": ["X", "9", "M"], "extra": False}]


class OwnSessionsTest(unittest.TestCase):
    def setUp(self):
        self.conn = access.connect(Path(tempfile.mkdtemp()) / "access.db")

    def test_guardar_y_listar(self):
        sid = own_sessions.save(self.conn, "A1", "2026-03-01", "wa18", 18, "wa18", ENDS)
        got = own_sessions.list_for(self.conn, "A1")
        self.assertEqual([(g["session_id"], g["day"], g["format"], g["distance"], g["ends"]) for g in got], [(sid, "2026-03-01", "wa18", 18, ENDS)])

    def test_cada_arquero_ve_solo_las_suyas(self):
        own_sessions.save(self.conn, "A1", "2026-03-01", "wa18", 18, "wa18", ENDS)
        self.assertEqual(own_sessions.list_for(self.conn, "A2"), [])

    def export(self, **over):
        session = {"date": "2026-12-01", "distance": 18, "format": "wa18", "face": "wa18",
                   "ends": [{"extra": False, "arrows": ["10", "9", "8"], "shots": [{"label": "10", "x": 0.5, "y": -1.0, "spot": 0}]}]}
        session.update(over)
        return {"app": "archery-performance-analytics", "version": 1, "sessions": [session]}

    def test_importar_desde_la_pwa(self):
        self.assertEqual(own_sessions.import_json(self.conn, "A1", self.export()), (1, 0, []))
        got = own_sessions.list_for(self.conn, "A1")
        self.assertEqual((got[0]["day"], got[0]["ends"][0]["arrows"], got[0]["ends"][0]["shots"][0]["x"]), ("2026-12-01", ["10", "9", "8"], 0.5))
        self.assertEqual(own_sessions.import_json(self.conn, "A1", self.export()), (0, 1, []))      # el mismo archivo otra vez no duplica
        self.assertEqual(len(own_sessions.list_for(self.conn, "A1")), 1)
        self.assertEqual(own_sessions.list_for(self.conn, "A2"), [])

    def test_importar_rechaza_lo_no_valido(self):
        for bad in (None, {"app": "otra", "version": 1, "sessions": []}, {"app": "archery-performance-analytics", "version": 2, "sessions": []},
                    {"app": "archery-performance-analytics", "version": 1, "sessions": "x"}):
            with self.assertRaises(ValueError):
                own_sessions.import_json(self.conn, "A1", bad)
        cases = [self.export(format="campo"), self.export(face="d3g1"), self.export(date="ayer"),
                 self.export(ends=[{"arrows": ["11"]}]), self.export(ends=[]), self.export(ends=[{"arrows": []}])]
        for data in cases:
            done, _, rejected = own_sessions.import_json(self.conn, "A1", data)
            self.assertEqual((done, len(rejected)), (0, 1), data)
        self.assertEqual(own_sessions.list_for(self.conn, "A1"), [])

    def test_importar_mezcla_validas_y_no_validas(self):
        data = self.export()
        data["sessions"].append({**data["sessions"][0], "format": "campo"})
        done, repeated, rejected = own_sessions.import_json(self.conn, "A1", data)
        self.assertEqual((done, repeated, len(rejected)), (1, 0, 1))
        self.assertIn("Tirada 2", rejected[0])

    def test_borrar_solo_las_propias(self):
        sid = own_sessions.save(self.conn, "A1", "2026-03-01", "wa18", 18, "wa18", ENDS)
        self.assertFalse(own_sessions.delete(self.conn, "A2", sid))
        self.assertTrue(own_sessions.delete(self.conn, "A1", sid))
        self.assertEqual(own_sessions.list_for(self.conn, "A1"), [])

    def test_rechaza_formato_desconocido_o_tirada_vacia(self):
        with self.assertRaises(ValueError):
            own_sessions.save(self.conn, "A1", "2026-03-01", "raro", 18, "wa18", ENDS)
        with self.assertRaises(ValueError):
            own_sessions.save(self.conn, "A1", "2026-03-01", "wa18", 18, "wa18", [])

    def test_el_derecho_de_supresion_borra_las_tiradas(self):
        own_sessions.save(self.conn, "A1", "2026-03-01", "wa18", 18, "wa18", ENDS)
        own_sessions.save(self.conn, "A2", "2026-03-01", "wa18", 18, "wa18", ENDS)
        access.forget_archer_access(self.conn, "A1")
        self.assertEqual(own_sessions.list_for(self.conn, "A1"), [])
        self.assertEqual(len(own_sessions.list_for(self.conn, "A2")), 1)


if __name__ == "__main__":
    unittest.main()
