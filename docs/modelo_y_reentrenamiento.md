# Modelo, rangos de funcionamiento y reentrenamiento

## El modelo

`score_forecaster`: puntuación por ronda esperada de un arquero en su próxima tirada de aire libre = **media de sus tiradas
anteriores en esa división**, con un rango de ± el error típico (percentil 80, calculado con rondas completas). El total
esperado es esa cifra por las rondas previstas, con el rango multiplicado igual.

Es el método que ganó en la validación hacia delante (entrega 3). Con los datos actuales: error medio de 17,8 puntos por
ronda frente a 20,7 (último resultado), 20,9 (Ridge) y 21,1 (Gradient Boosting), y 81,7 % de las puntuaciones dentro del rango
(objetivo 80 %). El modelo guarda solo parámetros (rango y medias por división): no contiene datos de personas.

## Rangos de funcionamiento

El modelo solo es válido dentro de estos límites; fuera de ellos `ForecastRequest.validate` rechaza la entrada con un
mensaje claro (`src/ml/forecaster.py`).

| Entrada | Rango válido | Qué ocurre fuera |
|---|---|---|
| División | R, C, B, L, T o AS | Se rechaza |
| Rondas previstas | 1 o 2 (las que hay en los datos) | Se rechaza |
| Puntuación por ronda del historial | 0 a 360 (aire libre) | Se rechaza |
| Modalidad | Solo aire libre | No hay modelo para sala, campo ni 3D |
| Resultados previos del arquero | 3 o más: fiable; 1 o 2: poco fiable; 0: se devuelve la media de su división, marcada como poco fiable | Siempre se avisa en la salida (`reliable`, `cold_start`) |

## Cuándo reentrenar

El «entrenamiento» es barato (recalcula el rango y las medias y vuelve a evaluar a los candidatos de Machine Learning),
así que se hace con frecuencia y de forma controlada:

| Motivo | Regla | Cómo se detecta |
|---|---|---|
| Datos nuevos | Después de cada competición cargada | `python tools/train_model.py` (si los datos no han cambiado, no hace nada) |
| Cambio de temporada | Al empezar cada temporada | Calendario |
| Deriva de los datos | PSI de la puntuación por ronda superior a 0,2 respecto al entrenamiento (con 30 o más resultados recientes) | `python tools/monitor_model.py` |
| Rango poco fiable | Cobertura inferior al 70 % en 2 competiciones seguidas (el objetivo es el 80 %) | `python tools/monitor_model.py` |

El monitor devuelve el código de salida 1 si hay alertas, de modo que se puede programar en una tarea periódica.

## Procedimiento

1. Cargar los PDF nuevos: `python main.py`.
2. Vigilar: `python tools/monitor_model.py` (anota el resultado en `logs/monitor.jsonl`).
3. Reentrenar: `python tools/train_model.py` (registra versiones nuevas en `models/score_forecaster/`).
4. Promover: `python tools/promote_model.py`. El challenger solo pasa a champion si se puede servir y reduce el error al menos
   0,5 puntos por ronda; la decisión queda en `promotions.jsonl`.
5. Revisar la ficha del modelo (`model_card.md`) y subir `models/` al repositorio.

## Volver a una versión anterior

```
python tools/promote_model.py --set-champion v001
```
Cambia el alias `champion` a esa versión (solo si se puede servir) y lo anota en `promotions.jsonl`. La predicción
(`python tools/predict.py`) usa siempre el champion; con `--model v001` se puede probar una versión concreta.

## Qué guarda cada versión

`models/score_forecaster/vNNN/`: `model.pkl`, `metrics.json`, `signature.json` (entrada y salida), `data_snapshot.json`
(firma de los campos, filas, SHA-256 de los datos y distribución de referencia), `run.json` (semilla, parámetros, versiones
de Python y librerías, commit), `model_card.md` y `.pdf`, y las gráficas `.png`. `registry.json` lista las versiones y los
alias (`baseline`, `champion`, `challenger`).
