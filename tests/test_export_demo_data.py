"""Pruebas de tools/export_demo_data.py con una base mínima inventada."""

import importlib.util
import json
import sqlite3
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("export_demo_data", Path(__file__).resolve().parents[1] / "tools" / "export_demo_data.py")
export = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(export)

COLUMNS = ("result_id", "competition_id", "competition", "discipline", "start_date", "archer_id", "division_code", "sex_code",
           "age_class", "club_name", "position", "total_score", "round1_score", "round2_score", "group_size", "gap_to_first")


def make_db(path):
    conn = sqlite3.connect(path)
    conn.execute(f"CREATE TABLE gold_results ({', '.join(COLUMNS)})")
    rows = []
    rid = 0
    for comp, date, disc in ((1, "2026-03-01", "outdoor"), (2, "2026-04-01", "outdoor"), (3, None, "3d")):
        for n in range(1, 6):
            rid += 1
            adult = n != 5
            rows.append((rid, comp, f"Competición {comp}", disc, date, f"AAA-{n:04d}", "R", "M", "Senior" if adult else "Cadete",
                         "Club", n, 600 - 10 * n, 300, 300 - 10 * n, 5, 10 * (n - 1)))
    conn.executemany(f"INSERT INTO gold_results VALUES ({', '.join('?' * len(COLUMNS))})", rows)
    conn.commit()
    conn.close()


def test_export_omite_competiciones_sin_fecha_y_marca_menores(tmp_path):
    db = tmp_path / "archery.db"
    make_db(db)
    comps, rows = export.load(db)
    competitions, archers = export.build(comps, rows)
    assert [c["id"] for c in competitions] == ["c1", "c2"]            # la 3D no tiene fecha
    assert all(c["planned"] == 2 for c in competitions)
    assert archers["AAA-0005"]["minor"] is True and archers["AAA-0001"]["minor"] is False
    assert archers["AAA-0001"]["results"][0] == ["c1", 295, 2, 1, 5, 0]    # puntuación por ronda = total / rondas
    assert "Recurvo" in archers["AAA-0001"]["group"] and "Hombre" in archers["AAA-0001"]["group"]


def test_codigo_privado_es_estable_y_no_es_el_id():
    assert export.private_code("AAA-0001") == export.private_code("AAA-0001")
    assert "AAA" not in export.private_code("AAA-0001") and len(export.private_code("AAA-0001")) == 9


def test_pick_demo_necesita_adultos_y_un_menor(tmp_path):
    db = tmp_path / "archery.db"
    make_db(db)
    competitions, archers = export.build(*export.load(db))
    assert export.pick_demo(competitions, archers)["menor"] == "AAA-0005"


def test_main_escribe_el_archivo_sin_nombres(tmp_path, monkeypatch):
    db = tmp_path / "archery.db"
    out = tmp_path / "datos_reales.js"
    make_db(db)
    monkeypatch.setattr("sys.argv", ["x", "--db", str(db), "--out", str(out)])
    assert export.main() == 0
    text = out.read_text(encoding="utf-8")
    payload = json.loads(text[text.index("{"):text.rindex(";")])
    assert set(payload) == {"competitions", "archers", "demo"}
