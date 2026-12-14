"""Datos de las pantallas del frontal (ficha del arquero y alias del entrenador), sin depender de Streamlit.

Aquí vive la lógica que el prototipo HTML tenía en JavaScript: cuál es la competición elegida, las rondas
previstas, si el resultado puede ser una ronda a medias, la puntuación esperada y la evolución por modalidad.
"""

import logging

import pandas as pd

from src.security import pseudonyms
from src.services import archer_sheet

logger = logging.getLogger(__name__)

TYPE_NAMES = {"outdoor": "aire libre", "indoor": "sala", "field": "campo", "3d": "3D"}
MINOR_CLASSES = {"Pre-Benjamin", "Benjamin", "Alevin", "Alevin U15", "Infantil", "Sub 15", "Cadete", "Sub 18"}      # clases de menores de edad
DIVISION_NAMES = {"R": "Recurvo", "C": "Compuesto", "B": "Desnudo"}      # el resto se muestra con su código


def planned_rounds(conn, competition_id):
    """Rondas previstas de una competición: las que disputa la mayoría (máximo 2)."""
    rounds = pd.read_sql_query("SELECT round1_score, round2_score FROM gold_results WHERE competition_id = ?", conn, params=(int(competition_id),))
    if rounds.empty:
        return 1
    shot = rounds.notna().sum(axis=1).clip(lower=1)
    return int(min(2, shot.mode().iloc[0]))


def ficha(conn, archer_id, competition_id=None, rounds=None):
    """Todo lo que muestra la ficha. competition_id y rounds None = la última competición con fecha y sus rondas previstas."""
    results = archer_sheet.results_of(conn, archer_id)
    dated = results[results["start_date"].notna()]
    if dated.empty:
        return {"empty": True, "archer_id": archer_id}
    chosen = dated[dated["competition_id"] == int(competition_id)] if competition_id is not None else dated.tail(1)
    if chosen.empty:
        raise ValueError("El arquero no tiene resultado en esa competición.")
    row = chosen.iloc[0]
    planned = planned_rounds(conn, row["competition_id"])
    rounds = int(rounds or planned)
    partial = int(row["rounds_shot"]) < planned
    discipline = row["discipline"]
    out = {
        "empty": False, "archer_id": archer_id, "row": row, "planned": planned, "rounds": rounds, "partial": partial,
        "group": f"{DIVISION_NAMES.get(row['division_code'], row['division_code'])} · {row['age_class']} · {'Mujer' if row['sex_code'] == 'W' else 'Hombre' if row['sex_code'] == 'M' else row['sex_code']}",
        "club": row["club_name"], "discipline": discipline, "age_unconfirmed": discipline == "field", "type_name": TYPE_NAMES.get(discipline, discipline),
        "competitions": dated[["competition_id", "competition", "start_date"]].sort_values("competition").to_dict("records"),
    }
    out["evolution"] = dated[dated["discipline"] == discipline][["competition_id", "competition", "start_date", "score_round", "rounds_shot"]].assign(
        partial=lambda d: d.apply(lambda r: int(r["rounds_shot"]) < planned_rounds(conn, r["competition_id"]), axis=1)).reset_index(drop=True)
    out["forecast"] = None
    out["forecast_state"] = "not-outdoor"
    if discipline == "outdoor":
        interval, from_data = archer_sheet.range_interval(conn)
        before = results[results["start_date"] < row["start_date"]]
        fc = archer_sheet.forecast(before, row["division_code"], rounds, interval)
        out["interval"], out["interval_from_data"] = interval, from_data
        out["forecast"], out["forecast_state"] = fc, ("ok" if fc else "none")
    return out


def coach_label(access_conn, consent, registry_path=None):
    """Cómo ve el entrenador a un alumno: alias; si no hay, el nombre (solo si el arquero lo compartió); si no, el código."""
    if consent.get("alias"):
        return consent["alias"]
    if consent.get("share_name") and registry_path is not None:
        name = pseudonyms.archer_name(registry_path, consent["archer_id"])
        if name:
            return name
    return consent["archer_id"]


def is_minor(conn, archer_id):
    """Un arquero es menor si su clase de edad más reciente es de menores (los menores suben, no bajan)."""
    results = archer_sheet.results_of(conn, archer_id)
    return (not results.empty) and results["age_class"].iloc[-1] in MINOR_CLASSES


def participation(conn, competition_id):
    """Participación por clase de edad y sexo: [(clase, hombres, mujeres)], para el acta."""
    df = pd.read_sql_query("SELECT age_class, sex_code, COUNT(*) AS n FROM gold_results WHERE competition_id = ? GROUP BY age_class, sex_code",
                           conn, params=(int(competition_id),))
    table = {}
    for _, r in df.iterrows():
        men, women = table.get(r["age_class"], (0, 0))
        table[r["age_class"]] = (men + (r["n"] if r["sex_code"] == "M" else 0), women + (r["n"] if r["sex_code"] == "W" else 0))
    return [(k, int(m), int(w)) for k, (m, w) in sorted(table.items())]
