"""Apartado 6 - Machine Learning: puntuación esperada de un arquero en su próxima tirada.

Problema (regresión): dado el historial de un arquero en una división, estimar su puntuación
por ronda en la siguiente competición de la misma modalidad (aquí, aire libre); la total de una
tirada completa (dos rondas) es el doble. El resultado alimenta la ficha del arquero ("puntuación
esperada" con un rango) y sirve de referencia para ver si una tirada ha sido mejor o peor de lo normal.

Datos: tabla gold_results (una fila por arquero y competición). Se usan TODOS los resultados,
también los de una sola ronda (principiantes, retiradas por lesión): son puntuaciones válidas, y
al trabajar por ronda (total / rondas disputadas) son comparables con los de dos rondas. Solo
sería un error superar el máximo posible (aire libre 360 por ronda, X = 10), que se comprueba.
Las variables de cada fila se calculan SOLO con competiciones anteriores a la que se predice
(sin fuga de información).
Validación: hacia delante en el tiempo (se entrena con las competiciones anteriores y se
prueba en la siguiente), nunca mezclando pasado y futuro.
"""

import logging
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.config import MAX_ROUND_SCORE
from src.utils import save_excel

logger = logging.getLogger(__name__)

DIVISIONS = ["R", "C", "B", "T", "L", "AS"]
ADULT_CLASSES = {"Senior", "Veterano", "General"}
FEATURES = ["prev_n", "last_minus_mean", "max_minus_mean", "trend", "days_since_last",
            "group_minus_mean", "is_youth"] + [f"div_{d}" for d in DIVISIONS]
RANDOM_STATE = 0
TARGET = "score_round"          # puntuación por ronda disputada


def load_history(conn, discipline="outdoor"):
    """Resultados oficiales de una modalidad con la puntuación por ronda, del más antiguo al más reciente.

    Un resultado con una sola ronda (principiante, retirada por lesión) es válido: se conserva y
    se compara por ronda (total / rondas disputadas). Solo se descarta una puntuación que supere
    el máximo posible, que sería un error de datos.
    """
    df = pd.read_sql_query(
        """SELECT archer_id, division_code, age_class, competition_id, start_date, total_score,
                  round1_score, round2_score
           FROM gold_results WHERE discipline = ? AND total_score IS NOT NULL""",
        conn, params=(discipline,), parse_dates=["start_date"])
    df["rounds_shot"] = df[["round1_score", "round2_score"]].notna().sum(axis=1).clip(lower=1)
    df[TARGET] = df["total_score"] / df["rounds_shot"]
    max_round = MAX_ROUND_SCORE[discipline]
    above = (df[["round1_score", "round2_score"]] > max_round).any(axis=1) | (
        df["total_score"] > df["rounds_shot"] * max_round)
    if above.any():
        logger.warning("%d resultados por encima del máximo (%d por ronda): excluidos", int(above.sum()), max_round)
    else:
        logger.info("0 resultados por encima del máximo (%d por ronda)", max_round)
    logger.info("%d resultados con una sola ronda: se conservan (puntuación por ronda)",
                int((df["rounds_shot"] < 2).sum()))
    df = df[~above].drop(columns=["round1_score", "round2_score"])
    return df.sort_values(["archer_id", "division_code", "start_date"]).reset_index(drop=True)


def build_features(history):
    """Una fila por resultado con las variables del historial previo del mismo arquero y división.

    Todas las variables usan solo resultados anteriores: expanding() sobre la serie desplazada.
    """
    df = history.copy()
    key = ["archer_id", "division_code"]
    past = df.groupby(key)[TARGET].shift(1)                   # resultado anterior
    df["last_score"] = past
    df["prev_n"] = df.groupby(key).cumcount()
    previous = df.assign(_past=past).groupby(key)["_past"]
    df["mean_prev"] = previous.transform(lambda s: s.expanding().mean())
    df["max_prev"] = previous.transform(lambda s: s.expanding().max())
    first_prev = previous.transform("first")
    df["last_minus_mean"] = df["last_score"] - df["mean_prev"]
    df["max_minus_mean"] = df["max_prev"] - df["mean_prev"]
    df["trend"] = (df["last_score"] - first_prev) / df["prev_n"].clip(lower=1)   # cambio medio por tirada
    df["days_since_last"] = df.groupby(key)["start_date"].diff().dt.days
    df["group_mean_prev"] = group_mean_before(df)
    df["group_minus_mean"] = df["group_mean_prev"] - df["mean_prev"]    # arquero frente a su división
    df["is_youth"] = (~df["age_class"].isin(ADULT_CLASSES)).astype(int)
    for division in DIVISIONS:
        df[f"div_{division}"] = (df["division_code"] == division).astype(int)
    return df


