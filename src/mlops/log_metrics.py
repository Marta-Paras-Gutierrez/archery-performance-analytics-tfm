"""Métricas de uso del modelo calculadas a partir de logs/predictions.jsonl (volumen, fiabilidad y latencia)."""

import json
from pathlib import Path

import numpy as np

from src.ml.serving import PREDICTIONS_LOG


def prediction_metrics(log_file=PREDICTIONS_LOG):
    """Resumen de las predicciones registradas; None si todavía no hay ninguna."""
    path = Path(log_file)
    if not path.exists():
        return None
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    records = [r for r in records if r.get("event") == "prediction"]
    if not records:
        return None
    latency = np.array([r["latency_ms"] for r in records], float)
    per_round = np.array([r["per_round"] for r in records], float)
    return {"predictions": len(records), "by_version": {v: sum(r["model_version"] == v for r in records) for v in {r["model_version"] for r in records}},
            "cold_start_pct": round(100 * np.mean([r["cold_start"] for r in records]), 1),
            "unreliable_pct": round(100 * np.mean([not r["reliable"] for r in records]), 1),
            "per_round_mean": round(float(per_round.mean()), 1), "latency_ms_p50": round(float(np.percentile(latency, 50)), 2),
            "latency_ms_p95": round(float(np.percentile(latency, 95)), 2)}
