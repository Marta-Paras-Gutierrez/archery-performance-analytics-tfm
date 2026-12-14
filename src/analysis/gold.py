"""Apartado 5 - Capa Gold: tablas para el producto (posición y rendimiento del arquero)."""

import logging
import pandas as pd

from src.utils import save_excel

logger = logging.getLogger(__name__)

# Todas las comparaciones se hacen dentro de la misma competición, división y sexo
GOLD_SQL = """
CREATE TABLE gold_scorecard_performance AS
WITH arrow_stats AS (
    SELECT scorecard_id, COUNT(*) AS arrows_shot, SUM(score_label = 'M') AS misses
    FROM arrows
    GROUP BY scorecard_id
)
SELECT s.scorecard_id, s.competition_id, c.discipline, s.archer_id, s.region_code,
       s.division_code, s.sex_code, s.total_score, st.arrows_shot,
       ROUND(1.0 * s.total_score / st.arrows_shot, 2) AS avg_points_per_arrow,
       st.misses,
       ROUND(100.0 * st.misses / st.arrows_shot, 1) AS miss_pct,
       s.total_n6, s.total_n5,
       RANK() OVER (PARTITION BY s.competition_id, s.division_code, s.sex_code
                    ORDER BY s.total_score DESC) AS group_rank,
       COUNT(*) OVER (PARTITION BY s.competition_id, s.division_code, s.sex_code) AS group_size
FROM scorecards s
JOIN competitions c ON c.competition_id = s.competition_id
JOIN arrow_stats st ON st.scorecard_id = s.scorecard_id
WHERE s.has_scores = 1;

CREATE TABLE gold_target_performance AS
WITH target_points AS (
    SELECT scorecard_id, target, MIN(row_order) AS row_order,
           SUM(points) AS target_points, SUM(score_label = 'M') AS misses
    FROM arrows
    GROUP BY scorecard_id, target
)
SELECT t.scorecard_id, s.competition_id, s.division_code, s.sex_code, t.target,
       t.row_order, t.target_points, t.misses,
       ROUND(AVG(t.target_points) OVER (PARTITION BY s.competition_id, s.division_code,
             s.sex_code, t.target), 2) AS group_avg_points,
       ROUND(t.target_points - AVG(t.target_points) OVER (PARTITION BY s.competition_id,
             s.division_code, s.sex_code, t.target), 2) AS diff_vs_group
FROM target_points t
JOIN scorecards s ON s.scorecard_id = t.scorecard_id;

CREATE TABLE gold_results AS
SELECT r.result_id, r.competition_id, c.name AS competition, c.discipline, c.start_date,
       r.archer_id, r.division_code, r.sex_code, r.age_class, r.club_name,
       r.position, r.total_score, r.tiebreak_1, r.tiebreak_2, r.round1_score, r.round2_score,
       COUNT(*) OVER (PARTITION BY r.competition_id, r.division_code, r.sex_code,
                      r.age_class) AS group_size,
       MAX(r.total_score) OVER (PARTITION BY r.competition_id, r.division_code, r.sex_code,
                                r.age_class) - r.total_score AS gap_to_first
FROM results r
JOIN competitions c ON c.competition_id = r.competition_id;

-- Clubes por los que ha pasado cada arquero y cuál es el actual (el de su resultado más reciente)
CREATE TABLE gold_archer_clubs AS
WITH per_club AS (
    SELECT r.archer_id, r.club_name, MIN(c.start_date) AS first_seen,
           MAX(c.start_date) AS last_seen, COUNT(*) AS results
    FROM results r
    JOIN competitions c ON c.competition_id = r.competition_id
    WHERE r.club_name IS NOT NULL
    GROUP BY r.archer_id, r.club_name
)
SELECT archer_id, club_name, first_seen, last_seen, results,
       CASE WHEN last_seen = MAX(last_seen) OVER (PARTITION BY archer_id)
            THEN 1 ELSE 0 END AS is_current
FROM per_club;
"""


def build_gold(conn):
    """Crea las tablas Gold y las devuelve como DataFrames."""
    for table in ["gold_target_performance", "gold_scorecard_performance", "gold_results",
                  "gold_archer_clubs"]:
        conn.execute(f"DROP TABLE IF EXISTS {table}")
    conn.executescript(GOLD_SQL)
    conn.commit()
    performance_df = pd.read_sql_query("SELECT * FROM gold_scorecard_performance", conn)
    target_perf_df = pd.read_sql_query("SELECT * FROM gold_target_performance", conn)
    results_df = pd.read_sql_query("SELECT * FROM gold_results", conn)
    return performance_df, target_perf_df, results_df


