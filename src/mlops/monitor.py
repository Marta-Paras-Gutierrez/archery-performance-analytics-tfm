"""Vigilancia del modelo en producción: deriva frente al baseline y cobertura del rango.

Se ejecuta tras cada competición nueva (python tools/monitor_model.py). Si hay alertas, el resultado es
reentrenar (ver docs/modelo_y_reentrenamiento.md). Cada ejecución queda en logs/monitor.jsonl.
"""

import json
import logging
from datetime import datetime
from pathlib import Path

from src.config import PROJECT_ROOT
from src.ml.range_check import forward_coverage, load_predictions
from src.ml.score_forecast import TARGET
from src.mlops import drift
from src.mlops.registry import resolve

logger = logging.getLogger(__name__)
MONITOR_LOG = PROJECT_ROOT / "logs" / "monitor.jsonl"


def run_monitor(models_dir, history, name="score_forecaster", log_file=MONITOR_LOG):
    """Compara la última competición con la distribución del entrenamiento y mira la cobertura reciente."""
    version = resolve(models_dir, name, "champion")
    snapshot = json.loads((Path(models_dir) / name / version / "data_snapshot.json").read_text(encoding="utf-8"))
    last_date = history["start_date"].max()
    recent = history.loc[history["start_date"] == last_date, TARGET].to_numpy()
    coverage = forward_coverage(load_predictions(None, history=history))
    coverage_pct = coverage.loc[coverage["tipo"] == "rondas completas", "dentro_%"].tolist()
    alerts = drift.check_alerts(snapshot["score_histogram"], recent, coverage_pct)
    record = {"at": datetime.now().replace(microsecond=0).isoformat(), "event": "monitor", "model_version": version,
              "last_competition": str(last_date.date()), "recent_results": int(len(recent)),
              "coverage_pct_by_competition": coverage_pct, "alerts": alerts}
    for alert in alerts:
        logger.warning("ALERTA %s: %s", alert["type"], alert)
    if not alerts:
        logger.info("Monitor: sin alertas (última competición %s, %d resultados)", record["last_competition"], len(recent))
    if log_file is not None:
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        with open(log_file, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record
