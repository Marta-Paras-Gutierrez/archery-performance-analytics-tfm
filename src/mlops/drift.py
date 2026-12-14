"""Deriva y alertas: compara los datos recientes con los del entrenamiento (baseline).

- PSI (índice de estabilidad de población) de la puntuación por ronda, con tramos por deciles del baseline:
  por encima de 0,2 hay deriva. Con pocos resultados recientes no se evalúa (sería ruido).
- Cobertura del rango: si cae por debajo del umbral en las últimas competiciones, el rango ya no es fiable.
Cualquiera de las dos alertas es motivo para reentrenar (ver docs/modelo_y_reentrenamiento.md).
"""

import numpy as np

PSI_THRESHOLD = 0.2
COVERAGE_THRESHOLD = 70.0      # % mínimo de puntuaciones dentro del rango (el objetivo es el 80 %)
COVERAGE_COMPETITIONS = 2      # competiciones seguidas por debajo del umbral para alertar
BINS = 10
MIN_RECENT = 30                # con menos resultados recientes el PSI es demasiado ruidoso para alertar


def baseline_histogram(values, bins=BINS):
    """Baseline que se guarda con el modelo: bordes por deciles y proporción de cada tramo."""
    values = np.asarray(values, float)
    edges = np.unique(np.quantile(values, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    counts, _ = np.histogram(values, bins=edges)
    return {"edges": [None if np.isinf(e) else float(e) for e in edges], "proportions": (counts / counts.sum()).tolist()}


def _edges(baseline):
    return np.array([-np.inf if i == 0 else np.inf if e is None else e for i, e in enumerate(baseline["edges"])], float)


def recent_proportions(values, baseline):
    counts, _ = np.histogram(np.asarray(values, float), bins=_edges(baseline))
    return counts / max(counts.sum(), 1)


def psi(baseline_proportions, recent_proportions_, epsilon=1e-4):
    """Índice de estabilidad de población entre dos distribuciones por tramos."""
    base = np.clip(np.asarray(baseline_proportions, float), epsilon, None)
    rec = np.clip(np.asarray(recent_proportions_, float), epsilon, None)
    return float(np.sum((rec - base) * np.log(rec / base)))


def check_alerts(baseline, recent_values, coverage_percent=()):
    """Lista de alertas: deriva de la distribución y cobertura baja en competiciones seguidas."""
    alerts = []
    if len(recent_values) >= MIN_RECENT:
        value = psi(baseline["proportions"], recent_proportions(recent_values, baseline))
        if value > PSI_THRESHOLD:
            alerts.append({"type": "drift", "psi": round(value, 3), "threshold": PSI_THRESHOLD})
    last = list(coverage_percent)[-COVERAGE_COMPETITIONS:]
    if len(last) == COVERAGE_COMPETITIONS and all(c < COVERAGE_THRESHOLD for c in last):
        alerts.append({"type": "coverage", "last": last, "threshold": COVERAGE_THRESHOLD})
    return alerts