def group_mean_before(df):
    """Media de todos los resultados de la misma división en fechas ESTRICTAMENTE anteriores."""
    daily = df.groupby(["division_code", "start_date"])[TARGET].agg(["sum", "count"])
    daily = daily.groupby(level=0).cumsum().groupby(level=0).shift(1)    # acumulado hasta la fecha previa
    means = (daily["sum"] / daily["count"])
    keys = list(zip(df["division_code"], df["start_date"]))
    return pd.Series([means.get(k, np.nan) for k in keys], index=df.index)


def make_models():
    """Baselines (sin entrenamiento) y modelos de ML; todos devuelven la puntuación esperada."""
    return {
        "baseline_ultima": None,
        "baseline_media": None,
        "ridge": make_pipeline(StandardScaler(), Ridge(alpha=10.0)),
        "gradient_boosting": GradientBoostingRegressor(
            n_estimators=100, max_depth=2, learning_rate=0.05, subsample=0.8,
            random_state=RANDOM_STATE),
    }


def predict_with(name, model, rows):
    """Puntuación esperada. Los modelos de ML estiman la diferencia respecto a la media previa."""
    if name == "baseline_ultima":
        return rows["last_score"].to_numpy()
    if name == "baseline_media":
        return rows["mean_prev"].to_numpy()
    return rows["mean_prev"].to_numpy() + model.predict(rows[FEATURES].fillna(0))


def walk_forward(features, min_train_competitions=2):
    """Validación hacia delante: para cada competición se entrena con las anteriores.

    Devuelve las predicciones de todos los modelos sobre las filas de prueba.
    """
    usable = features[features["prev_n"] >= 1].copy()
    dates = sorted(features["start_date"].unique())
    parts = []
    for test_date in dates[min_train_competitions:]:
        train = usable[usable["start_date"] < test_date]
        test = usable[usable["start_date"] == test_date]
        if len(train) < 10 or test.empty:
            continue
        target = train[TARGET] - train["mean_prev"]          # diferencia respecto a la media
        out = test[["archer_id", "division_code", "competition_id", "start_date", "total_score",
                    "rounds_shot", TARGET, "prev_n", "last_score", "mean_prev"]].copy()
        for name, model in make_models().items():
            if model is not None:
                model.fit(train[FEATURES].fillna(0), target)
            out[name] = predict_with(name, model, test)
        out["train_rows"] = len(train)
        parts.append(out)
    if not parts:
        raise ValueError("No hay suficientes competiciones para validar hacia delante.")
    return pd.concat(parts, ignore_index=True)


def evaluate(predictions):
    """MAE y RMSE por ronda de cada modelo (en conjunto y por competición de prueba).

    MAE_total expresa el error en la escala de la tirada realmente disputada
    (predicción por ronda x rondas disputadas).
    """
    names = list(make_models())
    rows = []
    for label, group in [("todas", predictions)] + [
            (str(d.date()), g) for d, g in predictions.groupby("start_date")]:
        for name in names:
            error = group[TARGET] - group[name]
            error_total = group["total_score"] - group[name] * group["rounds_shot"]
            rows.append({"prueba": label, "modelo": name, "filas": len(group),
                         "MAE": round(float(error.abs().mean()), 1),
                         "RMSE": round(float(np.sqrt((error ** 2).mean())), 1),
                         "MAE_total": round(float(error_total.abs().mean()), 1)})
    metrics = pd.DataFrame(rows)
    overall = metrics[metrics["prueba"] == "todas"].set_index("modelo")["MAE"]
    best_baseline = overall[["baseline_ultima", "baseline_media"]].min()
    metrics["mejora_vs_mejor_baseline_%"] = [
        round(100 * (best_baseline - m) / best_baseline, 1) if row == "todas" else None
        for row, m in zip(metrics["prueba"], metrics["MAE"])]
    return metrics


