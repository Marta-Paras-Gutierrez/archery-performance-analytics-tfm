"""Datos de la ficha del arquero (capa que usa el frontal; no depende de Streamlit).

Todo sale de las tablas Gold y del experimento de la entrega 3: la puntuación esperada es la media
de las tiradas anteriores del arquero en la misma división, con el rango calculado con rondas
completas (src/ml/range_check.py).
"""

import logging

import pandas as pd

from src.ml.range_check import expected_total, interval_per_round, load_predictions

logger = logging.getLogger(__name__)

DEFAULT_INTERVAL = 28.3        # rango por ronda con los datos reales (rondas completas), si no hay datos para calcularlo
LOW_HISTORY = 2                # con tantos resultados previos o menos, el rango es poco fiable


def archer_ids(conn):
    """Identificadores con resultados oficiales."""
    return pd.read_sql_query("SELECT DISTINCT archer_id FROM gold_results ORDER BY archer_id", conn)["archer_id"].tolist()


def results_of(conn, archer_id):
    """Resultados oficiales del arquero, del más antiguo al más reciente (los sin fecha, al final)."""
    df = pd.read_sql_query(
        """SELECT competition_id, competition, discipline, start_date, division_code, sex_code, age_class,
                  club_name, position, group_size, gap_to_first, total_score, round1_score, round2_score
           FROM gold_results WHERE archer_id = ?""", conn, params=(archer_id,), parse_dates=["start_date"])
    df["rounds_shot"] = df[["round1_score", "round2_score"]].notna().sum(axis=1).clip(lower=1)
    df["score_round"] = df["total_score"] / df["rounds_shot"]
    return df.sort_values("start_date", na_position="last").reset_index(drop=True)


def range_interval(conn, discipline="outdoor"):
    """(rango por ronda, calculado con datos reales). Si faltan datos se usa el valor por defecto."""
    try:
        return interval_per_round(load_predictions(conn, discipline)), True
    except (ValueError, KeyError, IndexError) as error:
        logger.warning("No se pudo calcular el rango con los datos: %s; se usa %.1f por ronda", error, DEFAULT_INTERVAL)
        return DEFAULT_INTERVAL, False


def forecast(results, division_code, rounds_planned, interval_round):
    """Puntuación esperada de la próxima tirada en una división (media de sus tiradas anteriores)."""
    previous = results[(results["division_code"] == division_code) & (results["discipline"] == "outdoor")]
    previous = previous[previous["start_date"].notna()]
    if previous.empty:
        return None
    per_round = float(previous["score_round"].mean())
    return {"per_round": round(per_round, 1), "previous": len(previous), "reliable": len(previous) > LOW_HISTORY,
            **expected_total(per_round, rounds_planned, interval_round)}


def target_diffs(conn, archer_id, competition_id):
    """Diferencia de puntos por diana frente al grupo (campo y 3D, hojas de puntuación)."""
    return pd.read_sql_query(
        """SELECT t.target, t.diff_vs_group
           FROM gold_target_performance t JOIN scorecards s ON s.scorecard_id = t.scorecard_id
           WHERE s.archer_id = ? AND s.competition_id = ? ORDER BY t.row_order""",
        conn, params=(archer_id, competition_id))


def competition_table(conn, competition_id):
    """Clasificación de una competición, por grupo (para el juez)."""
    return pd.read_sql_query(
        """SELECT division_code, sex_code, age_class, position, archer_id, club_name, total_score
           FROM gold_results WHERE competition_id = ?
           ORDER BY division_code, sex_code, age_class, position""", conn, params=(competition_id,))


def competitions(conn):
    return pd.read_sql_query(
        "SELECT competition_id, name, discipline, start_date FROM competitions ORDER BY start_date, competition_id", conn)
