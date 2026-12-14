"""Cuadro de eliminatorias: clasificación, cabezas de serie, byes, marcadores por tandas y avance.

Port de docs/mockup/prototipo/bracket.js (mismas reglas y mismos tests). Un hueco vacío solo es «bye» en la primera ronda;
en las siguientes significa «rival aún desconocido» (kind «tbd»). Los marcadores viven en un dict {id_partido: resultado}.
"""

import logging
from math import log2

logger = logging.getLogger(__name__)

DEFAULT_ENDS = 5

# Formato del partido según la tabla de la RFETA: tandas, flechas por tanda y flechas de desempate (una por componente).
FORMATS = {
    "sala": {"distance": "18 m, todas las clases",
             "R": {"individual": (5, 3, 1), "mixed": (4, 4, 2), "team": (4, 6, 3)},
             "C": {"individual": (5, 3, 1), "mixed": (4, 4, 2), "team": (5, 6, 3)}},
    "aire": {"distance": "según clase: 70/60/40 m en recurvo; 50/40 m en compuesto",
             "R": {"individual": (5, 3, 1), "mixed": (4, 4, 2), "team": (4, 6, 3)},
             "C": {"individual": (5, 3, 1), "mixed": (4, 4, 2), "team": (4, 6, 3)}},
}
ENCOUNTERS = {"individual": "Individual", "mixed": "Equipo mixto", "team": "Equipo"}


def config(install, division, encounter):
    """Tandas, flechas por tanda, desempate, máximo por tanda y modo de marcador («sets» en recurvo y desnudo, «total» en compuesto)."""
    env = "sala" if install in ("sala", "indoor") else "aire"
    ends, arrows, tie_arrows = FORMATS[env]["C" if division == "C" else "R"][encounter]
    return {"env": env, "ends": ends, "arrows": arrows, "tie_arrows": tie_arrows, "max": arrows * 10,
            "mode": "total" if division == "C" else "sets", "unit": "tandas" if division == "C" else "sets"}


def rank_entrants(rows):
    """Orden por puntuación, dieces y X (de mayor a menor). Los empates exactos comparten puesto y se marcan con tie."""
    key = lambda r: (r["score"], r.get("tens", 0), r.get("xs", 0))          # noqa: E731
    sorted_rows = sorted((r for r in rows if not r.get("dns")), key=key, reverse=True)
    out, place = [], 0
    for i, row in enumerate(sorted_rows):
        same = i > 0 and key(sorted_rows[i - 1]) == key(row)
        if not same:
            place = i + 1
        ties_next = i + 1 < len(sorted_rows) and key(sorted_rows[i + 1]) == key(row)
        out.append({**row, "place": place, "tie": bool(same or ties_next)})
    return out


def seed_order(size):
    """Colocación estándar de la WA: 1-N, ..., con 1 y 2 en mitades opuestas."""
    order = [1, 2]
    while len(order) < size:
        n = len(order) * 2
        order = [x for s in order for x in (s, n + 1 - s)]
    return order


def size_for(count):
    size = 2
    while size < count:
        size *= 2
    return size


def round_name(matches):
    return {1: "Final", 2: "1/2 final"}.get(matches, f"1/{matches} de final")


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def decide(res):
    """Gana quien tenga más; si empatan, la flecha de desempate; si vuelve a empatar, la más cercana al centro."""
    if not res or not _num(res.get("sa")) or not _num(res.get("sb")):
        return {"winner": None, "state": "pendiente"}
    if res["sa"] != res["sb"]:
        return {"winner": "a" if res["sa"] > res["sb"] else "b", "state": "jugado"}
    if _num(res.get("tba")) and _num(res.get("tbb")):
        if res["tba"] != res["tbb"]:
            return {"winner": "a" if res["tba"] > res["tbb"] else "b", "state": "desempate"}
        if res.get("closer") in ("a", "b"):
            return {"winner": res["closer"], "state": "desempate"}
        return {"winner": None, "state": "empate-mas-cercana"}
    return {"winner": None, "state": "empate"}


