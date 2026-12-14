"""Entrenamiento y registro del modelo de puntuación esperada.

Un entrenamiento hace, siempre en este orden y con semilla fija:
1. firma y hash de los datos de entrenamiento (si no han cambiado desde la última versión, no registra nada);
2. validación hacia delante de los candidatos (la media del arquero, Ridge y Gradient Boosting) sobre rondas completas;
3. registro de la media (modelo en producción) y del mejor candidato de ML, cada uno con su carpeta de artefactos;
4. alias: champion (el que se usa), challenger (la mejor candidata de esta ejecución) y baseline (la primera versión).
"""

import io
import json
import logging
import platform
import subprocess
import sys
from datetime import datetime
from importlib import metadata

import numpy as np
import pandas as pd

from src.ml.forecaster import SIGNATURE, MeanScoreForecaster
from src.ml.range_check import MODEL, add_planned_rounds, forward_coverage, interval_per_round, load_predictions
from src.ml.score_forecast import FEATURES, RANDOM_STATE, TARGET, build_features, make_models
from src.mlops import drift
from src.mlops.lineage import snapshot
from src.mlops.registry import load_registry, next_version, register, set_alias

logger = logging.getLogger(__name__)

MODEL_NAME = "score_forecaster"
CANDIDATES = ["baseline_media", "baseline_ultima", "ridge", "gradient_boosting"]
ML_MODELS = ["ridge", "gradient_boosting"]


def synthetic_history(seed=RANDOM_STATE, archers=30, competitions=5):
    """Historial inventado y reproducible; sirve para probar el entrenamiento sin datos reales (pruebas y CI)."""
    rng = np.random.default_rng(seed)
    skill = rng.normal(235, 25, archers)
    rows = []
    for c in range(competitions):
        for a in range(archers):
            rounds = 2 if rng.random() > 0.05 else 1
            per_round = float(np.clip(skill[a] + rng.normal(0, 18), 60, 350))
            rows.append({"archer_id": f"SYN-{a:04d}", "division_code": ["R", "C", "T"][a % 3], "age_class": "Senior",
                         "competition_id": c + 1, "start_date": pd.Timestamp("2026-01-01") + pd.Timedelta(days=28 * c),
                         "total_score": round(per_round * rounds), "rounds_shot": rounds,
                         TARGET: round(per_round * rounds) / rounds})
    return pd.DataFrame(rows)


def environment():
    """Versiones con las que se entrenó (Python y librerías) y commit de Git si lo hay."""
    libs = {}
    for lib in ("pandas", "numpy", "scikit-learn", "scipy", "joblib"):
        try:
            libs[lib] = metadata.version(lib)
        except metadata.PackageNotFoundError:
            libs[lib] = "no instalada"
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        commit = ""
    return {"python": platform.python_version(), "platform": sys.platform, "libraries": libs, "git_commit": commit or None}


def model_metrics(predictions, model):
    """Métricas por ronda sobre rondas completas: comparables entre versiones."""
    complete = predictions[predictions["is_complete"]]
    errors = complete[TARGET] - complete[model]
    return {"mae": round(float(errors.abs().mean()), 2), "rmse": round(float(np.sqrt((errors ** 2).mean())), 2),
            "n_test": int(len(complete)), "test_competitions": int(complete["start_date"].nunique()),
            "metric_scope": "puntuación por ronda, rondas completas, validación hacia delante"}


