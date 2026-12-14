"""Comandos del ciclo del modelo: entrenar, promover, predecir y vigilar.

    python tools/train_model.py [--demo | --synthetic]     entrena y registra versiones
    python tools/promote_model.py                          compara challenger y champion y promueve si mejora
    python tools/predict.py --archer-id X --division R     puntuación esperada de un arquero
    python tools/monitor_model.py                          deriva y cobertura del rango tras una competición nueva
Los datos reales usan data/archery.db y models/; la demo, data_demo/archery.db y models_demo/.
"""

import argparse
import json
import logging
import sqlite3
from contextlib import closing
import sys
import tempfile
from pathlib import Path

from src.config import PROJECT_ROOT
from src.log import setup_logging
from src.ml.forecaster import ForecastInputError, ForecastRequest
from src.ml.score_forecast import load_history
from src.mlops import registry
from src.mlops.monitor import run_monitor
from src.mlops.train import MODEL_NAME, synthetic_history, train_and_register

ROOT = PROJECT_ROOT
logger = logging.getLogger(__name__)


def _paths(demo):
    base = "data_demo" if demo else "data"
    return ROOT / base / "archery.db", ROOT / ("models_demo" if demo else "models")


def _parser(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--demo", action="store_true", help="usar los datos ficticios de data_demo/")
    parser.add_argument("--verbose", action="store_true")
    return parser


def _history(db_path):
    if not db_path.exists():
        raise SystemExit(f"No existe {db_path}. Ejecuta antes: python main.py")
    with closing(sqlite3.connect(db_path)) as conn:
        return load_history(conn, "outdoor")


def train_main(argv=None):
    parser = _parser("Entrena el modelo de puntuación esperada y lo registra en models/")
    parser.add_argument("--synthetic", action="store_true", help="datos inventados en una carpeta temporal (prueba de humo)")
    args = parser.parse_args(argv)
    setup_logging(args.verbose)
    if args.synthetic:
        models_dir = Path(tempfile.mkdtemp(prefix="models_synthetic_"))
        summary = train_and_register(synthetic_history(), models_dir)
        logger.info("Prueba de humo correcta; versiones en %s", models_dir)
    else:
        db_path, models_dir = _paths(args.demo)
        summary = train_and_register(_history(db_path), models_dir)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


def promote_main(argv=None):
    parser = _parser("Compara el challenger con el champion y promueve si lo mejora")
    parser.add_argument("--min-improvement", type=float, default=0.5, help="mejora mínima del error (puntos por ronda)")
    parser.add_argument("--set-champion", metavar="VERSION", help="reversión manual: poner esta versión (por ejemplo v001) como champion")
    args = parser.parse_args(argv)
    setup_logging(args.verbose)
    try:
        if args.set_champion:
            decision = registry.set_champion_manually(_paths(args.demo)[1], MODEL_NAME, args.set_champion)
        else:
            decision = registry.promote(_paths(args.demo)[1], MODEL_NAME, min_improvement=args.min_improvement)
    except registry.RegistryError as error:
        logger.error("%s", error)
        return 2
    print(json.dumps(decision, indent=2, ensure_ascii=False))
    return 0


def predict_main(argv=None):
    parser = _parser("Puntuación esperada de un arquero en su próxima tirada de aire libre")
    parser.add_argument("--archer-id", required=True)
    parser.add_argument("--division", required=True, help="R, C, B, L, T o AS")
    parser.add_argument("--rounds", type=int, default=2, help="rondas previstas (1 o 2)")
    parser.add_argument("--model", default="champion", help="alias (champion, challenger, baseline) o versión (v001)")
    args = parser.parse_args(argv)
    setup_logging(args.verbose)
    from src.ml.serving import predict       # import tardío: solo hace falta para predecir
    db_path, models_dir = _paths(args.demo)
    if not db_path.exists():
        logger.error("No existe %s. Ejecuta antes: python main.py (con los PDF en data/raw/) o usa --demo", db_path)
        return 2
    try:
        request = ForecastRequest(args.archer_id, args.division, args.rounds).validate()
        with closing(sqlite3.connect(db_path)) as conn:
            result = predict(conn, request, models_dir, ref=args.model)
    except (ForecastInputError, registry.RegistryError) as error:
        logger.error("Entrada o modelo no válido: %s", error)
        return 2
    print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    return 0


def monitor_main(argv=None):
    parser = _parser("Vigila la deriva y la cobertura del rango del modelo en uso")
    args = parser.parse_args(argv)
    setup_logging(args.verbose)
    db_path, models_dir = _paths(args.demo)
    try:
        record = run_monitor(models_dir, _history(db_path))
    except registry.RegistryError as error:
        logger.error("%s", error)
        return 2
    print(json.dumps(record, indent=2, ensure_ascii=False))
    return 1 if record["alerts"] else 0       # código 1 = hay alertas (útil para tareas programadas)


if __name__ == "__main__":
    sys.exit(train_main())
