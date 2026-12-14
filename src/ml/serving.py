"""Predicción por lotes: carga el modelo champion del registro y calcula la puntuación esperada de un arquero.

Cada predicción queda registrada con formato estructurado (logs/predictions.jsonl) para poder medir
el volumen de uso y vigilar la deriva (src/mlops/drift.py).
"""

import json
import logging
import time
from datetime import datetime
from pathlib import Path

from src.config import PROJECT_ROOT
from src.mlops.registry import load_model
from src.services.archer_sheet import results_of

logger = logging.getLogger(__name__)
MODEL_NAME = "score_forecaster"
PREDICTIONS_LOG = PROJECT_ROOT / "logs" / "predictions.jsonl"


def history_for(conn, request):
    """Resultados anteriores del arquero en la división (aire libre, con fecha)."""
    results = results_of(conn, request.archer_id)
    mask = (results["discipline"] == "outdoor") & (results["division_code"] == request.division_code) & results["start_date"].notna()
    return results.loc[mask, ["score_round"]]


def predict(conn, request, models_dir, ref="champion", log_file=PREDICTIONS_LOG):
    """Puntuación esperada para una solicitud validada. Devuelve un ForecastResult."""
    request.validate()
    started = time.perf_counter()
    model, version = load_model(models_dir, MODEL_NAME, ref)
    result = model.predict(request, history_for(conn, request), model_version=version)
    record = {"at": datetime.now().replace(microsecond=0).isoformat(), "event": "prediction", "model_version": version,
              "latency_ms": round(1000 * (time.perf_counter() - started), 2), **result.to_dict()}
    logger.info("Predicción %s %s: %s por ronda (%s resultados previos)", request.archer_id, request.division_code,
                result.per_round, result.previous_results)
    if log_file is not None:
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        with open(log_file, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return result