def _plots(predictions, metrics_by_model, coverage):
    """Gráficas del experimento como PNG (se omiten con aviso si no está matplotlib)."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        logger.warning("matplotlib no está instalado: se omiten las gráficas del modelo")
        return {}
    files = {}
    fig, ax = plt.subplots(figsize=(6, 3.4))
    names = list(metrics_by_model)
    ax.bar(names, [metrics_by_model[n]["mae"] for n in names], color=["#1f5f4a" if n == MODEL else "#9aa6b2" for n in names])
    ax.set_ylabel("Error absoluto medio por ronda")
    ax.set_title("Error de cada candidato (menos es mejor)")
    plt.setp(ax.get_xticklabels(), rotation=15)
    fig.tight_layout()
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=130)
    plt.close(fig)
    files["mae_por_modelo.png"] = buffer.getvalue()
    if not coverage.empty:
        full = coverage[coverage["tipo"] == "rondas completas"]
        fig, ax = plt.subplots(figsize=(6, 3.4))
        ax.bar(full["competición"].astype(str), full["dentro_%"], color="#1f5f4a")
        ax.axhline(100 * drift.COVERAGE_THRESHOLD / 100, color="#b4442c", ls="--", label=f"umbral de alerta {drift.COVERAGE_THRESHOLD:.0f} %")
        ax.axhline(80, color="#5d6b7c", ls=":", label="objetivo 80 %")
        ax.set_ylim(0, 100)
        ax.set_ylabel("% dentro del rango")
        ax.set_title("Cobertura del rango por competición")
        ax.legend(fontsize=8)
        fig.tight_layout()
        buffer = io.BytesIO()
        fig.savefig(buffer, format="png", dpi=130)
        plt.close(fig)
        files["cobertura_por_competicion.png"] = buffer.getvalue()
    return files


def model_card(kind, version, metrics, snap, env, interval, extra):
    """Ficha del modelo en Markdown: uso, datos, métricas, rangos de funcionamiento y limitaciones."""
    rows = "\n".join(f"| {k} | {v} |" for k, v in metrics.items() if not isinstance(v, (dict, list)))
    return f"""# Ficha del modelo `{MODEL_NAME}` {version} ({kind})

## Uso previsto
Estimar la puntuación por ronda que cabe esperar de un arquero en su próxima tirada de aire libre, con un
rango, para que pueda fijarse un objetivo realista. Es una referencia, no una garantía. Inferencia por lotes
(una consulta por arquero y división).

## Datos de entrenamiento
- Conjunto: `{snap['name']}` · {snap['rows']} resultados · SHA-256 `{snap['sha256'][:16]}…`
- Campos: {', '.join(f'{k}: {v}' for k, v in snap['signature'].items())}
- Los datos reales no se publican: el modelo solo contiene parámetros (medias por división y el rango), no datos de personas.

## Métricas (validación hacia delante, rondas completas)
| Métrica | Valor |
|---|---|
{rows}

Rango por ronda: ± {interval:.1f} puntos (percentil 80 del error en rondas completas).
{extra}

## Rangos de funcionamiento
- División: R, C, B, L, T o AS. Rondas previstas: 1 o 2.
- Puntuación por ronda del historial: de 0 a 360 (aire libre). Fuera de ese rango se rechaza la entrada.
- Sin resultados previos del arquero se devuelve la media de su división, marcada como poco fiable.
- Con 1 o 2 resultados previos el rango se marca como poco fiable.
- No es válido para sala, campo ni 3D.

## Limitaciones
- Pocos datos: 6 competiciones de aire libre y como máximo 5 resultados previos por arquero.
- Una ronda a medias (retirada) no se distingue de un resultado bajo: se muestra aparte y no entra en el rango.
- Un cambio de material o de categoría del arquero no se refleja hasta que hay resultados nuevos.

## Cuándo reentrenar
Tras cada competición nueva se ejecuta `python tools/monitor_model.py`; se reentrena si hay deriva
(PSI > {drift.PSI_THRESHOLD}) o si la cobertura baja de {drift.COVERAGE_THRESHOLD:.0f} % en {drift.COVERAGE_COMPETITIONS} competiciones
seguidas, y en todo caso al empezar cada temporada. Detalle en `docs/modelo_y_reentrenamiento.md`.

