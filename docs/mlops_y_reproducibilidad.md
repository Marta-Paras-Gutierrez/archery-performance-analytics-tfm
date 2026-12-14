# MLOps y reproducibilidad

Qué prácticas de MLOps tiene el proyecto, dónde están y qué falta. Solo se recoge lo que existe y se ha ejecutado.

## Qué hay

| Práctica | Cómo se cubre | Dónde |
|---|---|---|
| Código versionado | Git y GitHub (repositorio privado) | repositorio |
| Entorno reproducible | Versiones mínimas, comprobación de librerías al arrancar y un único punto de entrada | `requirements.txt`, `main.py` |
| Demostración reproducible | Proceso completo con 4 PDF ficticios, sin datos personales | `python main.py --demo`, `data_demo/raw/` |
| Pipeline por capas | Raw → Silver → Gold en SQLite con claves primarias y foráneas | `src/data`, `src/processing`, `src/analysis` |
| Calidad de datos | Sumas, puestos, desempates, puntuación máxima y duplicados; las filas omitidas se listan con su motivo | `src/processing/quality_checks.py`, `data/private/rows_not_loaded.xlsx` |
| Trazabilidad de fuentes | Fuente, URL y condiciones de uso de cada origen | `sources.xlsx` |
| Experimento sin fuga de información | Validación hacia delante en el tiempo, con semilla fija | `src/ml/score_forecast.py` |
| Validación estadística | Intervalos por arquero (bootstrap), contraste de Wilcoxon, contraste binomial de la cobertura y correlación de Spearman | `src/ml/ml_statistics.py` |
| Monitorización del modelo | Cobertura del rango en cada tirada nueva (objetivo 80 %) | `src/ml/range_check.py` |
| Pruebas automáticas | 115 pruebas, incluido el proceso completo con la demo | `tests/`, `pytest` |
| Integración continua | Calidad del código, pruebas con cobertura, seguridad, entrenamiento de humo, paquete y documentación en cada subida | `.github/workflows/ci.yml` |
| Registro (logging) | Niveles INFO, WARNING y ERROR; archivo legible y archivo JSON estructurado | `src/log.py`, `logs/tfm.log`, `logs/tfm.jsonl` |
| Registro de modelos | Versiones con alias baseline, champion y challenger, firma, hash de datos y ficha del modelo | `src/mlops/`, `models/` |
| Inferencia por lotes | Entrada y salida tipadas, rangos de funcionamiento y registro de cada predicción | `src/ml/forecaster.py`, `tools/predict.py` |
| Deriva y reentrenamiento | PSI y cobertura con umbrales y procedimiento | `src/mlops/drift.py`, `docs/modelo_y_reentrenamiento.md` |
| Privacidad y seguridad | Seudónimos, registro de nombres fuera del repositorio, derecho de supresión, claves en `.env` | `src/security/`, `.gitignore` |

## Resultados de la validación estadística

Con los datos reales (rondas completas de aire libre, 220 resultados de prueba):

- Los tres modelos comparados con la media del arquero cometen más error: entre 2,9 y 3,3 puntos por ronda más, con intervalos de confianza del 95 % que no incluyen el cero y p menor que 0,01 en el contraste de Wilcoxon. La diferencia es consistente, no un efecto del azar.
- El rango mostrado tiene una cobertura del 81,7 % (138 de 169; intervalo del 95 %: 75,1 % a 86,8 %), compatible con el objetivo del 80 % (p = 0,63).
- El número de resultados previos no se relaciona con el error (Spearman de -0,007; p = 0,92).

## Qué falta o se ha dejado fuera a propósito

La autoevaluación completa, ítem por ítem, está en [`rubrica_madurez.md`](rubrica_madurez.md). Lo principal:

- **Docker y su publicación:** se hacen con la aplicación (ver [`despliegue_y_costes.md`](despliegue_y_costes.md)).
- **Paquete en PyPI e imagen en Docker Hub:** son públicos y quedan como decisión de la autora.
- **Herramienta externa de seguimiento de experimentos (por ejemplo MLflow):** el seguimiento está en `models/` y es
  suficiente para el volumen de experimentos; una herramienta aparte solo aportaría con muchos.
- **Alertas automáticas:** el monitor devuelve el código 1 si hay alertas y queda listo para una tarea programada, pero hoy
  se ejecuta a mano.
- **La integración continua** está creada y falta ver sus primeras ejecuciones en GitHub.

## Notebooks

- `notebooks/03_machine_learning.ipynb`: experimento, comparación de modelos, rango por rondas completas, validación estadística y decisión.
- `notebooks/04_mlops_modelo_en_produccion.ipynb`: registro de versiones, rangos de funcionamiento, deriva, monitor y promoción, con un historial sintético (sus cifras no son resultados del trabajo).
- `notebooks/05_asistente_reglamento.ipynb`: estructura de los libros, identificador de fragmentos y métrica de recuperación (acierto@k y MRR); la evaluación real queda pendiente de la clave de API y de las preguntas de prueba.
- `notebooks/06_privacidad_y_acceso.ipynb`: seudónimos, cuentas, consentimientos (con menores y tutor), alias, avisos y riesgo de reidentificación de las tablas derivadas.
