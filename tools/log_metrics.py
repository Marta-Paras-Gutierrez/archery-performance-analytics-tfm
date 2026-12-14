"""Métricas de uso del modelo a partir de logs/predictions.jsonl:  python tools/log_metrics.py"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.mlops.log_metrics import prediction_metrics  # noqa: E402

if __name__ == "__main__":
    metrics = prediction_metrics()
    print(json.dumps(metrics, indent=2, ensure_ascii=False) if metrics else "Todavía no hay predicciones registradas.")