## Entorno
Python {env['python']} · {', '.join(f'{k} {v}' for k, v in env['libraries'].items())} · commit {env['git_commit'] or 'sin Git'}
"""


def _card_pdf(markdown):
    """PDF sencillo de la ficha (si reportlab está instalado)."""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    except ImportError:
        return None
    styles = getSampleStyleSheet()
    out = io.BytesIO()
    story = []
    for line in markdown.splitlines():
        text = line.replace("`", "").replace("|", " · ").replace("&", "&amp;").replace("<", "&lt;")
        if line.startswith("# "):
            story.append(Paragraph(text[2:], styles["Title"]))
        elif line.startswith("## "):
            story.append(Paragraph(text[3:], styles["Heading2"]))
        elif text.strip() and not set(text.strip()) <= set("-· "):
            story.append(Paragraph(text, styles["BodyText"]))
        else:
            story.append(Spacer(1, 4))
    SimpleDocTemplate(out, pagesize=A4).build(story)
    return out.getvalue()


def train_and_register(history, models_dir, name=MODEL_NAME, dataset_name="outdoor_history"):
    """Entrena, valida y registra. Devuelve un resumen; no registra nada si los datos no han cambiado."""
    columns = ["archer_id", "division_code", "age_class", "competition_id", "start_date", "total_score", "rounds_shot", TARGET]
    snap = snapshot(history[columns], dataset_name)
    registry = load_registry(models_dir, name)
    if any(v["data_sha256"] == snap["sha256"] for v in registry["versions"].values()):
        logger.info("Los datos no han cambiado desde la última versión (SHA-256 %s…): no se registra nada", snap["sha256"][:12])
        return {"registered": [], "reason": "datos sin cambios", "aliases": registry["aliases"]}

    predictions = load_predictions(None, history=history)
    interval = interval_per_round(predictions)
    coverage = forward_coverage(predictions)
    metrics_by_model = {m: model_metrics(predictions, m) for m in CANDIDATES}
    complete = coverage[coverage["tipo"] == "rondas completas"]
    inside = float((complete["resultados"] * complete["dentro_%"] / 100).round().sum())
    coverage_pct = round(100 * inside / max(float(complete["resultados"].sum()), 1), 1) if len(complete) else None
    run = {"created_at": datetime.now().replace(microsecond=0).isoformat(), "seed": RANDOM_STATE, "environment": environment(),
           "parameters": {"discipline": "outdoor", "quantile": 0.8, "validation": "hacia delante (walk-forward)", "target": TARGET}}
    snap_file = {**snap, "score_histogram": drift.baseline_histogram(history[TARGET].to_numpy())}
    files = _plots(predictions, metrics_by_model, coverage)

    division_means = history.groupby("division_code")[TARGET].mean().to_dict()
    mean_model = MeanScoreForecaster(interval, division_means)
    mean_metrics = {**metrics_by_model[MODEL], "interval_per_round": round(interval, 1), "coverage_pct": coverage_pct}
    card = model_card(mean_model.kind, next_version(registry), mean_metrics, snap, run["environment"], interval,
                      f"Cobertura hacia delante del rango: {coverage_pct} % (objetivo 80 %).")
    files["model_card.md"] = card
    pdf = _card_pdf(card)
    if pdf:
        files["model_card.pdf"] = pdf
    v_mean = register(models_dir, name, mean_model, mean_metrics, SIGNATURE, snap_file, run, mean_model.kind, True, files)
    registered = [v_mean]

    best_ml = min(ML_MODELS, key=lambda m: metrics_by_model[m]["mae"])
    features = add_planned_rounds(build_features(history))
    train = features[features["prev_n"] >= 1].dropna(subset=FEATURES)
    ml_model = make_models()[best_ml]
    ml_model.fit(train[FEATURES], train[TARGET])
    ml_signature = {"input": {f: "float64" for f in FEATURES}, "output": {TARGET: "float64"}}
    ml_card = model_card(best_ml, next_version(load_registry(models_dir, name)), metrics_by_model[best_ml], snap, run["environment"], interval, "")
    v_ml = register(models_dir, name, ml_model, metrics_by_model[best_ml], ml_signature, snap_file, run, best_ml, False,
                    {"model_card.md": ml_card})
    registered.append(v_ml)

    aliases = load_registry(models_dir, name)["aliases"]
    if not aliases.get("champion"):
        set_alias(models_dir, name, "champion", v_mean)           # la media es el modelo en uso hasta que otro la supere
    champion = load_registry(models_dir, name)["aliases"]["champion"]
    rivals = [v for v in registered if v != champion] or [champion]      # el challenger es la mejor candidata distinta del champion
    best_rival = min(rivals, key=lambda v: load_registry(models_dir, name)["versions"][v]["metrics"]["mae"])
    set_alias(models_dir, name, "challenger", best_rival)
    summary = {"registered": registered, "aliases": load_registry(models_dir, name)["aliases"], "mae": {m: metrics_by_model[m]["mae"] for m in CANDIDATES}}
    logger.info("Entrenamiento terminado: %s", json.dumps(summary, ensure_ascii=False))
    return summary