def match_score(mode, ea, eb, cfg=None):
    """Marcador por tandas. «sets»: puntos de set de cada tanda (2, 1-1 o 0-2); gana quien supera la mitad de los posibles
    (6 con 5 tandas, 5 con 4) o, al acabar, quien tiene más. «total»: puntuación acumulada. ea y eb: valores o None si no se ha tirado."""
    ea, eb = list(ea or []), list(eb or [])
    ends = (cfg or {}).get("ends", DEFAULT_ENDS)
    ea += [None] * (ends - len(ea))
    eb += [None] * (ends - len(eb))
    win = ends + 1
    if mode == "total":
        total = lambda e: sum(v for v in e[:ends] if _num(v))          # noqa: E731
        complete = all(_num(ea[i]) and _num(eb[i]) for i in range(ends))
        return {"mode": mode, "sa": total(ea), "sb": total(eb), "sets_a": [], "sets_b": [], "invalid": None, "complete": complete}
    sets_a, sets_b, ta, tb, invalid = [], [], 0, 0, None
    for i in range(ends):
        if ta >= win or tb >= win:
            break
        if not (_num(ea[i]) and _num(eb[i])):
            break
        if ea[i] + eb[i] != 2:
            invalid = i
            break
        sets_a.append(ea[i])
        sets_b.append(eb[i])
        ta += ea[i]
        tb += eb[i]
    return {"mode": mode, "sa": ta, "sb": tb, "sets_a": sets_a, "sets_b": sets_b, "invalid": invalid,
            "complete": ta >= win or tb >= win or len(sets_a) == ends}


def _archer(seed, archer):
    return {"kind": "archer", "seed": seed, "archer": archer}


def _new_match(mid, rnd, index):
    return {"id": mid, "round": rnd, "index": index, "a": None, "b": None, "bye": False, "winner": None, "state": "pendiente", "res": None}


