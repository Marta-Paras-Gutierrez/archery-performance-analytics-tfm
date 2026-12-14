"""Exporta datos reales seudonimizados de data/archery.db al prototipo HTML (docs/mockup/prototipo/datos_reales.js).

El archivo generado NO se sube a GitHub (está en .gitignore). Solo lleva identificadores
seudonimizados (archer_id), clubes y resultados: nunca nombres.
Uso: python tools/export_demo_data.py [--db data/archery.db] [--out docs/mockup/prototipo/datos_reales.js]
"""

import argparse
import hashlib
import json
import logging
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

logger = logging.getLogger("export_demo_data")

ROOT = Path(__file__).resolve().parents[1]
DIVISIONS = {"R": "Recurvo", "C": "Compuesto", "B": "Desnudo"}      # el resto se muestra con su código
SEX = {"M": "Hombre", "W": "Mujer"}
MINOR_CLASSES = {"Pre-Benjamin", "Benjamin", "Alevin", "Alevin U15", "Infantil", "Sub 15", "Cadete", "Sub 18"}
TYPES = {"outdoor": "outdoor", "indoor": "indoor", "3d": "3d", "field": "field"}


def private_code(archer_id):
    """Código privado de demostración, derivado del identificador (no es el real)."""
    h = hashlib.sha1(("demo-" + archer_id).encode()).hexdigest().upper()
    return f"{h[:4]}-{h[4:8]}"


def load(db_path):
    """Lee competiciones y resultados Gold."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    comps = conn.execute("SELECT DISTINCT competition_id, competition, discipline, start_date FROM gold_results").fetchall()
    rows = conn.execute("SELECT * FROM gold_results").fetchall()
    conn.close()
    return comps, rows


def build(comps, rows):
    """Construye competiciones y arqueros con el formato de data.js."""
    rounds_by_comp = defaultdict(int)
    for r in rows:
        n = (r["round1_score"] is not None) + (r["round2_score"] is not None)
        rounds_by_comp[r["competition_id"]] = max(rounds_by_comp[r["competition_id"]], n or 1)
    competitions, kept = [], set()
    for c in comps:
        if not c["start_date"]:
            logger.warning(f"Sin fecha, no se incluye: {c['competition']}")
            continue
        competitions.append({"id": f"c{c['competition_id']}", "name": c["competition"], "date": c["start_date"],
                             "type": TYPES.get(c["discipline"], c["discipline"]), "planned": min(2, rounds_by_comp[c["competition_id"]])})
        kept.add(c["competition_id"])
    competitions.sort(key=lambda c: c["date"])

    archers = {}
    for r in sorted(rows, key=lambda r: r["start_date"] or ""):
        if r["competition_id"] not in kept:
            continue
        rounds = max(1, (r["round1_score"] is not None) + (r["round2_score"] is not None))
        per_round = round(r["total_score"] / rounds)
        a = archers.setdefault(r["archer_id"], {"results": []})
        a.update(club=r["club_name"] or "", div=r["division_code"], sex=r["sex_code"], age=r["age_class"])
        a["results"].append([f"c{r['competition_id']}", per_round, rounds, r["position"], r["group_size"], r["gap_to_first"] or 0])
    out = {}
    for aid, a in archers.items():
        out[aid] = {"group": f"{DIVISIONS.get(a['div'], a['div'])} · {a['age']} · {SEX.get(a['sex'], a['sex'])}", "club": a["club"],
                    "code": private_code(aid), "shift": 0, "minor": a["age"] in MINOR_CLASSES, "results": a["results"]}
    return competitions, out


def pick_demo(competitions, archers):
    """Elige arqueros para las cuentas de prueba: los de más aire libre, otros con acceso y un menor."""
    outdoor = {c["id"] for c in competitions if c["type"] == "outdoor"}

    def n_out(aid):
        return sum(1 for r in archers[aid]["results"] if r[0] in outdoor)

    adults = sorted((a for a in archers if not archers[a]["minor"]), key=lambda a: (-n_out(a), a))
    minors = sorted((a for a in archers if archers[a]["minor"]), key=lambda a: (-len(archers[a]["results"]), a))
    if len(adults) < 4 or not minors:
        raise ValueError("Hacen falta al menos 4 arqueros adultos y 1 menor con resultados.")
    return {"arquera": adults[0], "todo": adults[1], "acceso1": adults[2], "acceso2": adults[3], "menor": minors[0]}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=str(ROOT / "data" / "archery.db"))
    parser.add_argument("--out", default=str(ROOT / "docs" / "mockup" / "prototipo" / "datos_reales.js"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if not Path(args.db).exists():
        logger.error(f"No existe {args.db}")
        return 1
    comps, rows = load(args.db)
    competitions, archers = build(comps, rows)
    demo = pick_demo(competitions, archers)
    payload = {"competitions": competitions, "archers": archers, "demo": demo}
    Path(args.out).write_text("/* Generado por tools/export_demo_data.py. Datos seudonimizados: no subir a GitHub. */\nwindow.REAL_DATA = "
                              + json.dumps(payload, ensure_ascii=False) + ";\n", encoding="utf-8")
    logger.info(f"{len(competitions)} competiciones y {len(archers)} arqueros escritos en {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
