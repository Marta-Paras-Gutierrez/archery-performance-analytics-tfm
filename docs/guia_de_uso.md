# Guía de uso

Instrucciones detalladas de uso del proyecto (antes en el README). El resumen en inglés está en el README de la raíz.


Aplicación centrada en el arquero: permite ver su posición en una competición, en qué dianas
rinde mejor o peor que su grupo y cómo evoluciona entre competiciones. TFM del Máster en
Data Science e IA (Evolve).

Flujo de datos: **Raw → Silver → Gold**, con SQLite y SQL (funciones de ventana).

## Probarlo (sin datos reales)

```
pip install -r requirements.txt
python main.py --demo
python main.py --demo --archer-id ADA-0001     # ficha de un arquero ficticio
```

`--demo` procesa los PDF **ficticios** de `data_demo/raw/` (nombres, clubes y competiciones
inventados) y guarda todo en `data_demo/`, con la misma estructura que `data/`. Esos PDF son los
únicos que se suben al repositorio; el resto de `data_demo/` se genera al ejecutar. Se pueden
volver a crear con `python tools/make_demo_pdfs.py`.

Una hoja de puntuación sin puntuaciones es un arquero inscrito que no tiró: se conserva en Silver
y no entra en Gold (por eso 157 hojas de un campeonato pueden dar 153 resultados Gold).

## Con datos propios

1. Copiar los PDF a `data/raw/` (hojas de puntuación y/o resultados finales; el tipo se detecta
   por el contenido, no por el nombre).
2. `python main.py`

Formatos reconocidos: hojas de puntuación de campo/3D, resultados "por Clase y División", resultados
de Archery Reg (aire libre) y los PDF de la Federación Cántabra (Liga y Campeonato de Sala, 1ª tirada
de aire libre, 3D). Las ligas acumuladas de sala y 3D no se cargan: sirven para validar las tiradas.
Las eliminatorias y los equipos se reconocen, pero todavía no tienen lector. Los libros de reglas de
World Archery se clasifican como documentos de referencia.

Dos archivos de `data/reference/` se rellenan a mano (no se suben al repositorio):
`competition_dates.xlsx` (fecha de las competiciones cuyo PDF no la indica) y `club_aliases.xlsx`
(nombre oficial de cada club; el programa propone y la administradora decide). Las filas que no se
cargan, con su motivo, quedan en `data/private/rows_not_loaded.xlsx`.

Una misma persona se reconoce aunque cada fuente ordene el nombre distinto. Los nombres casi
iguales por iniciales se anotan en el registro privado (hoja `possible_duplicates`) y se unen a
mano: `python main.py --merge-archers CONSERVAR UNIR`.

Control de puntuación máxima: sala 300 por ronda (30 flechas x 10) y aire libre 360 (36 x 10); la X
vale 10 al sumar. Una puntuación baja es válida (principiantes, retiradas por lesión): solo se avisa
si se supera el máximo.

`python main.py --ml` ejecuta el experimento de Machine Learning (entrega 3, necesita `scikit-learn`):
puntuación esperada por ronda de aire libre, con todos los resultados, también los de una sola ronda.

Un PDF con un formato que no se reconoce, o que no supera las comprobaciones, se excluye y se
avisa; el resto se procesa igualmente.

## Listado de clubes y arqueros (licencias)

`python main.py --load-reference ruta/BBDD.xlsx` revisa el Excel (nulos, repeticiones, licencias
raras), agrupa las licencias de una misma persona (nacional + autonómica gallega, provisional +
oficial) y deja el resultado en `data/private/reference_archers.xlsx`. Contiene datos personales:
nunca se sube al repositorio.

## Estructura

```
main.py            ejecuta el flujo completo
src/data/          lectura de PDF, registro de fuentes y base de datos
src/processing/    comprobaciones de calidad y capa Silver
src/security/      seudonimización de arqueros y perfiles (diseño)
src/analysis/      capa Gold (SQL) y ficha del arquero
src/services/      lógica de las pantallas sin Streamlit: puntuación, mis tiradas, ficha y su gráfica, eliminatorias, registro del juez, subidas, administración, acta en PDF
src/ui/            componentes HTML de la app: diana y cronómetro
src/ml/            experimento de Machine Learning (entrega 3)
notebooks/         01 fuentes de datos, 02 flujo completo, 03 Machine Learning, 04 MLOps, 05 asistente, 06 privacidad y acceso
app/               aplicación Streamlit (ficha, registro de tiradas, acceso, entrenador, juez y administración)
data_demo/raw/     PDF ficticios para la demostración (misma estructura que data/)
tools/             generador de los PDF ficticios (necesita reportlab), entrenamiento y vigilancia del modelo y exportación de datos para la demo HTML
docs/              documentos de las entregas (docs/entregas/) y hoja de ruta
```

