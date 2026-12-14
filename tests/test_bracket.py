"""Cuadro de eliminatorias: mismas pruebas que el prototipo HTML (pruebas.js) más equipos y formato."""

import unittest

from src.services import bracket as B


def archers(n):
    return [{"id": f"A{i + 1}", "score": 700 - i, "tens": 20, "xs": 5} for i in range(n)]


def play_all(entrants):
    results = {}
    for _ in range(40):
        b = B.build(entrants, results)
        open_ = next((m for m in B.all_matches(b) if m["a"]["kind"] == "archer" and m["b"]["kind"] == "archer" and not m["winner"]), None)
        if not open_:
            return b
        a_wins = open_["a"]["seed"] < open_["b"]["seed"] if open_["id"] != "BRONCE" else open_["a"]["archer"]["id"] < open_["b"]["archer"]["id"]
        results = B.set_result(results, open_, {"sa": 6, "sb": 0} if a_wins else {"sa": 0, "sb": 6})
    raise AssertionError("el cuadro no termina")


class SeedsTest(unittest.TestCase):
    def test_colocacion_wa(self):
        self.assertEqual(B.seed_order(4), [1, 4, 2, 3])
        self.assertEqual(B.seed_order(8), [1, 8, 4, 5, 2, 7, 3, 6])
        self.assertEqual(B.seed_order(16), [1, 16, 8, 9, 4, 13, 5, 12, 2, 15, 7, 10, 3, 14, 6, 11])

    def test_uno_y_dos_en_mitades_opuestas(self):
        for size in (4, 8, 16, 32):
            order = B.seed_order(size)
            self.assertTrue(order.index(1) < size / 2 <= order.index(2))
            for i in range(0, size, 2):
                self.assertEqual(order[i] + order[i + 1], size + 1)

    def test_tamano_y_nombres(self):
        self.assertEqual((B.size_for(3), B.size_for(8), B.size_for(9)), (4, 8, 16))
        self.assertEqual([r["name"] for r in B.build(archers(8))["rounds"]], ["1/4 de final", "1/2 final", "Final"])


class BuildTest(unittest.TestCase):
    def test_ocho_sin_byes(self):
        b = B.build(archers(8))
        self.assertTrue(all(not m["bye"] for m in b["rounds"][0]["matches"]))
        self.assertEqual([f"{m['a']['seed']}-{m['b']['seed']}" for m in b["rounds"][0]["matches"]], ["1-8", "4-5", "2-7", "3-6"])

    def test_seis_con_byes_solo_en_la_primera_ronda(self):
        b = B.build(archers(6))
        byes = [m for m in b["rounds"][0]["matches"] if m["bye"]]
        self.assertEqual(sorted((m["a"] if m["a"]["kind"] == "archer" else m["b"])["seed"] for m in byes), [1, 2])
        for rnd in b["rounds"][1:]:
            for m in rnd["matches"]:
                self.assertFalse(m["bye"])
                self.assertNotIn("bye", (m["a"]["kind"], m["b"]["kind"]))
        semi = b["rounds"][1]["matches"][0]
        self.assertEqual((semi["a"]["kind"], semi["b"]["kind"]), ("archer", "tbd"))

    def test_el_ganador_avanza(self):
        b = B.build(archers(8))
        results = B.set_result({}, b["rounds"][0]["matches"][0], {"sa": 6, "sb": 2})
        b = B.build(archers(8), results)
        self.assertEqual(b["rounds"][0]["matches"][0]["winner"], "a")
        self.assertEqual(b["rounds"][1]["matches"][0]["a"]["archer"]["id"], "A1")
        self.assertEqual(b["rounds"][1]["matches"][0]["b"]["kind"], "tbd")

    def test_cuadros_completos(self):
        for n in (8, 6, 3):
            b = play_all(archers(n))
            self.assertEqual([b["podium"][k]["id"] for k in ("gold", "silver", "bronze")], ["A1", "A2", "A3"], n)
        self.assertEqual(play_all(archers(3))["bronze"]["state"], "sin-partido")

    def test_no_presentado_recoloca_y_descarta(self):
        all_ = archers(8)
        b = B.build(all_)
        results = B.set_result({}, b["rounds"][0]["matches"][0], {"sa": 6, "sb": 0})
        b = B.build([a for a in all_ if a["id"] != "A3"], results)
        self.assertEqual(b["count"], 7)
        self.assertEqual(sum(m["bye"] for m in b["rounds"][0]["matches"]), 1)
        self.assertTrue(b["rounds"][0]["matches"][0]["bye"])
        self.assertIn("R0M0", b["dropped"])
        cleaned, removed = B.clean([a for a in all_ if a["id"] != "A3"], results)
        self.assertEqual((cleaned, removed), ({}, 1))

    def test_menos_de_dos(self):
        self.assertIn("error", B.build(archers(1)))

    def test_origen_de_un_hueco(self):
        b = B.build(archers(8))
        self.assertEqual(B.from_label("R0M1", b), "1/4 de final · partido 2")
        self.assertEqual(B.from_label("BRONCE", b), "")


