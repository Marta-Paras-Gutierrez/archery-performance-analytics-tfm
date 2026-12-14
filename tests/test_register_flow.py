"""Flujo de anotación: tandas, deshacer, tanda extra y regla de la doble flecha."""

import unittest

from src.services import register_flow as rf
from src.services import scoring


def draft(fmt="wa18", face="wa18", per_end=3):
    return rf.new_draft(fmt, face, 18, per_end, "2026-03-01")


def press(d, labels):
    for lab in labels:
        rf.add_arrow(d, lab)


class RegisterFlowTest(unittest.TestCase):
    def test_una_tanda_se_cierra_al_completarse(self):
        d = draft()
        press(d, ["10", "9"])
        self.assertEqual((len(d["ends"]), len(d["current"])), (0, 2))
        press(d, ["X"])
        self.assertEqual((len(d["ends"]), d["current"]), (1, []))
        self.assertEqual(d["ends"][0]["arrows"], ["10", "9", "10"])         # en sala la X se anota como 10

    def test_en_sala_no_hay_x_y_en_aire_libre_si(self):
        self.assertNotIn("X", scoring.labels_for("wa18", "wa18"))
        self.assertIn("X", scoring.labels_for("wa70", "wa70"))
        d = rf.new_draft("wa70", "wa70", 70, 6, "2026-03-01")
        press(d, ["X"])
        self.assertEqual(d["current"][0]["label"], "X")

    def test_etiqueta_que_no_existe_en_la_diana(self):
        d = draft(face="wa40x5")
        self.assertFalse(rf.add_arrow(d, "5"))
        self.assertEqual(d["current"], [])

    def test_bloqueo_al_completar_la_parte_oficial_y_tanda_extra(self):
        d = draft()
        press(d, ["9"] * 60)
        self.assertTrue(rf.locked(d))
        self.assertFalse(rf.add_arrow(d, "10"))
        rf.start_extra(d)
        self.assertFalse(rf.locked(d))
        press(d, ["10", "10", "10"])
        self.assertTrue(d["ends"][-1]["extra"])
        self.assertFalse(d["extra_mode"])
        self.assertTrue(rf.locked(d))
        self.assertEqual(scoring.stats(d["ends"], "wa18")["total"], 540)       # la extra no cuenta

    def test_deshacer_quita_la_ultima_flecha_pulsada(self):
        d = draft()
        press(d, ["10", "9", "8", "7"])
        self.assertTrue(rf.undo(d))
        self.assertEqual([s["label"] for s in d["current"]], [])
        self.assertTrue(rf.undo(d))                      # reabre la tanda anterior sin su última flecha
        self.assertEqual([s["label"] for s in d["current"]], ["10", "9"])
        self.assertEqual(d["ends"], [])
        self.assertFalse(rf.undo(draft()))

    def test_deshacer_una_tanda_extra_vuelve_al_modo_extra(self):
        d = draft()
        press(d, ["9"] * 60)
        rf.start_extra(d)
        press(d, ["10", "10", "10"])
        rf.undo(d)
        self.assertTrue(d["extra_mode"])
        self.assertEqual(len(d["current"]), 2)

    def test_triple_dos_flechas_en_la_misma_diana(self):
        d = draft(face="triple40")
        rf.add_arrow(d, "10", {"x": 0, "y": 0, "spot": 1})
        rf.add_arrow(d, "9", {"x": 1, "y": 1, "spot": 1})
        self.assertEqual([s["label"] for s in rf.current_view(d)], ["9", "M"])      # solo puntúa la menor; se muestra de mayor a menor
        self.assertEqual(rf.duplicates(d), 1)
        rf.add_arrow(d, "8", {"x": 2, "y": 2, "spot": 2})
        self.assertEqual(d["ends"][0]["arrows"], ["M", "9", "8"])
        self.assertEqual(scoring.stats(d["ends"], "triple40")["total"], 17)

    def test_triple_tres_en_la_misma_diana_puntua_solo_la_menor(self):
        shots = [{"label": "10", "spot": 0}, {"label": "7", "spot": 0}, {"label": "9", "spot": 0}]
        self.assertEqual([s["label"] for s in scoring.resolve_spots("triple40", shots)], ["M", "7", "M"])

    def test_la_regla_se_recalcula_desde_los_originales(self):
        shots = [{"label": "10", "spot": 1}, {"label": "9", "spot": 1}]
        once = scoring.resolve_spots("triple40", shots)
        twice = scoring.resolve_spots("triple40", once[:1])        # al deshacer la segunda flecha, la primera recupera su valor
        self.assertEqual(twice[0]["label"], "10")

    def test_nfaa_admite_varias_flechas_en_la_misma_mancha(self):
        d = draft("nfaa", "nfaa5", 5)
        for _ in range(5):
            rf.add_arrow(d, "5", {"x": 0, "y": 0, "spot": 2})
        self.assertEqual(d["ends"][0]["arrows"], ["5"] * 5)
        self.assertEqual(rf.duplicates(d), 0)

    def test_hoja_por_series(self):
        d = draft()
        press(d, ["10", "9", "8"] * 20)
        card = scoring.scorecard("wa18", d["ends"])
        self.assertEqual([len(s["rows"]) for s in card["series"]], [10, 10])
        self.assertEqual(card["series"][0]["rows"][0]["arrows"], ["10", "9", "8"])
        self.assertEqual((card["series"][0]["total"], card["series"][1]["total"]), (270, 270))
        self.assertEqual(card["series"][0]["rows"][1]["acc"], 54)

    def test_hoja_con_tanda_extra_aparte(self):
        d = draft()
        press(d, ["9"] * 60)
        rf.start_extra(d)
        press(d, ["M", "10", "X"])
        card = scoring.scorecard("wa18", d["ends"])
        self.assertEqual(card["extra"], [{"arrows": ["10", "10", "M"], "total": 20}])
        self.assertEqual(sum(s["total"] for s in card["series"]), 540)

    def test_colores(self):
        self.assertEqual(scoring.style_of("10", "wa18"), ("#f2c230", "#111111"))
        self.assertEqual(scoring.style_of("M", "wa18"), scoring.MISS_COLORS)
        self.assertEqual(scoring.style_of("5X", "nfaa5")[0], "#f4f4ef")
        self.assertEqual(scoring.style_of("4", "nfaa5")[0], "#1f6fb5")


if __name__ == "__main__":
    unittest.main()
