"""Control de acceso: códigos, consentimientos, caducidad y quién ve qué."""

import tempfile
import unittest
from pathlib import Path

from src.security import access


class AccessTest(unittest.TestCase):
    def setUp(self):
        self.conn = access.connect(Path(tempfile.mkdtemp()) / "access.db")
        self.code = access.create_archer_code(self.conn, "AAA-0001")

    def test_code_is_checked_not_stored(self):
        self.assertTrue(access.check_archer_code(self.conn, "AAA-0001", self.code))
        self.assertTrue(access.check_archer_code(self.conn, "AAA-0001", self.code.lower()))
        self.assertFalse(access.check_archer_code(self.conn, "AAA-0001", "0000-0000"))
        stored = " ".join(str(v) for row in self.conn.execute("SELECT * FROM archer_codes") for v in row)
        self.assertNotIn(self.code, stored)

    def test_new_code_replaces_the_old_one(self):
        new = access.create_archer_code(self.conn, "AAA-0001")
        self.assertFalse(access.check_archer_code(self.conn, "AAA-0001", self.code))
        self.assertTrue(access.check_archer_code(self.conn, "AAA-0001", new))

    def test_coach_sees_nothing_until_the_archer_agrees(self):
        consent = access.request_access(self.conn, "coach1", self.code)
        self.assertFalse(access.can_view_sheet(self.conn, "coach", "coach1", "AAA-0001"))
        access.decide(self.conn, consent, True, "AAA-0001")
        self.assertTrue(access.can_view_sheet(self.conn, "coach", "coach1", "AAA-0001"))

    def test_denied_and_revoked_access_is_closed(self):
        consent = access.request_access(self.conn, "coach1", self.code)
        access.decide(self.conn, consent, True, "AAA-0001")
        access.revoke(self.conn, consent, "AAA-0001")
        self.assertFalse(access.can_view_sheet(self.conn, "coach", "coach1", "AAA-0001"))
        again = access.request_access(self.conn, "coach1", self.code)
        access.decide(self.conn, again, False, "AAA-0001")
        self.assertFalse(access.can_view_sheet(self.conn, "coach", "coach1", "AAA-0001"))

    def test_expired_consent_is_not_valid_and_can_be_renewed(self):
        consent = access.request_access(self.conn, "coach1", self.code)
        access.decide(self.conn, consent, True, "AAA-0001")
        self.conn.execute("UPDATE consents SET expires_at = '2000-01-01T00:00:00' WHERE consent_id = ?", (consent,))
        self.assertFalse(access.can_view_sheet(self.conn, "coach", "coach1", "AAA-0001"))
        access.renew(self.conn, consent, "AAA-0001")
        self.assertTrue(access.can_view_sheet(self.conn, "coach", "coach1", "AAA-0001"))

    def test_wrong_code_gives_no_request(self):
        self.assertIsNone(access.request_access(self.conn, "coach1", "XXXX-XXXX"))

    def test_who_can_see_which_sheet(self):
        def view(role, user):
            return access.can_view_sheet(self.conn, role, user, "AAA-0001")

        self.assertTrue(view("archer", "AAA-0001"))
        self.assertFalse(view("archer", "BBB-0002"))
        self.assertFalse(view("judge", "judge1"))
        self.assertTrue(view("admin", "admin"))

    def test_every_action_is_audited(self):
        consent = access.request_access(self.conn, "coach1", self.code)
        access.decide(self.conn, consent, True, "AAA-0001")
        actions = [r["action"] for r in access.audit_rows(self.conn)]
        self.assertIn("consentimiento concedido", actions)
        self.assertIn("acceso solicitado", actions)

    def test_forgetting_an_archer_removes_code_and_consents(self):
        consent = access.request_access(self.conn, "coach1", self.code)
        access.decide(self.conn, consent, True, "AAA-0001")
        access.forget_archer_access(self.conn, "AAA-0001")
        self.assertFalse(access.check_archer_code(self.conn, "AAA-0001", self.code))
        self.assertFalse(access.can_view_sheet(self.conn, "coach", "coach1", "AAA-0001"))


if __name__ == "__main__":
    unittest.main()