class RankTest(unittest.TestCase):
    def test_orden_empates_y_no_presentados(self):
        rows = [{"id": "B", "score": 600, "tens": 20, "xs": 4}, {"id": "A", "score": 610, "tens": 10, "xs": 1},
                {"id": "C", "score": 600, "tens": 20, "xs": 4}, {"id": "D", "score": 600, "tens": 25, "xs": 0},
                {"id": "N", "score": 999, "tens": 99, "xs": 9, "dns": True}]
        r = B.rank_entrants(rows)
        self.assertEqual([x["id"] for x in r], ["A", "D", "B", "C"])
        self.assertEqual([x["place"] for x in r], [1, 2, 3, 3])
        self.assertEqual([x["tie"] for x in r], [False, False, True, True])

    def test_sin_dieces_ni_x_solo_cuenta_la_puntuacion(self):
        r = B.rank_entrants([{"id": "A", "score": 5}, {"id": "B", "score": 5}])
        self.assertEqual([x["tie"] for x in r], [True, True])


class DecideTest(unittest.TestCase):
    def test_desempate(self):
        self.assertEqual(B.decide({"sa": 5, "sb": 5})["state"], "empate")
        self.assertEqual(B.decide({"sa": 5, "sb": 5, "tba": 10, "tbb": 9})["winner"], "a")
        self.assertEqual(B.decide({"sa": 5, "sb": 5, "tba": 9, "tbb": 9})["state"], "empate-mas-cercana")
        self.assertEqual(B.decide({"sa": 5, "sb": 5, "tba": 9, "tbb": 9, "closer": "b"})["winner"], "b")
        self.assertIsNone(B.decide({"sa": 3})["winner"])
        self.assertIsNone(B.decide(None)["winner"])


class ScoreTest(unittest.TestCase):
    def test_sets(self):
        r = B.match_score("sets", [2, 0, 1, 2, 1], [0, 2, 1, 0, 1])
        self.assertEqual((r["sets_a"], r["sets_b"], r["sa"], r["complete"]), ([2, 0, 1, 2, 1], [0, 2, 1, 0, 1], 6, True))

    def test_sets_corta_al_llegar_a_seis_y_cinco_cinco_es_desempate(self):
        early = B.match_score("sets", [2, 2, 2, 0, 0], [0, 0, 0, 2, 2])
        self.assertEqual((early["sa"], early["sb"], len(early["sets_a"])), (6, 0, 3))
        tie = B.match_score("sets", [2, 0, 2, 0, 1], [0, 2, 0, 2, 1])
        self.assertEqual((tie["sa"], tie["sb"], tie["complete"]), (5, 5, True))

    def test_sets_parcial_e_invalido(self):
        r = B.match_score("sets", [2, 0, 1], [0, 2, None])
        self.assertEqual((r["sa"], r["sb"], r["complete"]), (2, 2, False))
        bad = B.match_score("sets", [2, 2], [0, 1])
        self.assertEqual((bad["sa"], bad["invalid"], bad["complete"]), (2, 1, False))

    def test_compuesto(self):
        r = B.match_score("total", [27, 28, 26, 27, 27], [26, 27, 27, 28, 22])
        self.assertEqual((r["sa"], r["sb"], r["complete"]), (135, 130, True))
        p = B.match_score("total", [27, 28], [26, None])
        self.assertEqual((p["sa"], p["sb"], p["complete"]), (55, 26, False))

    def test_equipos_cuatro_tandas(self):
        win = B.match_score("sets", [2, 2, 1, 2], [0, 0, 1, 0], {"ends": 4})
        self.assertEqual((win["sa"], win["sb"], win["complete"]), (5, 1, True))
        early = B.match_score("sets", [2, 2, 1, 0], [0, 0, 1, 2], {"ends": 4})
        self.assertEqual((early["sa"], early["sb"], len(early["sets_a"])), (5, 1, 3))
        tie = B.match_score("sets", [2, 0, 2, 0], [0, 2, 0, 2], {"ends": 4})
        self.assertEqual((tie["sa"], tie["sb"], tie["complete"]), (4, 4, True))
        self.assertFalse(B.match_score("sets", [2, 0, 2, 0], [0, 2, 0, 2])["complete"])
        mixed = B.match_score("total", [38, 40, 39, 40], [37, 39, 40, 38], {"ends": 4})
        self.assertEqual((mixed["sa"], mixed["sb"], mixed["complete"]), (157, 154, True))
        self.assertFalse(B.match_score("total", [38, 40, 39], [37, 39, 40], {"ends": 4})["complete"])


