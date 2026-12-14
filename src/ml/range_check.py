"""Apartado 7 - Rango de la puntuación esperada y su comprobación (feedback de la entrega 3).

- Rondas completas y rondas que pudieron quedar a medias: en cada competición se toma como
  "rondas previstas" las que disputa la mayoría (la moda). Un resultado con menos rondas que las
  previstas puede ser una retirada, y no se mezcla con los completos al calcular el rango.
- Total esperado: puntuación esperada por ronda x rondas previstas antes de competir (dato que la
  persona conoce al elegir la competición), con el rango multiplicado igual.
- Comprobación: para cada competición se calcula el rango SOLO con los errores de las anteriores
  (rondas completas) y se cuenta qué parte de las puntuaciones reales cae dentro. Se repite al
  cargar tiradas nuevas: el objetivo del rango (percentil 80) es que caiga dentro cerca del 80 %.
"""

import logging
import numpy as np
import pandas as pd

from src.ml.score_forecast import TARGET, build_features, load_history, walk_forward
from src.utils import save_excel

logger = logging.getLogger(__name__)

MODEL = "baseline_media"      # el método elegido en la entrega 3: media de sus tiradas anteriores
QUANTILE = 0.8                # el rango contiene el 80 % de los errores típicos
MIN_PREVIOUS_ROWS = 30        # errores previos mínimos para fijar un rango


def add_planned_rounds(df):
    """Añade rounds_planned (la moda de rondas de la competición) e is_complete."""
    modes = df.groupby("competition_id")["rounds_shot"].agg(lambda s: int(s.mode().iloc[0]))
    out = df.copy()
    out["rounds_planned"] = out["competition_id"].map(modes)
    out["is_complete"] = out["rounds_shot"] >= out["rounds_planned"]
    return out


def interval_per_round(predictions, model=MODEL, quantile=QUANTILE):
    """Rango por ronda: error absoluto típico (percentil) de las rondas completas."""
    errors = (predictions[TARGET] - predictions[model]).abs()
    return float(errors[predictions["is_complete"]].quantile(quantile))


def expected_total(per_round, rounds_planned, interval_round):
    """Total esperado y rango para las rondas previstas: todo escala con el número de rondas."""
    low = np.clip(rounds_planned * (per_round - interval_round), 0, None)
    return {"esperada": round(rounds_planned * per_round), "rango_bajo": round(low),
            "rango_alto": round(rounds_planned * (per_round + interval_round))}


def forward_coverage(predictions, model=MODEL, quantile=QUANTILE):
    """Por competición: rango fijado con las anteriores y % de puntuaciones que caen dentro."""
    errors = (predictions[TARGET] - predictions[model]).abs()
    rows = []
    for date in sorted(predictions["start_date"].unique()):
        before = errors[(predictions["start_date"] < date) & predictions["is_complete"]]
        if len(before) < MIN_PREVIOUS_ROWS:
            continue
        interval = before.quantile(quantile)
        now = predictions["start_date"] == date
        for label, mask in (("rondas completas", now & predictions["is_complete"]),
                            ("posible ronda a medias", now & ~predictions["is_complete"])):
            if mask.any():
                rows.append({"competición": pd.Timestamp(date).date(), "tipo": label,
                             "resultados": int(mask.sum()), "rango_por_ronda": round(interval, 1),
                             "dentro_%": round(100 * (errors[mask] <= interval).mean(), 1)})
    return pd.DataFrame(rows)


def load_predictions(conn, discipline="outdoor", history=None):
    """Predicciones hacia delante de todos los modelos, con las rondas previstas y si es ronda completa.

    history permite pasar un historial ya cargado (pruebas y entrenamiento de humo); si no, se lee de la base.
    """
    features = add_planned_rounds(build_features(load_history(conn, discipline) if history is None else history))
    predictions = walk_forward(features)
    return predictions.merge(features[["archer_id", "division_code", "competition_id",
                                       "rounds_planned", "is_complete"]],
                             on=["archer_id", "division_code", "competition_id"])


def run_range_check(conn, out_path, discipline="outdoor"):
    """Calcula el rango con rondas completas y comprueba su cobertura; guarda un Excel."""
    predictions = load_predictions(conn, discipline)
    interval_all = float((predictions[TARGET] - predictions[MODEL]).abs().quantile(QUANTILE))
    interval = interval_per_round(predictions)
    coverage = forward_coverage(predictions)
    complete = coverage[coverage["tipo"] == "rondas completas"]
    inside = int((complete["resultados"] * complete["dentro_%"] / 100).round().sum())
    total = int(complete["resultados"].sum())
    partial = int((~predictions["is_complete"]).sum())

    logger.info(f"Rondas completas: {int(predictions['is_complete'].sum())}; posibles rondas a medias: {partial}")
    logger.info(f"Rango por ronda: ±{interval:.1f} con rondas completas (±{interval_all:.1f} mezclándolas todas)")
    logger.info(f"Cobertura hacia delante (rango de las competiciones anteriores): {inside} de {total} "
          f"rondas completas dentro del rango ({100 * inside / max(total, 1):.1f} %; objetivo {100 * QUANTILE:.0f} %)")
    logger.info("\n%s", coverage.to_string(index=False))
    summary = pd.DataFrame([{"rango_por_ronda_completas": round(interval, 1),
                             "rango_por_ronda_todas": round(interval_all, 1),
                             "resultados_completos_comprobados": total, "dentro": inside,
                             "cobertura_%": round(100 * inside / max(total, 1), 1)}])
    save_excel({"resumen": summary, "cobertura_por_competicion": coverage}, out_path)
    return coverage
