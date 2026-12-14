"""Puntuación de tiradas con teclado y comparación con las anteriores."""

import unittest

from src.services import scoring


def ends_of(labels, per_end):
    return [{"arrows": labels[i:i + per_end], "extra": False} for i in range(0, len(labels), per_end)]


def session(day, labels, fmt="wa18", distance=18, face="wa18"):
    per_end = scoring.FORMATS[fmt]["per_end"] or 3
    return {"session_id": day, "day": day, "format": fmt, "distance": distance, "face": face, "ends": ends_of(labels, per_end)}


class ScoringTest(unittest.TestCase):
    def test_valores(self):
        self.assertEqual([scoring.value_of(x) for x in ("X", "10", "1", "M", "5X", "5")], [10, 10, 1, 0, 5, 5])

    def test_teclas_por_diana(self):
        self.assertEqual(len(scoring.labels_for("wa18")), 12)
        self.assertEqual(scoring.labels_for("wa40x5"), ["X", "10", "9", "8", "7", "6", "M"])
        self.assertEqual(scoring.labels_for("nfaa5"), ["5X", "5", "4", "M"])

    def test_nfaa_el_aro_x_vale_5_y_cuenta_como_x(self):
        st = scoring.stats(ends_of(["5X", "5", "4", "M", "5X"], 5), "nfaa5")
        self.assertEqual((st["total"], st["xs"], st["misses"], st["max"]), (19, 2, 1, 25))

    def test_nfaa_admite_varias_flechas_en_la_misma_mancha(self):
        # en el teclado no hay manchas: tres cincos seguidos suman 15 sin anular ninguno
        self.assertEqual(scoring.stats(ends_of(["5", "5", "5", "5", "5"], 5), "nfaa5")["total"], 25)

    def test_totales_de_una_tanda_de_sala(self):
        st = scoring.stats(ends_of(["X", "10", "9", "M", "8", "7"], 3), "wa18")
        self.assertEqual((st["total"], st["xs"], st["tens"], st["hits"], st["misses"]), (44, 1, 2, 5, 1))

    def test_las_tandas_extra_no_cuentan(self):
        ends = ends_of(["10", "10", "10"], 3) + [{"arrows": ["10", "10", "10"], "extra": True}]
        self.assertEqual(scoring.stats(ends, "wa18")["arrows"], 3)

    def test_las_flechas_se_muestran_de_mayor_a_menor(self):
        self.assertEqual(scoring.sorted_labels(["8", "M", "10", "X", "9", "10"]), ["X", "10", "10", "9", "8", "M"])
        self.assertEqual(scoring.sorted_labels(["4", "5", "5X", "M", "5"]), ["5X", "5", "5", "4", "M"])

    def test_validar_una_tanda(self):
        self.assertIsNone(scoring.check_end("wa18", ["X", "9", "M"], 3))
        self.assertIn("3 flechas", scoring.check_end("wa18", ["X", "9"], 3))
        self.assertIn("Falta", scoring.check_end("wa18", ["X", "—", "9"], 3))
        self.assertIn("no válido", scoring.check_end("wa40x5", ["X", "5", "9"], 3))      # el 5 no existe en 6-X

    def test_tirada_completa(self):
        self.assertTrue(scoring.is_complete("wa18", ends_of(["9"] * 60, 3)))
        self.assertFalse(scoring.is_complete("wa18", ends_of(["9"] * 57, 3)))
        self.assertFalse(scoring.is_complete("free", ends_of(["9"] * 60, 3)))
        self.assertTrue(scoring.is_complete("nfaa", ends_of(["5"] * 60, 5)))

    def test_ronda_equivalente(self):
        self.assertEqual(scoring.round_equivalent("wa70", 7.0), 252)
        self.assertEqual(scoring.round_equivalent("wa18", 9.0), 270)
        self.assertIsNone(scoring.round_equivalent("free", 9.0))

    def test_comparar_con_las_anteriores_del_mismo_formato_y_distancia(self):
        previous = [session("2026-01-01", ["8"] * 60), session("2026-02-01", ["9"] * 60), session("2026-03-01", ["10"] * 60),
                    session("2026-03-05", ["10"] * 30, distance=25),                    # otra distancia: no entra
                    session("2026-03-06", ["10"] * 30, fmt="free", distance=18)]        # otro formato: no entra
        current = session("2026-04-01", ["9"] * 60)
        r = scoring.compare(previous, current)
        self.assertEqual(r["state"], "ok")
        self.assertEqual(r["n"], 3)
        self.assertAlmostEqual(r["avg"], 9.0)
        self.assertAlmostEqual(r["diff"], 0.0)
        self.assertEqual(r["rank"], 2)            # solo una anterior es mejor (la de 10)
        self.assertTrue(r["reliable"])

    def test_record_personal_solo_con_tirada_completa(self):
        previous = [session("2026-01-01", ["8"] * 60), session("2026-02-01", ["9"] * 60), session("2026-03-01", ["9"] * 60)]
        self.assertTrue(scoring.compare(previous, session("2026-04-01", ["10"] * 60))["personal_best"])
        self.assertFalse(scoring.compare(previous, session("2026-04-01", ["10"] * 30))["personal_best"])    # incompleta

    def test_una_tirada_incompleta_se_compara_por_media_por_flecha(self):
        previous = [session("2026-01-01", ["8"] * 60)]
        r = scoring.compare(previous, session("2026-02-01", ["9"] * 30))
        self.assertAlmostEqual(r["diff"], 1.0)
        self.assertFalse(r["reliable"])

    def test_solo_cuentan_las_tiradas_anteriores_en_fecha(self):
        previous = [session("2026-06-01", ["10"] * 60)]
        self.assertEqual(scoring.compare(previous, session("2026-02-01", ["9"] * 60))["state"], "none")

    def test_se_compara_con_las_ultimas_cinco(self):
        previous = [session(f"2026-01-0{i}", ["5"] * 60) for i in range(1, 8)]
        self.assertEqual(scoring.compare(previous, session("2026-02-01", ["9"] * 60))["n"], 5)

    def test_primera_tirada(self):
        r = scoring.compare([], session("2026-02-01", ["9"] * 60))
        self.assertEqual((r["state"], r["n"], r["diff"]), ("none", 0, None))


if __name__ == "__main__":
    unittest.main()
