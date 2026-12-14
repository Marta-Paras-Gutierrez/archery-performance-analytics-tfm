# Autoevaluación con la rúbrica de madurez MLOps

Rúbrica del profesor (`rubrica-madurez.md`). Cada ítem aplicable vale 1 si hay evidencia en el repositorio. Aquí se anota el estado de cada uno, con su evidencia.

**Leyenda.** *Hecho*: existe y se ha ejecutado o comprobado. *Hecho, falta comprobar*: existe, pero necesita ejecutarse en GitHub o en otro equipo para darlo por bueno. *Pendiente*: no está. *No aplica*: la dimensión o el ítem no corresponde al proyecto (no puntúa en contra).

## Resumen

| Estado | Ítems |
|---|---|
| Hecho | 44 |
| Hecho, falta comprobar | 11 |
| Pendiente | 12 |
| No aplica | 8 |
| **Aplicables** | **67** |

Con lo hecho y comprobado, la puntuación sería 44 de 67; si se confirma todo lo que falta comprobar, 55 de 67.
Los pendientes son: Docker (5 ítems, se hace con la aplicación), PyPI y Docker Hub (decisión tuya), las ejecuciones en verde de CI (hay que subir el repositorio) y cuatro ítems de LLMOps del asistente.


## Estructura del proyecto

| Ítem | Estado | Evidencia |
|---|---|---|
| Estructura profesional (src layout o flat layout) | Hecho | `src/`, `tests/`, `tools/`, `docs/` |
| `pyproject.toml` | Hecho | `pyproject.toml` (el paquete se ha construido aquí como wheel, con sus comandos instalables) |
| Tests ejecutables | Hecho | `tests/` (114 pruebas): `python -m unittest discover -s tests -t .` o `pytest` |
| Carpeta para los datos | Hecho | `data_demo/` (ficticios, se sube) y `data/` (reales, no se sube) |
| Carpeta para los notebooks, fuera del paquete | Hecho | `notebooks/` |
| Carpeta para ejecuciones repetibles (scripts) | Hecho | `tools/` (entrenar, promover, predecir, vigilar, indexar libros) |

## Documentación

| Ítem | Estado | Evidencia |
|---|---|---|
| README funcional (problema y para quién) | Hecho | `README.md` y `docs/guia_de_uso.md` |
| README: cómo preparar el entorno y ejecutar | Hecho, falta comprobar | `README.md` y `docs/guia_de_uso.md` · se comprueba reconstruyendo el entorno desde cero en CI |
| README: cómo entrenar el modelo | Hecho | `README.md` y `docs/guia_de_uso.md` · `python tools/train_model.py` |
| README: cómo obtener una predicción | Hecho | `README.md` y `docs/guia_de_uso.md` · `python tools/predict.py` |
| README: pasos que se ejecutan en Docker | Pendiente | Sin `Dockerfile` todavía (se hará con la app, ver `docs/despliegue_y_costes.md`) |
| README: tipo de inferencia (batch u online) | Hecho | Por lotes: `README.md` y `docs/guia_de_uso.md`, `docs/arquitectura.md` |
| Si es online: endpoints documentados | No aplica | La inferencia es por lotes; su interfaz (línea de comandos) está en el README |
| Arquitectura desplegada (servicios y dónde corren) | Hecho | `docs/arquitectura.md`: solo local |
| Artefactos y metadatos que genera | Hecho | `README.md` y `docs/guia_de_uso.md` y `docs/modelo_y_reentrenamiento.md` |
| Model card | Hecho, falta comprobar | `models/score_forecaster/vNNN/model_card.md` y `.pdf`, generada al entrenar; hay que subir `models/` |
| `LICENSE` | Hecho, falta comprobar | `LICENSE` (MIT) · pendiente de que confirmes la licencia |
| CONTRIBUTING | Hecho | `CONTRIBUTING.md` |
| `.gitignore` completo | Hecho | `.gitignore` |

## Reproducibilidad

| Ítem | Estado | Evidencia |
|---|---|---|
| Dependencias con versiones fijadas | Hecho | `requirements.txt` (exactas), `.python-version`, `pyproject.toml` (rangos) |
| Datos versionados y recuperables (hash) | Hecho | `src/mlops/lineage.py`, `data_demo/catalog.json` |
| El entrenamiento referencia la versión de datos | Hecho | `models/.../data_snapshot.json` (firma y SHA-256) |
| Tests de datos (esquema, shape, rangos, integridad) | Hecho | `tests/test_data_contract.py` |
| El entorno se reconstruye desde cero con el README | Hecho, falta comprobar | Trabajo `modelo` de `.github/workflows/ci.yml` |

## Empaquetado con Docker

| Ítem | Estado | Evidencia |
|---|---|---|
| `Dockerfile` presente | Pendiente | Pendiente |
| La imagen construye | Pendiente | Pendiente |
| La imagen arranca y ejecuta el paso previsto | Pendiente | Pendiente |
| Health check del contenedor | Pendiente | Pendiente |
| `docker-compose.yml` si hay varios servicios | No aplica | Un solo servicio |

## Publicación y distribución

| Ítem | Estado | Evidencia |
|---|---|---|
| Repositorio de GitHub | Hecho | `https://github.com/Marta-Paras-Gutierrez/archery-performance-analytics-tfm` |
| Paquete en PyPI | Pendiente | El wheel se construye en CI (artefacto `paquete`); publicarlo en PyPI es público y es una decisión tuya |
| Imagen en Docker Hub | Pendiente | Depende del `Dockerfile`; es una decisión tuya (los repositorios privados de Docker Hub son limitados) |