## Aplicación (Streamlit)

```
pip install streamlit
python main.py                        # (o python main.py --demo) para crear la base de datos
streamlit run app/streamlit_app.py    # con ARCHERY_DEMO=1 trabaja con data_demo/
```

La primera vez pide crear la cuenta de la administradora; después ella crea el resto de cuentas y concede los perfiles (arquero, entrenador, juez, administración). Las cuentas y los consentimientos viven en `data/private/access.db` (fuera del repositorio). El juez puede descargar el acta en PDF. El aspecto sigue los colores del prototipo y la navegación es un menú lateral (en el móvil, detrás del botón ≡). Para publicarla con un enlace, ver `docs/desplegar_streamlit.md`. La pestaña «Registrar tirada» anota una tirada con el teclado o sobre la diana (sala, aire libre, NFAA o entrenamiento libre) y, al guardarla, la compara con las últimas cinco del mismo formato y distancia. «Mis tiradas» ordena y filtra las guardadas, marca el P.B., compara por periodos de 15 o 30 días y enseña la hoja de puntuación y dónde cayeron las flechas. El juez tiene «Eliminatorias»: cuadro individual, por equipos o mixto a partir de la clasificación, con cabezas de serie de la WA, byes, marcadores por sets o acumulados, desempate y no presentados. Anotar sin conexión se hace con la versión HTML instalada en el móvil como aplicación web (PWA; ver `docs/desplegar_streamlit.md`), exportando las tiradas a JSON e importándolas en Streamlit. El juez tiene también «Registro de la competición» (horas de inicio, entrenamientos oficiales, entradas a tanda y suspensión), que rellena los horarios del acta. El arquero tiene «Subir competición» (PDF con el listado, que la administración revisa por excepción en «Archivos subidos»; se guarda en la base privada y no se publica) y el acta incluye terreno, amonestaciones y observaciones. La administración tiene además «Duplicados» (fusionar o marcar como distintos; por defecto sin nombres), «Carga de PDF» (guarda los PDF en `data/raw/` y ejecuta `main.py`) y «Alias de club» (edita `club_aliases.xlsx`).

## Demo HTML (plan B del frontal)

`docs/mockup/prototipo/index.html` se abre directamente en el navegador (usuarios `arquera`, `entrenador`, `menor`, `juez`, `admin` y `todo`; contraseña `1234`). Usa datos ficticios. Para ver datos reales seudonimizados (sin nombres), ejecutar `python tools/export_demo_data.py`: genera `docs/mockup/prototipo/datos_reales.js` a partir de `data/archery.db`, y ese archivo no se sube al repositorio (está en `.gitignore`).

El prototipo incluye eliminatorias individuales, de equipo y de equipo mixto (formato de la tabla de la RFETA), la diana NFAA de 5 manchas y el registro 3D por grupos de tamaño. Las categorías de edad y quién cuenta como menor están en `docs/categorias_edad.md`. También hay un calendario con sedes y avisos de cambio o anulación, una gráfica de evolución con periodo y entrenamientos (normalizados a una ronda y unidos por una línea) y una comparación de entrenamientos por periodos de 15 o 30 días. El administrador puede cargar los calendarios en PDF de la RFETA y de la Federación Cántabra (`tools/read_calendar.py` o la pestaña «Calendario» de Streamlit) y revisar las filas antes de publicarlas. Para probar en el móvil, ver `docs/probar_en_movil.md`.

## Privacidad

El nombre real no entra en Silver, Gold ni en la base de datos: cada arquero tiene un
`archer_id` y la correspondencia con su nombre vive solo en `data/private/`, fuera del
repositorio. Los datos originales no se suben (los términos de uso de Ianseo prohíben su
recogida automática y su republicación).

