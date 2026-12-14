"""Mis tiradas: orden, filtro, récords, periodos y descripción de impactos."""

import unittest

from src.services import my_sessions as ms


def sess(i, day, fmt="wa18", face="wa18", n=60, arrow="9", shots=None):
    per = 3
    ends = [{"arrows": [arrow] * per, "shots": shots or [], "extra": False} for _ in range(n // per)]
    return {"session_id": i, "day": day, "format": fmt, "distance": 18, "face": face, "ends": ends}


class MySessionsTest(unittest.TestCase):
    def setUp(self):
        self.list = [sess(1, "2026-10-01", arrow="9"), sess(2, "2026-11-01", arrow="10"), sess(3, "2026-09-01", fmt="wa70", face="wa70", n=72, arrow="8"),
                     sess(4, "2026-11-20", n=30, arrow="7")]

    def test_orden(self):
        ids = lambda o: [s["session_id"] for s in ms.sort_sessions(self.list, o)]      # noqa: E731
        self.assertEqual(ids("date-desc"), [4, 2, 1, 3])
        self.assertEqual(ids("date-asc"), [3, 1, 2, 4])
        self.assertEqual(ids("score-desc"), [2, 3, 1, 4])
        self.assertEqual([self.list[0]["session_id"]], [1])           # la lista original no cambia
        with self.assertRaises(ValueError):
            ms.sort_sessions(self.list, "otro")

    def test_orden_por_formato_agrupa(self):
        labels = [s["format"] for s in ms.sort_sessions(self.list, "format")]
        self.assertEqual(labels, ["wa70", "wa18", "wa18", "wa18"])      # «Aire libre» antes que «Sala»
        self.assertEqual([s["session_id"] for s in ms.sort_sessions(self.list, "format")][1:], [4, 2, 1])

    def test_filtro(self):
        self.assertEqual(len(ms.filter_sessions(self.list, "all")), 4)
        self.assertEqual([s["session_id"] for s in ms.filter_sessions(self.list, "wa70")], [3])

    def test_record_personal_solo_completas(self):
        best = ms.personal_bests(self.list)
        self.assertEqual(best["wa18"], {"id": 2, "total": 600})      # la de 30 flechas está incompleta
        self.assertEqual(best["wa70"]["id"], 3)
        self.assertEqual(ms.personal_bests([sess(9, "2026-01-01", fmt="free", n=30)]), {})

    def test_estado(self):
        self.assertEqual(ms.status_of(self.list[0]), ("completa", 60, 0))
        self.assertEqual(ms.status_of(self.list[3])[0], "incompleta")
        self.assertEqual(ms.status_of(sess(5, "2026-01-01", fmt="free", n=30))[0], "libre")

    def test_formato_por_defecto(self):
        self.assertEqual(ms.default_compare_format(self.list), "wa18")
        self.assertIsNone(ms.default_compare_format([]))

    def test_periodos(self):
        w = ms.training_windows(self.list, "wa18", 30)
        self.assertEqual(len(w), 4)
        self.assertEqual(str(w[-1]["to"]), "2026-11-20")
        self.assertEqual(w[-1]["n"], 2)                  # 2026-11-01 y 2026-11-20
        self.assertEqual(w[-1]["arrows"], 90)
        self.assertAlmostEqual(w[-1]["mean"], (600 + 210) / 90)
        self.assertEqual(w[-2]["n"], 1)                  # 2026-10-01 queda en el periodo anterior
        self.assertEqual(w[-1]["change"], "igual")      # 9,00 frente a 9,00
        self.assertTrue(w[-1]["few"])           # el periodo anterior tiene una sola tirada
        self.assertIsNone(w[0]["mean"])
        self.assertEqual(ms.training_windows(self.list, "free", 30), [])
        self.assertEqual(ms.training_windows([], "wa18"), [])

    def test_cambio_igual_y_baja(self):
        a = [sess(1, "2026-10-05", arrow="9"), sess(2, "2026-10-31", arrow="9")]
        self.assertEqual(ms.training_windows(a, "wa18", 15)[-1]["change"], "igual")
        b = [sess(1, "2026-10-01", arrow="9"), sess(2, "2026-10-31", arrow="8")]
        w = ms.training_windows(b, "wa18", 30)
        self.assertEqual((w[-1]["change"], w[-1]["few"]), ("baja", True))

    def test_cambio_mejora(self):
        c = [sess(1, "2026-10-01", arrow="8"), sess(2, "2026-10-31", arrow="9"), sess(3, "2026-11-05", arrow="9"), sess(4, "2026-09-20", arrow="8")]
        w = ms.training_windows(c, "wa18", 30)
        self.assertEqual((w[-1]["change"], w[-1]["few"]), ("mejora", False))

    def test_impactos(self):
        pts = [{"x": 1.0, "y": 2.0}, {"x": 3.0, "y": 2.0}]
        s = ms.scatter(pts)
        self.assertAlmostEqual(s["cx"], 2.0)
        self.assertAlmostEqual(s["max_spread"], 2.0)
        lines = ms.describe_scatter(pts)
        self.assertIn("Centro del grupo: 2,0 cm a la derecha y 2,0 cm por encima del centro de la diana.", lines)
        self.assertIn("Hay menos de 6 flechas: estos valores son poco estables.", lines)
        self.assertEqual(ms.describe_scatter([]), [])
        self.assertIn("sin desvío", ms.describe_scatter([{"x": 0, "y": 0}])[1])

    def test_posiciones(self):
        s = sess(1, "2026-01-01", n=3, shots=[{"label": "9", "x": 1, "y": 2}, {"label": "9"}, {"label": "9", "x": 0, "y": 0}])
        pts, n = ms.positions(s)
        self.assertEqual((len(pts), n), (2, 3))


if __name__ == "__main__":
    unittest.main()