def validate_gold(performance_df, target_perf_df, results_df):
    """Comprueba la coherencia de las tablas Gold; lanza ValueError si falla."""
    problems = []

    if performance_df.isna().any().any() or target_perf_df.isna().any().any():
        problems.append("hay valores nulos")
    if not performance_df["scorecard_id"].is_unique:
        problems.append("hay hojas repetidas")
    # Todas las hojas de una competición deben tener las mismas dianas (24, 20...)
    sheet_targets = target_perf_df.groupby(["competition_id", "scorecard_id"]).size()
    if (sheet_targets.groupby("competition_id").nunique() > 1).any():
        problems.append("hay competiciones con hojas de distinto nº de dianas")

    # La suma de las dianas debe coincidir con el total de cada arquero
    target_sums = target_perf_df.groupby("scorecard_id")["target_points"].sum()
    aligned = target_sums.reindex(performance_df["scorecard_id"]).values
    if not (aligned == performance_df["total_score"].values).all():
        problems.append("la suma de dianas no coincide con el total")

    # Los empates son válidos: cada grupo debe tener al menos un primer puesto (puede ser compartido)
    # y ningún puesto puede superar el tamaño del grupo
    groups = ["competition_id", "division_code", "sex_code"]
    first = performance_df[performance_df["group_rank"] == 1]
    if performance_df.groupby(groups).ngroups != first.groupby(groups).ngroups:
        problems.append("algún grupo no tiene primer puesto")
    if (performance_df["group_rank"] > performance_df["group_size"]).any():
        problems.append("hay puestos mayores que el tamaño del grupo")

    if len(results_df):
        if results_df[["position", "total_score", "group_size"]].isna().any().any():
            problems.append("resultados oficiales con valores nulos")
        if (results_df["gap_to_first"] < 0).any():
            problems.append("distancia al primero negativa")

    if problems:
        raise ValueError("Validación Gold fallida: " + "; ".join(problems))
    logger.info(f"{len(performance_df)} resultados y {len(target_perf_df)} filas por diana - OK")
    if len(performance_df):
        n_groups = performance_df.groupby(groups).ngroups
        logger.info(f"{n_groups} grupos; tamaño mínimo de grupo: {performance_df['group_size'].min()}")
        tied = int((first.groupby(groups).size() > 1).sum())
        logger.info(f"{tied} grupo(s) con empate en el primer puesto (válido: se comparte el puesto)")


def archer_club_history(conn):
    """Historial de clubes de cada arquero (tabla gold_archer_clubs)."""
    return pd.read_sql_query("SELECT * FROM gold_archer_clubs ORDER BY archer_id, first_seen", conn)


def save_gold(performance_df, target_perf_df, results_df, gold_dir, clubs_df=None):
    """Guarda las tablas Gold en un único Excel, una hoja por tabla."""
    tables = {"scorecard_performance": performance_df,
              "target_performance": target_perf_df,
              "official_results": results_df}
    if clubs_df is not None:
        tables["archer_clubs"] = clubs_df
    save_excel(tables, gold_dir / "gold_tables.xlsx")


def archer_results(conn, archer_id):
    """Resultados oficiales del arquero, de más antiguo a más reciente (su evolución)."""
    return pd.read_sql_query(
        """SELECT start_date, competition, division_code, age_class, club_name,
                  position, group_size, total_score, gap_to_first, tiebreak_1, tiebreak_2
           FROM gold_results WHERE archer_id = ? ORDER BY start_date""",
        conn, params=(archer_id,))


def archer_profile(conn, archer_id):
    """Ficha de un arquero (por archer_id): una fila por competición con hojas de puntuación.

    Devuelve (ficha, por_diana) o None si no hay datos. por_diana es el detalle de la hoja
    más reciente: posición de cada diana respecto a la media de su grupo.
    """
    profile = pd.read_sql_query(
        """SELECT g.scorecard_id, c.start_date, c.name AS competition, g.archer_id,
                  g.division_code, g.sex_code, g.total_score, g.group_rank, g.group_size,
                  g.avg_points_per_arrow, g.miss_pct
           FROM gold_scorecard_performance g
           JOIN competitions c ON c.competition_id = g.competition_id
           WHERE g.archer_id = ? ORDER BY c.start_date, g.scorecard_id""",
        conn, params=(archer_id,))
    if profile.empty:
        return None
    by_target = pd.read_sql_query(
        """SELECT target, target_points, group_avg_points, diff_vs_group
           FROM gold_target_performance WHERE scorecard_id = ?""",
        conn, params=(int(profile.iloc[-1]["scorecard_id"]),))
    return profile, by_target
