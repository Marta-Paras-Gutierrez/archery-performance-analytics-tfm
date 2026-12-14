# Guía de contribución

## Flujo de trabajo con ramas

- `main` es la rama estable: siempre pasa la integración continua. No se sube nada directamente a `main`.
- Cada cambio se hace en una rama propia: `feature/<tema>` (funcionalidad), `fix/<tema>` (corrección) o
  `docs/<tema>` (documentación).
- Se abre una *pull request* hacia `main`. Solo se acepta con todos los trabajos de CI en verde
  (calidad del código, pruebas y cobertura, seguridad, entrenamiento de humo, paquete y documentación).
- Mensajes de commit en español, en imperativo y con el motivo: «Corrige el puesto con empates sin desempate».
- Una versión estable se marca con una etiqueta (`v0.4.0`) y el número se actualiza en `pyproject.toml`.

## Antes de subir un cambio

```
pip install -r requirements-dev.txt
ruff check .
pytest --cov=src --cov-fail-under=60
python tools/train_model.py --synthetic
```

## Reglas del proyecto

- Los datos reales, los PDF en bruto y las claves (`.env`) **no se suben nunca**. Los PDF de la demo son ficticios.
- Todo cambio en la lógica lleva su prueba en `tests/`.
- Los mensajes del programa usan `logging`, no `print` (salvo el resultado que pide la persona).
- Cualquier cambio de las dependencias se anota en `requirements.txt` con versión exacta.
- El modelo no se sustituye a mano: se entrena (`tools/train_model.py`) y se promueve (`tools/promote_model.py`), y
  queda anotado en `models/<modelo>/promotions.jsonl`.
