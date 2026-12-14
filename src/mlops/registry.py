"""Registro de modelos en carpetas versionadas.

models/<nombre>/
    registry.json            versiones, alias (baseline, champion, challenger) y su historial
    v001/                    una carpeta por versión, con todo lo que la describe:
        model.pkl            el modelo (joblib)
        metrics.json         métricas comparables entre versiones
        signature.json       esquema de entrada y de salida
        data_snapshot.json   firma, filas y hash de los datos de entrenamiento
        run.json             parámetros, semilla, versiones de Python y librerías, fecha
        model_card.md        ficha del modelo (y .pdf si se genera)
        *.png                gráficas
Versionado: v001, v002... en orden de registro; las versiones no se modifican, solo se añaden.
Alias: baseline = la primera versión; champion = la que está en uso; challenger = la mejor candidata.
La promoción (promote) compara challenger y champion por una métrica y deja constancia en promotions.jsonl.
"""

import json
import logging
from datetime import datetime
from pathlib import Path

import joblib

logger = logging.getLogger(__name__)

ALIASES = ("baseline", "champion", "challenger")


class RegistryError(ValueError):
    """Error controlado del registro (versión o alias inexistente, modelo sin servir...)."""


def _registry_path(models_dir, name):
    return Path(models_dir) / name / "registry.json"


def load_registry(models_dir, name):
    path = _registry_path(models_dir, name)
    if not path.exists():
        return {"name": name, "versions": {}, "aliases": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def _save(models_dir, name, registry):
    path = _registry_path(models_dir, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(registry, indent=2, ensure_ascii=False), encoding="utf-8")


def next_version(registry):
    return f"v{len(registry['versions']) + 1:03d}"


def register(models_dir, name, model, metrics, signature, snapshot, run, kind, servable, files=None):
    """Crea la carpeta de una versión nueva y la anota en el registro. Devuelve el número de versión."""
    registry = load_registry(models_dir, name)
    version = next_version(registry)
    folder = Path(models_dir) / name / version
    folder.mkdir(parents=True)
    joblib.dump(model, folder / "model.pkl")
    for filename, content in {"metrics.json": metrics, "signature.json": signature,
                              "data_snapshot.json": snapshot, "run.json": run}.items():
        (folder / filename).write_text(json.dumps(content, indent=2, ensure_ascii=False), encoding="utf-8")
    for filename, content in (files or {}).items():
        (folder / filename).write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
    registry["versions"][version] = {"kind": kind, "servable": servable, "created_at": run["created_at"],
                                     "data_sha256": snapshot["sha256"], "metrics": metrics}
    if not registry["aliases"].get("baseline"):
        registry["aliases"]["baseline"] = version          # la primera versión es el punto de partida
    _save(models_dir, name, registry)
    logger.info("Modelo %s registrado como %s (%s)", name, version, kind)
    return version


def set_alias(models_dir, name, alias, version):
    registry = load_registry(models_dir, name)
    if version not in registry["versions"]:
        raise RegistryError(f"La versión {version} no existe en {name}")
    if alias not in ALIASES:
        raise RegistryError(f"Alias no válido: {alias}. Usar uno de {ALIASES}")
    registry["aliases"][alias] = version
    _save(models_dir, name, registry)


def resolve(models_dir, name, ref="champion"):
    """Versión a la que apunta un alias (o la propia versión si se da vNNN)."""
    registry = load_registry(models_dir, name)
    version = registry["aliases"].get(ref, ref)
    if version not in registry["versions"]:
        raise RegistryError(f"No hay modelo «{ref}» en {name}. Entrénalo con: python tools/train_model.py")
    return version


def load_model(models_dir, name, ref="champion"):
    version = resolve(models_dir, name, ref)
    registry = load_registry(models_dir, name)
    if not registry["versions"][version]["servable"]:
        raise RegistryError(f"La versión {version} no se puede usar para predecir todavía")
    return joblib.load(Path(models_dir) / name / version / "model.pkl"), version


def promote(models_dir, name, metric="mae", min_improvement=0.5, actor="script"):
    """Compara challenger y champion por la métrica (menor es mejor) y promueve si mejora lo suficiente.

    Criterio: el challenger se promueve solo si se puede servir y reduce la métrica al menos
    min_improvement. Devuelve la decisión, que también se anota en promotions.jsonl.
    """
    registry = load_registry(models_dir, name)
    champion, challenger = registry["aliases"].get("champion"), registry["aliases"].get("challenger")
    if not champion or not challenger:
        raise RegistryError("Hacen falta un champion y un challenger para comparar")
    def value(version):
        return registry["versions"][version]["metrics"][metric]

    decision = {"at": datetime.now().replace(microsecond=0).isoformat(), "actor": actor, "metric": metric,
                "champion": champion, "champion_value": value(champion), "challenger": challenger,
                "challenger_value": value(challenger), "min_improvement": min_improvement}
    improvement = decision["champion_value"] - decision["challenger_value"]
    if challenger == champion:
        decision.update(promoted=False, reason="el challenger ya es el champion")
    elif improvement < min_improvement:
        decision.update(promoted=False, reason=f"mejora de {improvement:.2f} < {min_improvement} exigido")
    elif not registry["versions"][challenger]["servable"]:
        decision.update(promoted=False, reason="mejora suficiente, pero el challenger no se puede usar para predecir todavía")
    else:
        registry["aliases"]["champion"] = challenger
        _save(models_dir, name, registry)
        decision.update(promoted=True, reason=f"mejora de {improvement:.2f} >= {min_improvement} exigido")
    with open(Path(models_dir) / name / "promotions.jsonl", "a", encoding="utf-8") as handle:
        handle.write(json.dumps(decision, ensure_ascii=False) + "\n")
    logger.info("Promoción de %s: %s (%s)", name, "SÍ" if decision["promoted"] else "no", decision["reason"])
    return decision


def set_champion_manually(models_dir, name, version, actor="manual"):
    """Reversión o cambio manual del champion (por ejemplo, volver a una versión anterior). Queda anotado."""
    registry = load_registry(models_dir, name)
    if version not in registry["versions"]:
        raise RegistryError(f"La versión {version} no existe en {name}")
    if not registry["versions"][version]["servable"]:
        raise RegistryError(f"La versión {version} no se puede usar para predecir todavía")
    previous = registry["aliases"].get("champion")
    registry["aliases"]["champion"] = version
    _save(models_dir, name, registry)
    decision = {"at": datetime.now().replace(microsecond=0).isoformat(), "actor": actor, "promoted": True,
                "champion": version, "previous_champion": previous, "reason": "cambio manual del champion"}
    with open(Path(models_dir) / name / "promotions.jsonl", "a", encoding="utf-8") as handle:
        handle.write(json.dumps(decision, ensure_ascii=False) + "\n")
    logger.info("Champion de %s: %s -> %s (manual)", name, previous, version)
    return decision
