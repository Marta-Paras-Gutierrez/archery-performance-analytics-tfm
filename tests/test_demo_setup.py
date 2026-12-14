"""Arranque del modo demostración: cuentas de prueba sobre una base ficticia."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.security import access, accounts
from src.services import demo_setup


class DemoSetupTest(unittest.TestCase):
    def setUp(self):
        self.conn = access.connect(Path(tempfile.mkdtemp()) / "access.db")
        accounts.init(self.conn)
        self.gold = sqlite3.connect(":memory:")
        self.gold.execute("CREATE TABLE gold_results (archer_id TEXT)")
        self.gold.executemany("INSERT INTO gold_results VALUES (?)", [("A2",), ("A1",), ("A1",)])

    def test_el_arquero_de_la_demo_es_el_de_mas_resultados(self):
        self.assertEqual(demo_setup.demo_archer(self.gold), "A1")

    def test_crea_las_cuentas_de_prueba_una_sola_vez(self):
        self.assertEqual(demo_setup.seed_accounts(self.conn, self.gold), list(demo_setup.DEMO_ACCOUNTS))
        self.assertEqual(demo_setup.seed_accounts(self.conn, self.gold), [])
        arquera = accounts.authenticate(self.conn, "arquera", demo_setup.DEMO_PASSWORD)
        self.assertEqual((arquera["profiles"], arquera["archer_id"]), (["archer"], "A1"))
        self.assertIsNone(accounts.authenticate(self.conn, "arquera", "otra"))

    def test_no_pisa_las_cuentas_existentes(self):
        accounts.create_account(self.conn, "marta", "clave-larga-1", ["admin"])
        self.assertEqual(demo_setup.seed_accounts(self.conn, self.gold), [])
        self.assertEqual([a["username"] for a in accounts.list_accounts(self.conn)], ["marta"])


if __name__ == "__main__":
    unittest.main()
