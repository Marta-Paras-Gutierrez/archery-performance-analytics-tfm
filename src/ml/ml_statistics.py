"""Apartado 7b - Validación estadística del experimento de Machine Learning.

Responde con números a tres preguntas del experimento (solo rondas completas):
1. ¿Cada modelo se equivoca menos o más que la media del arquero? Diferencia de error medio
   con intervalo de confianza (bootstrap por arquero, porque las tiradas de un mismo arquero no
   son independientes) y contraste de Wilcoxon para datos emparejados.
2. ¿El rango mostrado cumple su objetivo? Contraste binomial de la cobertura frente al 80 % e
   intervalo de Wilson.
3. ¿Más historial reduce el error? Correlación de Spearman entre resultados previos y error.
La semilla es fija: el mismo dato da siempre los mismos intervalos.
"""

import logging

import numpy as np
import pandas as pd
from scipy import stats

from src.ml.range_check import MODEL, QUANTILE, forward_coverage, load_predictions
from src.ml.score_forecast import TARGET
from src.utils import save_excel

logger = logging.getLogger(__name__)

SEED = 42
BOOTSTRAPS = 2000
MODELS = ["baseline_ultima", "ridge", "gradient_boosting"]


def descriptive(errors_by_model):
    """Error absoluto por ronda: n, media, desviación, mediana y rango intercuartílico."""
    rows = []
    for model, errors in errors_by_model.items():
        q1, med, q3 = errors.quantile([0.25, 0.5, 0.75])
        rows.append({"modelo": model, "n": len(errors), "media": round(errors.mean(), 2),
                     "desviacion": round(errors.std(), 2), "mediana": round(med, 2), "q1": round(q1, 2),
                     "q3": round(q3, 2)})
    return pd.DataFrame(rows)


def cluster_bootstrap_ci(difference, groups, n_boot=BOOTSTRAPS, seed=SEED):
    """IC 95 % de la media de una diferencia, remuestreando arqueros completos (con reposición)."""
    rng = np.random.default_rng(seed)
    by_archer = difference.groupby(groups).agg(["sum", "count"])
    sums, counts = by_archer["sum"].to_numpy(), by_archer["count"].to_numpy()
    n = len(sums)
    means = np.empty(n_boot)
    for i in range(n_boot):
        pick = rng.integers(0, n, n)
        means[i] = sums[pick].sum() / counts[pick].sum()
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def compare_with_baseline(predictions, baseline=MODEL, models=MODELS):
    """Por modelo: diferencia de error absoluto frente a la media (positiva = peor que la media)."""
    rows = []
    for model in models:
        diff = (predictions[TARGET] - predictions[model]).abs() - (predictions[TARGET] - predictions[baseline]).abs()
        low, high = cluster_bootstrap_ci(diff, predictions["archer_id"])
        p_value = 1.0 if (diff == 0).all() else stats.wilcoxon(diff).pvalue    # sin diferencias: no hay contraste
        rows.append({"modelo": model, "diferencia_media": round(diff.mean(), 2),
                     "ic95_bajo": round(low, 2), "ic95_alto": round(high, 2), "wilcoxon_p": round(float(p_value), 4),
                     "peor_que_la_media": bool(low > 0)})
    return pd.DataFrame(rows)


def coverage_test(coverage, target=QUANTILE):
    """Cobertura de las rondas completas frente al objetivo: contraste binomial e IC de Wilson."""
    complete = coverage[coverage["tipo"] == "rondas completas"]
    total = int(complete["resultados"].sum())
    inside = int((complete["resultados"] * complete["dentro_%"] / 100).round().sum())
    result = stats.binomtest(inside, total, target)
    low, high = result.proportion_ci(confidence_level=0.95, method="wilson")
    return pd.DataFrame([{"dentro": inside, "total": total, "cobertura_%": round(100 * inside / total, 1),
                          "objetivo_%": round(100 * target), "ic95_bajo_%": round(100 * low, 1),
                          "ic95_alto_%": round(100 * high, 1), "binomial_p": round(float(result.pvalue), 4)}])


def history_vs_error(predictions, model=MODEL):
    """Correlación de Spearman entre nº de resultados previos y error absoluto."""
    errors = (predictions[TARGET] - predictions[model]).abs()
    rho, p_value = stats.spearmanr(predictions["prev_n"], errors)
    return pd.DataFrame([{"rho": round(float(rho), 3), "p": round(float(p_value), 4), "n": len(errors)}])


def run_statistics(conn, out_path, discipline="outdoor"):
    """Ejecuta los contrastes sobre las predicciones hacia delante y guarda un Excel."""
    predictions = load_predictions(conn, discipline)
    complete = predictions[predictions["is_complete"]].reset_index(drop=True)
    errors = {m: (complete[TARGET] - complete[m]).abs() for m in [MODEL] + MODELS}
    tables = {"descriptivos": descriptive(errors), "comparacion_con_la_media": compare_with_baseline(complete),
              "cobertura_del_rango": coverage_test(forward_coverage(predictions)),
              "historial_y_error": history_vs_error(complete)}
    for name, table in tables.items():
        logger.info("Estadística · %s\n%s", name.replace("_", " "), table.to_string(index=False))
    save_excel(tables, out_path)
    return tables
