"""Cuentas: contraseñas con hash, perfiles y vínculo con el arquero."""

import tempfile
import unittest
from pathlib import Path

from src.security import access, accounts


class AccountsTest(unittest.TestCase):
    def setUp(self):
        self.conn = access.connect(Path(tempfile.mkdtemp()) / "access.db")
        accounts.init(self.conn)

    def test_login_correcto_y_fallido(self):
        accounts.create_account(self.conn, "Marta", "clave-larga-1", ["admin", "judge"])
        self.assertEqual(accounts.authenticate(self.conn, "marta", "clave-larga-1")["profiles"], ["judge", "admin"])
        self.assertIsNone(accounts.authenticate(self.conn, "marta", "otra"))
        self.assertIsNone(accounts.authenticate(self.conn, "nadie", "clave-larga-1"))
        fails = [r for r in access.audit_rows(self.conn) if r["action"] == "inicio de sesión fallido"]
        self.assertEqual(len(fails), 2)

    def test_la_contrasena_no_se_guarda(self):
        accounts.create_account(self.conn, "ana", "clave-larga-1", ["archer"], archer_id="AAA-0001")
        stored = " ".join(str(v) for row in self.conn.execute("SELECT * FROM accounts") for v in row)
        self.assertNotIn("clave-larga-1", stored)

    def test_validaciones(self):
        with self.assertRaises(ValueError):
            accounts.create_account(self.conn, "ana", "corta", ["admin"])
        with self.assertRaises(ValueError):
            accounts.create_account(self.conn, "ana", "clave-larga-1", ["archer"])          # sin archer_id
        with self.assertRaises(ValueError):
            accounts.create_account(self.conn, "ana", "clave-larga-1", ["otro"])
        accounts.create_account(self.conn, "ana", "clave-larga-1", ["coach"])
        with self.assertRaises(ValueError):
            accounts.create_account(self.conn, "ANA", "clave-larga-1", ["coach"])

    def test_perfiles_y_cambio_de_clave(self):
        accounts.create_account(self.conn, "ana", "clave-larga-1", ["coach"])
        accounts.set_profiles(self.conn, "ana", ["judge", "coach"])
        self.assertEqual(accounts.authenticate(self.conn, "ana", "clave-larga-1")["profiles"], ["coach", "judge"])
        with self.assertRaises(ValueError):
            accounts.change_password(self.conn, "ana", "mala", "nueva-clave-2")
        accounts.change_password(self.conn, "ana", "clave-larga-1", "nueva-clave-2")
        self.assertIsNone(accounts.authenticate(self.conn, "ana", "clave-larga-1"))
        self.assertIsNotNone(accounts.authenticate(self.conn, "ana", "nueva-clave-2"))