def build(entrants, results=None):
    """entrants: clasificados en orden de cabeza de serie (el primero es el 1). results: {id_partido: {pa, pb, sa, sb, tba, tbb, closer, ...}}."""
    results = results or {}
    count = len(entrants)
    if count < 2:
        return {"error": "Hacen falta al menos 2 participantes para un cuadro.", "count": count}
    size = size_for(count)
    order = seed_order(size)
    rounds, dropped = [], []
    for r in range(int(log2(size))):
        matches = []
        for i in range(size // 2 ** (r + 1)):
            match = _new_match(f"R{r}M{i}", r, i)
            if r == 0:
                sa, sb = order[2 * i], order[2 * i + 1]
                match["a"] = _archer(sa, entrants[sa - 1]) if sa <= count else {"kind": "bye"}
                match["b"] = _archer(sb, entrants[sb - 1]) if sb <= count else {"kind": "bye"}
                match["bye"] = match["a"]["kind"] == "bye" or match["b"]["kind"] == "bye"
            else:
                for side, j in (("a", 2 * i), ("b", 2 * i + 1)):
                    prev = rounds[r - 1]["matches"][j]
                    match[side] = prev[prev["winner"]] if prev["winner"] else {"kind": "tbd", "from": prev["id"]}
            _resolve(match, results, dropped)
            matches.append(match)
        rounds.append({"name": round_name(len(matches)), "matches": matches})
    bronze = _build_bronze(rounds, results, dropped)
    final = rounds[-1]["matches"][0]
    other = lambda w: "b" if w == "a" else "a"          # noqa: E731
    podium = {"gold": final[final["winner"]]["archer"] if final["winner"] else None,
              "silver": final[other(final["winner"])]["archer"] if final["winner"] else None,
              "bronze": bronze[bronze["winner"]]["archer"] if bronze and bronze["winner"] else None}
    return {"size": size, "count": count, "rounds": rounds, "bronze": bronze, "podium": podium, "dropped": dropped}


def _resolve(match, results, dropped):
    """Un partido se resuelve solo si hay dos participantes; un bye avanza al otro sin jugar."""
    a_is, b_is = match["a"]["kind"] == "archer", match["b"]["kind"] == "archer"
    if match["bye"]:
        if match["id"] in results:
            dropped.append(match["id"])             # un marcador viejo en un partido que ahora es bye
        match["winner"] = "a" if a_is else "b"
        match["state"] = "bye"
        return
    if not (a_is and b_is):
        return
    saved = results.get(match["id"])
    if not saved:
        return
    if saved.get("pa") != match["a"]["archer"]["id"] or saved.get("pb") != match["b"]["archer"]["id"]:
        dropped.append(match["id"])                 # los rivales cambiaron: el marcador ya no vale
        return
    match["res"] = saved
    outcome = decide(saved)
    match["winner"], match["state"] = outcome["winner"], outcome["state"]


def _build_bronze(rounds, results, dropped):
    """Bronce: perdedores de las semifinales. Con un bye en la semifinal solo hay un perdedor y no hay partido."""
    if len(rounds) < 2:
        return None
    semis = rounds[-2]["matches"]
    bronze = _new_match("BRONCE", len(rounds) - 1, 1)

    def loser(m):
        if not m["winner"]:
            return {"kind": "tbd", "from": m["id"]}
        if m["bye"]:
            return {"kind": "none"}
        return m["b" if m["winner"] == "a" else "a"]
    bronze["a"], bronze["b"] = loser(semis[0]), loser(semis[1])
    no_a, no_b = bronze["a"]["kind"] == "none", bronze["b"]["kind"] == "none"
    if no_a or no_b:
        bronze["state"] = "sin-partido"
        other = bronze["b"] if no_a else bronze["a"]
        if other["kind"] == "archer":
            bronze["winner"] = "b" if no_a else "a"
        return bronze
    _resolve(bronze, results, dropped)
    return bronze


def set_result(results, match, data):
    """Resultados nuevos con el marcador del partido (guarda los rivales para detectar cambios)."""
    new = dict(results)
    new[match["id"]] = {"pa": match["a"]["archer"]["id"], "pb": match["b"]["archer"]["id"], **data}
    return new


def result_data(mode, cfg, ea, eb, tba=None, tbb=None, closer=None):
    """Marcador a guardar a partir de lo escrito. Devuelve (datos, limitado): datos es None si no hay nada escrito.
    El marcador final solo existe con el partido terminado; el desempate solo con empate. En compuesto se limita cada tanda
    a flechas × 10 y el desempate a flechas de desempate × 10."""
    clamped = False

    def limit(v, top):
        nonlocal clamped
        if v is None:
            return None
        v = max(0, round(v))
        if v > top:
            clamped = True
            return top
        return v
    ea = [limit(v, cfg["max"]) if mode == "total" else v for v in ea]
    eb = [limit(v, cfg["max"]) if mode == "total" else v for v in eb]
    tba, tbb = limit(tba, cfg["tie_arrows"] * 10), limit(tbb, cfg["tie_arrows"] * 10)
    score = match_score(mode, ea, eb, cfg)
    data = {"ea": ea, "eb": eb, "tba": tba, "tbb": tbb, "closer": closer}
    if score["complete"]:
        data.update(sa=score["sa"], sb=score["sb"])
    if data.get("sa") != data.get("sb"):
        data.update(tba=None, tbb=None, closer=None)
    elif tba != tbb:
        data["closer"] = None
    if all(v is None for v in [*ea, *eb, data["tba"], data["tbb"], data["closer"]]):
        return None, clamped
    return {k: v for k, v in data.items() if v is not None or k in ("ea", "eb")}, clamped


def clear_result(results, match_id):
    return {k: v for k, v in results.items() if k != match_id}


def all_matches(bracket):
    return [m for r in bracket["rounds"] for m in r["matches"]] + ([bracket["bronze"]] if bracket.get("bronze") else [])


def clean(entrants, results):
    """Quita los marcadores que ya no corresponden a sus rivales. Devuelve (resultados, cuántos quitó)."""
    removed = 0
    for _ in range(6):
        b = build(entrants, results)
        if b.get("error") or not b["dropped"]:
            break
        for mid in b["dropped"]:
            results = clear_result(results, mid)
            removed += 1
    return results, removed


def from_label(match_id, bracket):
    """Texto de dónde viene un rival aún desconocido: «1/2 final · partido 1»."""
    if match_id == "BRONCE" or not match_id.startswith("R"):
        return ""
    r, m = match_id[1:].split("M")
    return f"{bracket['rounds'][int(r)]['name']} · partido {int(m) + 1}"


def team_rows(table, encounter, division, sex=None):
    """Equipos a partir de una clasificación (filas con club, id, score): tres mejores del club en la misma división y sexo (equipo)
    o mejor hombre y mejor mujer del club en la misma división (mixto). Devuelve filas con id (club), club (miembros) y puntos sumados."""
    by_club = {}
    for r in table:
        if r["division"] != division or (encounter == "team" and r["sex"] != sex):
            continue
        by_club.setdefault((r["club"], r["sex"]), []).append(r)
    teams = []
    if encounter == "team":
        for (club, _), rows in by_club.items():
            top = sorted(rows, key=lambda r: r["score"], reverse=True)[:3]
            if len(top) == 3:
                teams.append({"id": club, "club": " + ".join(r["id"] for r in top), "score": sum(r["score"] for r in top)})
    else:
        clubs = {c for c, _ in by_club}
        for club in sorted(clubs):
            men, women = by_club.get((club, "M")), by_club.get((club, "W"))
            if men and women:
                m = max(men, key=lambda r: r["score"])
                w = max(women, key=lambda r: r["score"])
                teams.append({"id": club, "club": f"{m['id']} + {w['id']}", "score": m["score"] + w["score"]})
    return teams