def evaluate_by_completeness(predictions, model):
    """MAE por ronda de un modelo según el resultado tenga una o dos rondas."""
    out = predictions.assign(error=(predictions[TARGET] - predictions[model]).abs())
    summary = out.groupby("rounds_shot")["error"].agg(filas="size", MAE="mean").round(1)
    return summary.reset_index()


def largest_errors(predictions, model, top=10):
    """Las predicciones más erróneas de un modelo, para el análisis de errores."""
    out = predictions.copy()
    out["prediccion"] = out[model].round(0)
    out["error"] = (out[TARGET] - out[model]).round(0)
    out["error_abs"] = out["error"].abs()
    columns = ["archer_id", "division_code", "start_date", "prev_n", "rounds_shot", "last_score",
               TARGET, "prediccion", "error"]
    return out.nlargest(top, "error_abs")[columns]


def predict_next(features, model_name, interval_round):
    """Puntuación esperada por ronda y para una tirada de dos rondas, con rango.

    El rango es la puntuación esperada ± el error absoluto típico (percentil 80) de la
    validación: es una referencia, no una garantía. El rango de la tirada completa es el doble.
    """
    usable = features[features["prev_n"] >= 1]
    train_target = usable[TARGET] - usable["mean_prev"]
    model = make_models()[model_name]
    if model is not None:
        model.fit(usable[FEATURES].fillna(0), train_target)

    # Fila "siguiente": el historial completo pasa a ser el previo
    rows = []
    for (archer, division), group in features.groupby(["archer_id", "division_code"]):
        scores = group[TARGET].to_numpy()
        row = {"archer_id": archer, "division_code": division, "age_class": group["age_class"].iloc[-1],
               "prev_n": len(scores), "last_score": scores[-1], "mean_prev": scores.mean(),
               "max_prev": scores.max(),
               "last_minus_mean": scores[-1] - scores.mean(), "max_minus_mean": scores.max() - scores.mean(),
               "trend": (scores[-1] - scores[0]) / max(len(scores), 1),
               "days_since_last": np.nan,
               "is_youth": int(group["age_class"].iloc[-1] not in ADULT_CLASSES)}
        for d in DIVISIONS:
            row[f"div_{d}"] = int(division == d)
        rows.append(row)
    nxt = pd.DataFrame(rows)
    per_round = predict_with(model_name, model, nxt)
    nxt["esperada_ronda"] = np.round(per_round).astype(int)
    nxt["esperada_2_rondas"] = np.round(2 * per_round).astype(int)
    nxt["rango_bajo"] = np.round(2 * (per_round - interval_round)).clip(min=0).astype(int)
    nxt["rango_alto"] = np.round(2 * (per_round + interval_round)).astype(int)
    return nxt[["archer_id", "division_code", "prev_n", "esperada_ronda", "esperada_2_rondas",
                "rango_bajo", "rango_alto"]]


def run_experiment(conn, out_path, discipline="outdoor"):
    """Ejecuta el experimento completo y guarda las tablas en un Excel."""
    features = build_features(load_history(conn, discipline))
    usable = features[features["prev_n"] >= 1]
    logger.info(f"{len(features)} resultados de {discipline}; {len(usable)} con historial previo "
          f"({usable['archer_id'].nunique()} arqueros)")
    predictions = walk_forward(features)
    metrics = evaluate(predictions)
    logger.info("\n%s", metrics[metrics["prueba"] == "todas"][["modelo", "filas", "MAE", "RMSE", "MAE_total",
                                                 "mejora_vs_mejor_baseline_%"]].to_string(index=False))
    overall = metrics[metrics["prueba"] == "todas"].set_index("modelo")["MAE"]
    best = overall.idxmin()
    logger.info(f"Mejor modelo en validación: {best} (MAE {overall[best]} por ronda)")
    by_rounds = evaluate_by_completeness(predictions, best)
    logger.info("Error según rondas disputadas:")
    logger.info("\n%s", by_rounds.to_string(index=False))

    errors = largest_errors(predictions, best)
    interval = float((predictions[TARGET] - predictions[best]).abs().quantile(0.8))
    next_scores = predict_next(features, best, interval)
    save_excel({"metricas": metrics, "error_por_rondas": by_rounds,
                "predicciones": predictions.round({"last_score": 0, "mean_prev": 0, TARGET: 1}),
                "mayores_errores": errors, "proxima_tirada": next_scores}, out_path)
    return metrics, predictions, errors, next_scores
