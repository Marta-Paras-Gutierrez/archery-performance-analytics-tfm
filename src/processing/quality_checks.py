"""Apartado 2 - Comprobaciones de calidad de la capa Raw."""

import logging
from src.config import MAX_ROUND_SCORE

logger = logging.getLogger(__name__)

ARROW_COLS = ["arrow_1", "arrow_2", "arrow_3"]


def run_quality_checks(headers_df, arrows_df):
    """Compara los datos extraídos con los totales impresos en las hojas.

    Devuelve un diccionario {comprobación: nº de problemas}.
    """
    # Puntos por flecha, con M = 0 / Arrow points, M = 0
    points = arrows_df[ARROW_COLS].replace("M", "0").astype(int)
    checked = arrows_df.copy()
    checked["calc_sum"] = points.sum(axis=1)
    checked["calc_cumulative"] = checked.groupby("page")["target_sum"].cumsum()
    checked["calc_n6"] = (checked[ARROW_COLS] == "6").sum(axis=1)
    checked["calc_n5"] = (checked[ARROW_COLS] == "5").sum(axis=1)

    # Totales calculados por hoja / Computed totals per scorecard
    sheet = checked.groupby("page").agg(
        calc_total=("target_sum", "sum"), calc_n6=("n6", "sum"),
        calc_n5=("n5", "sum"), distinct_targets=("target", "nunique"),
        target_rows=("target", "size"),
    ).reset_index()
    sheet = headers_df.merge(sheet, on="page")      # solo hojas con puntuaciones
    # El nº de dianas depende del campo y de la asistencia (24, 20...): lo normal en esta
    # competición es el valor más frecuente y todas las hojas deben coincidir con él
    usual_targets = int(sheet["distinct_targets"].mode().iloc[0]) if len(sheet) else 0

    return {
        "Suma de diana incorrecta": int((checked["calc_sum"] != checked["target_sum"]).sum()),
        "Acumulado incorrecto": int((checked["calc_cumulative"] != checked["cumulative"]).sum()),
        "Nº de 6 de diana incorrecto": int((checked["calc_n6"] != checked["n6"]).sum()),
        "Nº de 5 de diana incorrecto": int((checked["calc_n5"] != checked["n5"]).sum()),
        "Total de hoja incorrecto": int((sheet["sheet_total"] != sheet["calc_total"]).sum()),
        "Nº de 6 de hoja incorrecto": int((sheet["sheet_n6"] != sheet["calc_n6"]).sum()),
        "Nº de 5 de hoja incorrecto": int((sheet["sheet_n5"] != sheet["calc_n5"]).sum()),
        "Hojas con dianas repetidas": int((sheet["target_rows"] != sheet["distinct_targets"]).sum()),
        f"Hojas con distinto nº de dianas que el habitual ({usual_targets})":
            int((sheet["distinct_targets"] != usual_targets).sum()),
        "Códigos de hoja duplicados": int(headers_df["scorecard_code"].duplicated().sum()),
        "Arquero + división + sexo duplicados": int(headers_df.duplicated(["archer", "division_code", "sex_code"]).sum()),
    }


def print_quality_report(results):
    """Registra cada comprobación: las superadas en DEBUG, las que fallan en WARNING y un resumen en INFO."""
    failed = 0
    for name, problems in results.items():
        if problems == 0:
            logger.debug("%s: OK", name)
        else:
            failed += 1
            logger.warning("%s: %d PROBLEMAS", name, problems)
    logger.info("%d comprobaciones OK, %d con problemas", len(results) - failed, failed)


def count_above_maximum(results_df, discipline):
    """Resultados que superan el máximo posible; una puntuación baja no es un error.

    Máximo por ronda según la modalidad (sala 300, aire libre 360) y, para el total, por el
    número de rondas con puntuación. Sin máximo conocido (campo, 3D...) no se comprueba.
    """
    max_round = MAX_ROUND_SCORE.get(discipline)
    if max_round is None or results_df.empty:
        return 0
    rounds = results_df[["round1_score", "round2_score"]]
    over_round = (rounds > max_round).any(axis=1)
    over_total = results_df["total_score"] > rounds.notna().sum(axis=1).clip(lower=1) * max_round
    return int((over_round | over_total).sum())


def run_results_checks(results_df, unparsed_lines, discipline=None):
    """Comprobaciones de un PDF de resultados; devuelve {comprobación: nº de problemas}.

    Solo se revisan los arqueros con puntuación (los "-" de Archery Reg no tienen puesto).
    Desempate: sala 10 y 9, aire libre X y 10 (tiebreak_1 y tiebreak_2, el mismo orden).
    """
    if "scored" in results_df.columns:
        results_df = results_df[results_df["scored"]]
    group = ["division_name", "class_sex"]
    # Puesto esperado: mayor total, desempate por tiebreak_1 y tiebreak_2; empate total = mismo puesto
    # Sin desempates en el PDF (3D del Bosque, Campeonato 3D) se usa 0 y un empate de puntos puede
    # llevar puestos distintos: se acepta cualquier puesto entre el primero y el último del empate.
    no_tiebreak = results_df["tiebreak_1"].isna()
    key = (results_df["total_score"] * 1_000_000 + results_df["tiebreak_1"].fillna(0) * 1_000
           + results_df["tiebreak_2"].fillna(0))
    by_group = key.groupby([results_df[c] for c in group])
    expected = by_group.rank(method="min", ascending=False)
    expected_last = by_group.rank(method="max", ascending=False)
    position_ok = (expected == results_df["position"]) | (
        no_tiebreak & (results_df["position"] >= expected) & (results_df["position"] <= expected_last))
    with_rounds = results_df.dropna(subset=["round1_score", "round2_score"])
    return {
        "Filas de arquero sin interpretar o recuentos que no cuadran": len(unparsed_lines),
        "Total distinto de la suma de rondas":
            int((with_rounds["round1_score"] + with_rounds["round2_score"]
                 != with_rounds["total_score"]).sum()),
        "Puesto distinto del esperado por puntuación": int((~position_ok).sum()),
        "Puntuación superior al máximo posible": count_above_maximum(results_df, discipline),
        "Arquero repetido en un grupo": int(results_df.duplicated(group + ["archer_name"]).sum()),
        "Club con códigos distintos": int((results_df.groupby("club_name")["club_code"].nunique() > 1).sum())
        if "club_code" in results_df.columns else 0,      # Archery Reg no trae código de club
    }