## Experiment tracking

| Ítem | Estado | Evidencia |
|---|---|---|
| Seguimiento recuperable de experimentos | Hecho | `models/<modelo>/vNNN/run.json`, `registry.json`, `promotions.jsonl` |
| Parámetros registrados | Hecho | `run.json` (semilla, parámetros, versiones de Python y librerías, commit) |
| Métricas registradas y comparables | Hecho | `metrics.json` y `registry.json` |
| Modelo registrado con versión baseline | Hecho | `registry.json` → alias `baseline` (la primera versión); versionado documentado en `src/mlops/registry.py` |
| Firma del modelo (entrada y salida) | Hecho | `signature.json` |

## Gestión y promoción del modelo

| Ítem | Estado | Evidencia |
|---|---|---|
| Alias challenger | Hecho | `registry.json` |
| Alias champion | Hecho | `registry.json` |
| Mecanismo de promoción | Hecho | `tools/promote_model.py` |
| La promoción compara challenger y champion con métricas | Hecho | `src/mlops/registry.py::promote`, `promotions.jsonl` |
| Promoción documentada (manual o automática y criterio) | Hecho | `docs/modelo_y_reentrenamiento.md`: manual, con mejora mínima de 0,5 puntos por ronda |

## Inferencia consumible

| Ítem | Estado | Evidencia |
|---|---|---|
| Script batch ejecutable, probado con un ejemplo | Hecho | `tools/predict.py`; `tests/test_cli.py`, `tests/test_mlops.py` |
| Interfaz con entrada y salida tipadas | Hecho | `ForecastRequest` y `ForecastResult` en `src/ml/forecaster.py` |
| El modelo se carga desde su registro | Hecho | `src/ml/serving.py` (`champion` por defecto) |
| Test de la interfaz de inferencia | Hecho | `tests/test_mlops.py::ServingTest` |
| Test de contrato: rechaza entradas inválidas | Hecho | `tests/test_mlops.py::ContractTest` |
| Test de latencia acotada | Hecho | `tests/test_mlops.py::ContractTest::test_latency_is_bounded` |

## CI/CD con quality gates

| Ítem | Estado | Evidencia |
|---|---|---|
| Workflow de CI en `.github/workflows/` | Hecho | `.github/workflows/ci.yml` |
| El workflow ejecuta los tests | Hecho | trabajo `tests` |
| Ejecuciones reales en verde en el historial | Pendiente | Hay que subir el repositorio y ver el resultado en la pestaña Actions |
| Lint en el gate y en verde | Hecho, falta comprobar | trabajo `lint` (ruff, configurado en `pyproject.toml`) |
| Cobertura con umbral definido y cumplido | Hecho, falta comprobar | trabajo `tests`: mínimo 60 % (cobertura real medida en tu equipo: 64 %) |
| pip-audit en el gate | Hecho, falta comprobar | trabajo `seguridad` |
| detect-secrets en el gate | Hecho, falta comprobar | trabajo `seguridad`, con `tools/check_secrets.py` |
| El gate bloquea (calidad en rojo = run en rojo) | Hecho, falta comprobar | cada trabajo falla si su comprobación falla |
| Smoke test del entrenamiento en CI | Hecho, falta comprobar | trabajo `modelo`: `python tools/train_model.py --synthetic` (ejecutado aquí) |
| Flujo de trabajo de ramas documentado | Hecho | `CONTRIBUTING.md` |

## Observabilidad

| Ítem | Estado | Evidencia |
|---|---|---|
| Logging estructurado y parseable (JSON) | Hecho | `src/log.py` → `logs/tfm.jsonl`; `tests/test_logging.py` |
| La inferencia produce logs | Hecho | `logs/predictions.jsonl` |
| Métrica derivada de los logs | Hecho | `tools/log_metrics.py` (volumen, fiabilidad, latencia) |
| Alerta con test del umbral | Hecho | `src/mlops/drift.py`; `tests/test_mlops.py::DriftTest` |
| Drift medido contra un baseline | Hecho | `data_snapshot.json` guarda el baseline; `tools/monitor_model.py` |
| Estrategia de reentrenamiento definida | Hecho | `docs/modelo_y_reentrenamiento.md` |

## LLMOps (aplica: el proyecto incluye el asistente del reglamento)

| Ítem | Estado | Evidencia |
|---|---|---|
| Prompts versionados con historial recuperable | Hecho, falta comprobar | `src/assistant/chat_app.py` (`SYSTEM_PROMPT`); el historial existe desde la primera subida a Git |
| Trazas de las conversaciones o llamadas | Pendiente | Pendiente |
| Evaluación de respuestas con umbral numérico | Pendiente | Pendiente |
| Control del coste de inferencia | Pendiente | Pendiente |
| Versión del LLM y del entorno documentada | Pendiente | Pendiente |

## Operación (condicional)

| Ítem | Estado | Evidencia |
|---|---|---|
| Despliegue documentado | No aplica | No se despliega: uso local |
| Manifiestos de despliegue | No aplica | No se despliega |
| Servicio expuesto | No aplica | No se despliega |
| Health check del despliegue | No aplica | No se despliega |
| Tarea programada | No aplica | No se despliega |
| Operación verificada | No aplica | No se despliega |

