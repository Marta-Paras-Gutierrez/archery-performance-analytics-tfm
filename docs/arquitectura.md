# Arquitectura

El proyecto se ejecuta **en local**: no hay servicios desplegados. Las piezas son un proceso por lotes, un registro de
modelos en carpetas y una aplicación en Streamlit que se lanza en el equipo de la persona que la usa.

```mermaid
flowchart LR
    pdf[PDF de resultados<br/>federaciones] --> raw[Raw]
    raw --> silver[Silver<br/>lectura, calidad,<br/>seudonimización]
    silver --> db[(SQLite<br/>Gold)]
    db --> train[Entrenamiento<br/>tools/train_model.py]
    train --> reg[(models/<br/>registro de versiones)]
    reg --> predict[Predicción por lotes<br/>tools/predict.py]
    db --> predict
    db --> app[Aplicación Streamlit<br/>perfiles arquero, entrenador,<br/>juez y administración]
    predict --> app
    predict --> logs[logs/*.jsonl]
    logs --> monitor[Vigilancia<br/>tools/monitor_model.py]
    monitor -->|alerta| train
```

## Qué corre y dónde

| Pieza | Dónde corre | Comando |
|---|---|---|
| Proceso de datos (Raw → Silver → Gold) | Equipo local | `python main.py` |
| Entrenamiento y registro | Equipo local | `python tools/train_model.py` |
| Predicción por lotes | Equipo local | `python tools/predict.py` |
| Vigilancia del modelo | Equipo local | `python tools/monitor_model.py` |
| Aplicación (Streamlit; el prototipo HTML es el plan B) | Equipo local | `streamlit run app/streamlit_app.py` |
| Asistente del reglamento (opcional) | Equipo local, con la API de Gemini | `streamlit run src/assistant/chat_app.py`, o la pestaña «Asistente del reglamento» de la aplicación |

## Tipo de inferencia

**Por lotes**: una consulta por arquero y división, desde la línea de comandos o desde la aplicación. No hay
endpoints; la interfaz es `ForecastRequest` → `ForecastResult` (`src/ml/forecaster.py`) y se prueba en `tests/test_mlops.py`.

## Datos y privacidad

Los nombres reales solo están en `data/private/` (fuera del repositorio). El resto del sistema trabaja con identificadores
seudonimizados. El acceso a la ficha de otra persona exige el consentimiento del arquero (`src/security/access.py`).

## Módulos de la aplicación

La lógica de cada pantalla vive en `src/services/` y no depende de Streamlit, para poder probarla sin interfaz (`app/streamlit_app.py` solo dibuja).

| Módulo | Qué hace |
|---|---|
| `scoring`, `register_flow`, `own_sessions`, `my_sessions` | Puntuación por impacto, registro tanda a tanda, tiradas propias (también las importadas del móvil) y su análisis |
| `ficha_view`, `ficha_chart`, `archer_sheet` | Ficha del arquero: previsión con rango y gráfica con periodo, entrenamientos y escala por rondas |
| `bracket` | Cuadro de eliminatorias (individual, por equipos y mixto), port de `bracket.js` |
| `judge_log`, `acta_pdf` | Registro de la competición (turnos, entrenamiento, suspensiones, horarios) y acta en PDF con el escudo que inserta el juez |
| `uploads`, `admin_tools`, `calendar_store` | Competiciones subidas, duplicados, carga de PDF, alias de club y calendario |
| `src/ui/` | Componentes HTML incrustados: diana y cronómetro (`timer_frontend`) |