class AccessExtrasTest(unittest.TestCase):
    """Alias, menores con tutor, cupo de entrenador y notas."""

    def setUp(self):
        self.conn = access.connect(Path(tempfile.mkdtemp()) / "access.db")
        self.code = access.create_archer_code(self.conn, "AAA-0001")

    def test_menor_necesita_arquero_y_tutor(self):
        cid = access.request_access(self.conn, "coach1", self.code, is_minor=True)
        self.assertEqual(access.decide(self.conn, cid, True, "AAA-0001"), "waiting_guardian")
        self.assertFalse(access.can_view_sheet(self.conn, "coach", "coach1", "AAA-0001"))
        self.assertEqual(access.guardian_decide(self.conn, cid, True, "admin"), "granted")
        self.assertTrue(access.can_view_sheet(self.conn, "coach", "coach1", "AAA-0001"))

    def test_menor_el_tutor_puede_aceptar_primero_o_denegar(self):
        cid = access.request_access(self.conn, "coach1", self.code, is_minor=True)
        self.assertEqual(access.guardian_decide(self.conn, cid, True, "admin"), "waiting_archer")
        self.assertEqual(access.decide(self.conn, cid, True, "AAA-0001"), "granted")
        other = access.request_access(self.conn, "coach2", self.code, is_minor=True)
        self.assertEqual(access.guardian_decide(self.conn, other, False, "admin"), "denied")
        self.assertFalse(access.can_view_sheet(self.conn, "coach", "coach2", "AAA-0001"))

    def test_cupo_del_entrenador(self):
        access.request_access(self.conn, "coach1", self.code, max_archers=1)
        code2 = access.create_archer_code(self.conn, "AAA-0002")
        with self.assertRaises(access.QuotaExceeded):
            access.request_access(self.conn, "coach1", code2, max_archers=1)

    def test_alias(self):
        cid = access.request_access(self.conn, "coach1", self.code)
        access.set_alias(self.conn, cid, "coach1", "  Lucía  ")
        self.assertEqual(access.consents_of_coach(self.conn, "coach1")[0]["alias"], "Lucía")
        access.set_alias(self.conn, cid, "otro", "Hackeado")       # otro entrenador no cambia el alias
        self.assertEqual(access.consents_of_coach(self.conn, "coach1")[0]["alias"], "Lucía")

    def test_notas_solo_con_acceso_vigente(self):
        with self.assertRaises(PermissionError):
            access.send_note(self.conn, "coach1", "AAA-0001", "General", "hola")
        cid = access.request_access(self.conn, "coach1", self.code)
        access.decide(self.conn, cid, True, "AAA-0001")
        access.send_note(self.conn, "coach1", "AAA-0001", "General", "x" * 200)
        notes = access.notes_for(self.conn, "AAA-0001")
        self.assertEqual(len(notes[0]["text"]), access.NOTE_MAX)
        access.revoke(self.conn, cid, "AAA-0001")
        self.assertEqual(access.notes_for(self.conn, "AAA-0001"), [])

    def test_base_antigua_se_migra(self):
        import sqlite3
        path = Path(tempfile.mkdtemp()) / "old.db"
        old = sqlite3.connect(path)
        old.execute("CREATE TABLE consents (consent_id INTEGER PRIMARY KEY AUTOINCREMENT, archer_id TEXT NOT NULL, coach TEXT NOT NULL, "
                    "status TEXT NOT NULL, requested_at TEXT NOT NULL, decided_at TEXT, expires_at TEXT)")
        old.commit()
        old.close()
        conn = access.connect(path)
        self.assertIn("alias", {r["name"] for r in conn.execute("PRAGMA table_info(consents)")})


class SharedConnectionTest(unittest.TestCase):
    def test_conexion_compartida_entre_hilos(self):
        import threading
        with tempfile.TemporaryDirectory() as tmp:
            conn = access.connect(Path(tmp) / "a.db", shared=True)
            errors = []

            def use():
                try:
                    conn.execute("SELECT 1").fetchone()
                except Exception as e:      # noqa: BLE001
                    errors.append(e)
            t = threading.Thread(target=use)
            t.start()
            t.join()
            conn.close()
            self.assertEqual(errors, [])