class ResultDataTest(unittest.TestCase):
    def test_sets_con_marcador_final(self):
        cfg = B.config("indoor", "R", "individual")
        data, clamped = B.result_data("sets", cfg, [2, 2, 2, None, None], [0, 0, 0, None, None])
        self.assertEqual((data["sa"], data["sb"], clamped), (6, 0, False))
        self.assertNotIn("tba", data)

    def test_parcial_no_fija_marcador(self):
        cfg = B.config("indoor", "R", "individual")
        data, _ = B.result_data("sets", cfg, [2, 0, None, None, None], [0, 2, None, None, None])
        self.assertNotIn("sa", data)

    def test_vacio(self):
        cfg = B.config("indoor", "R", "individual")
        self.assertEqual(B.result_data("sets", cfg, [None] * 5, [None] * 5), (None, False))

    def test_compuesto_limita_al_maximo(self):
        cfg = B.config("indoor", "C", "individual")
        data, clamped = B.result_data("total", cfg, [31, 28, 27, 27, 27], [26, 27, 27, 28, 22])
        self.assertTrue(clamped)
        self.assertEqual(data["ea"][0], 30)

    def test_desempate_solo_con_empate(self):
        cfg = B.config("indoor", "C", "individual")
        tie, _ = B.result_data("total", cfg, [27] * 5, [27] * 5, tba=10, tbb=9, closer="a")
        self.assertEqual((tie["tba"], tie["tbb"]), (10, 9))
        self.assertNotIn("closer", tie)                    # las flechas difieren: no hace falta la más cercana
        no_tie, _ = B.result_data("total", cfg, [28] * 5, [27] * 5, tba=10, tbb=9)
        self.assertNotIn("tba", no_tie)
        capped, clamped = B.result_data("total", cfg, [27] * 5, [27] * 5, tba=15, tbb=9)
        self.assertEqual((capped["tba"], clamped), (10, True))


class ConfigTest(unittest.TestCase):
    def test_formato(self):
        c = B.config("indoor", "R", "individual")
        self.assertEqual((c["env"], c["ends"], c["arrows"], c["tie_arrows"], c["max"], c["mode"]), ("sala", 5, 3, 1, 30, "sets"))
        c = B.config("outdoor", "C", "team")
        self.assertEqual((c["env"], c["ends"], c["arrows"], c["tie_arrows"], c["mode"]), ("aire", 4, 6, 3, "total"))
        self.assertEqual(B.config("indoor", "C", "team")["ends"], 5)
        self.assertEqual(B.config("indoor", "T", "mixed")["mode"], "sets")


class TeamsTest(unittest.TestCase):
    def setUp(self):
        self.table = [{"id": f"{c}{s}{i}", "club": c, "division": "R", "sex": s, "score": 600 - i * 5 - (10 if c == "B" else 0)}
                      for c in "AB" for s in "MW" for i in range(4)]
        self.table.append({"id": "Z1", "club": "C", "division": "R", "sex": "M", "score": 500})

    def test_equipo_tres_mejores_del_club(self):
        teams = B.team_rows(self.table, "team", "R", "M")
        self.assertEqual({t["id"] for t in teams}, {"A", "B"})            # el club C no tiene tres
        a = next(t for t in teams if t["id"] == "A")
        self.assertEqual(a["score"], 600 + 595 + 590)
        self.assertEqual(a["club"], "AM0 + AM1 + AM2")

    def test_mixto_mejor_hombre_y_mejor_mujer(self):
        teams = B.team_rows(self.table, "mixed", "R")
        self.assertEqual({t["id"] for t in teams}, {"A", "B"})
        self.assertEqual(next(t for t in teams if t["id"] == "B")["score"], 590 + 590)
        self.assertEqual(B.team_rows(self.table, "mixed", "C"), [])


if __name__ == "__main__":
    unittest.main()