## Asistente normativo (opcional)

Responde preguntas sobre el reglamento de World Archery usando solo el texto de los libros e indica
libro, capítulo y artículo. Vive en `src/assistant/` y será una página más de la aplicación del MVP.

1. Deja los PDF de los libros en `data/rulebooks/` (no se suben: son de World Archery) y la clave de
   Gemini en un archivo `.env` (`GEMINI_API_KEY=...`, también fuera del repositorio).
2. `pip install -r requirements-assistant.txt`
3. `python tools/index_rulebooks.py`: detecta cada libro (nombre, idioma y estructura) sin que haya que
   escribirlos, los trocea y los indexa en `data/chroma_rulebooks/`. Con la cuota gratuita de la API
   puede necesitar varios días; al repetirlo solo indexa lo que falta.
4. `streamlit run src/assistant/chat_app.py` (o desde la pestaña «Asistente del reglamento» de la aplicación, que aparece cuando hay clave y libros indexados)

Para añadir un libro basta con dejar su PDF en `data/rulebooks/` y repetir el paso 3. Si un libro se lee
mal, `books.detectar_libros(..., overrides={"archivo.pdf": {...}})` corrige su configuración sin tocar el código.

## Ciclo del modelo (MLOps)

El modelo de puntuación esperada se entrena, se registra con versión, se promueve y se vigila con cuatro comandos
(más detalle en `docs/modelo_y_reentrenamiento.md`):

```
python tools/train_model.py          # entrena y registra versiones en models/ (si los datos no cambian, no hace nada)
python tools/promote_model.py        # compara challenger y champion y promueve si mejora lo exigido
python tools/predict.py --archer-id ABC-0001 --division R --rounds 2
python tools/monitor_model.py        # deriva y cobertura del rango tras una competición nueva
```

- **Inferencia por lotes:** una consulta por arquero y división; entrada y salida tipadas (`ForecastRequest` y
  `ForecastResult`) y rangos de funcionamiento comprobados.
- **Artefactos de cada versión** (`models/score_forecaster/vNNN/`): `model.pkl`, `metrics.json`, `signature.json`,
  `data_snapshot.json` (firma y SHA-256 de los datos), `run.json` (semilla, parámetros, versiones, commit), ficha del modelo
  y gráficas. `registry.json` lleva los alias `baseline`, `champion` y `challenger`.
- **Sin datos reales:** `python tools/train_model.py --synthetic` entrena con datos inventados (es lo que hace la integración
  continua).
- **Comandos instalables:** `pip install -e .` crea `archery`, `archery-train`, `archery-promote`, `archery-predict` y
  `archery-monitor`.
- **Documentación:** `pip install mkdocs` y `mkdocs serve` muestran `docs/` como una web local.

## Pruebas

`pytest` (o `python -m unittest discover -s tests -t .`) ejecuta las pruebas: calidad de datos, identidad de los
arqueros, clubes, lectores, rango del modelo, estadística, registro y promoción de modelos, contrato de entrada,
alertas de deriva, registro estructurado, detección de libros y el proceso completo con la demo. En GitHub se lanzan solas en cada subida (`.github/workflows/ci.yml`: calidad, pruebas con cobertura, seguridad, entrenamiento de humo y paquete).
Más detalle en `docs/mlops_y_reproducibilidad.md`.

## Mensajes y registro (logging)

El programa usa el módulo `logging`, no `print`, para sus mensajes: INFO (progreso), WARNING (algo a
revisar: avisos de calidad, archivos excluidos, posibles duplicados) y ERROR (algo que no se pudo
hacer). Cada comprobación superada se registra en DEBUG: se ve con `python main.py --verbose`. Todo
queda en `logs/tfm.log` (no se sube al repositorio). La ficha de `--archer` sí se muestra con `print`,
porque es el resultado que se pide, no un mensaje.

## Estado

Implementado: lectura de hojas de puntuación y resultados finales, comprobaciones de calidad,
Silver, SQLite, Gold, ficha del arquero, seudonimización, lectores de los PDF de la Federación
Cántabra, normalización de clubes y el experimento de Machine Learning (entrega 3).
Previsto (ver `docs/hoja_de_ruta.md`): prototipo en pantalla, asistente de normativa con los
libros de World Archery, perfiles de entrenador y juez.
