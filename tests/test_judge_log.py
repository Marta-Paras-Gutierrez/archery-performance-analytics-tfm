"""Registro de la competición del juez."""

import unittest

from src.services import judge_log as jl


class EntriesTest(unittest.TestCase):
    def test_orden_de_turnos(self):
        self.assertEqual(jl.turn_order(1), ["AB", "CD"])
        self.assertEqual(jl.turn_order(2), ["CD", "AB"])

    def test_siguiente_entrada(self):
        self.assertEqual(jl.next_entry(None, 10), {"series": 1, "end": 1, "turn": "AB"})
        self.assertEqual(jl.next_entry({"series": 1, "end": 1, "turn": "AB"}, 10), {"series": 1, "end": 1, "turn": "CD"})
        self.assertEqual(jl.next_entry({"series": 1, "end": 1, "turn": "CD"}, 10), {"series": 1, "end": 2, "turn": "AB"})
        self.assertEqual(jl.next_entry({"series": 1, "end": 10, "turn": "CD"}, 10), {"series": 2, "end": 1, "turn": "CD"})
        self.assertEqual(jl.next_entry({"series": 2, "end": 3, "turn": "CD"}, 10), {"series": 2, "end": 3, "turn": "AB"})
        self.assertEqual(jl.next_entry({"series": 2, "end": 6, "turn": "AB"}, 6), {"series": 3, "end": 1, "turn": "AB"})

    def test_sin_letra(self):
        self.assertEqual(jl.next_entry({"series": 1, "end": 2, "turn": "-"}, 6), {"series": 1, "end": 3, "turn": "-"})
        self.assertEqual(jl.next_entry({"series": 1, "end": 6, "turn": "-"}, 6), {"series": 2, "end": 1, "turn": "-"})

    def test_registrar_y_errores(self):
        log = jl.new_log("sala")
        self.assertEqual(log["per_series"], 10)
        self.assertEqual(jl.new_log("outdoor")["per_series"], 6)
        self.assertIsNone(jl.add_entry(log, 1, 1, "AB", "10:00"))
        self.assertEqual(jl.add_entry(log, 1, 1, "AB", "10:05"), "Esa entrada ya está registrada.")
        self.assertEqual(jl.add_entry(log, 1, 11, "AB", "10:05"), "El número de tanda va de 1 a 10.")
        self.assertEqual(jl.add_entry(log, 1, 2, "AB", ""), "Indica la hora de entrada.")
        self.assertEqual(len(log["entries"]), 1)


class SuspensionTest(unittest.TestCase):
    def test_otro_exige_detalle(self):
        log = jl.new_log()
        self.assertIn("detalle", jl.suspend(log, "Otro (indicar)", "", "11:00"))
        self.assertIsNone(log["suspension"])
        self.assertIsNone(jl.suspend(log, "Meteorología", "", "11:00"))
        self.assertTrue(log["suspension"]["active"])
        jl.resume(log, "11:40")
        self.assertEqual((log["suspension"]["active"], log["suspension"]["resumed"]), (False, "11:40"))


class ScheduleTest(unittest.TestCase):
    def test_texto_para_el_acta(self):
        log = jl.new_log()
        self.assertIsNone(jl.add_training(log, "09:00", ""))
        self.assertIn("hora", jl.add_training(log, "", "x"))
        log["starts"]["Ronda 1"] = "10:00"
        jl.suspend(log, "Otro (indicar)", "granizo", "11:00")
        text = jl.schedule_text(log, retired=2)
        self.assertEqual(text.splitlines()[0], "HORARIOS DE LA COMPETICIÓN:")
        self.assertIn("  Práctica oficial: 09:00", text)
        self.assertIn("  Ronda 1: 10:00", text)
        self.assertIn("  Ronda 2: hh:mm (sin registrar)", text)
        self.assertIn("  Eliminatorias: hh:mm (sin registrar)", text)
        self.assertIn("Otro (indicar) (granizo) desde las 11:00 (sin reanudar).", text)
        self.assertTrue(text.endswith("Se retiran 2 arqueros."))
        jl.resume(log, "11:30")
        self.assertIn("hasta las 11:30", jl.schedule_text(log))
        log["has_bracket"] = False
        self.assertNotIn("Eliminatorias", jl.schedule_text(log))


if __name__ == "__main__":
    unittest.main()
