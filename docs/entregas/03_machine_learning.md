# Entrega 3. Machine Learning

**Proyecto:** Archery Performance Analytics
**Código:** `src/ml/score_forecast.py` (ejecutable con `python main.py --ml`) y `notebooks/03_machine_learning.ipynb`
**Datos de partida:** tabla Gold `gold_results` de la entrega 2 (`data/archery.db`)

---

## 1. Qué problema resuelve el modelo

**Funcionalidad del producto.** En la ficha del arquero, una **puntuación esperada** para su próxima tirada, acompañada de un rango de referencia.

**Quién la usa y qué decide.** El arquero (y, con su permiso, su entrenador) compara cada resultado con lo que es habitual en él. Una tirada por debajo del rango sugiere un mal día o un problema concreto que conviene revisar; por encima, una mejora real. También permite fijar objetivos realistas antes de una competición.

**Tipo de problema.** Regresión: predecir la **puntuación por ronda** (total dividido entre las rondas disputadas) de una tirada de aire libre a partir del historial previo del arquero en la misma división. La puntuación esperada de una tirada completa (dos rondas) es el doble.

**Por qué por ronda.** Hay arqueros que solo puntúan una ronda (principiantes, retiradas por lesión) y su puntuación es válida: debe contar en el historial. Trabajar por ronda permite comparar resultados de una y de dos rondas sin descartar ninguno.

**Por qué aire libre.** Es la única modalidad de los datos disponibles con varias competiciones consecutivas de la misma liga: cinco tiradas de la Liga de Aire Libre de Cantabria 2026 y el Campeonato de Cantabria de aire libre (08-03-2026 a 05-07-2026). Seis competiciones en total: la 1ª tirada (08-03-2026) se incorporó después, al leer el PDF de la Federación Cántabra.

## 2. Datos de entrada y salida

**Origen.** `gold_results`, una fila por arquero y competición oficial, con identificadores seudonimizados (sin nombres). No se repite ningún paso de adquisición de la entrega 2.

**Salida (variable objetivo).** `score_round` = `total_score` / rondas disputadas, de la competición que se predice.

**Entrada.** Variables calculadas únicamente con competiciones anteriores del mismo arquero y división (todas por ronda):

| Variable | Significado |
|---|---|
| `prev_n` | número de resultados previos |
| `last_minus_mean` | último resultado menos la media previa |
| `max_minus_mean` | mejor resultado previo menos la media previa |
| `trend` | cambio medio por tirada desde el primer resultado |
| `days_since_last` | días desde la última competición |
| `group_minus_mean` | media de la división en fechas anteriores menos la media del arquero |
| `is_youth` | 1 si la clase no es senior, veterano ni general |
| `div_*` | división (recurvo, compuesto, desnudo, tradicional, longbow, Arco y Salud) |

**Disponibilidad en el momento de uso.** Todas están disponibles antes de la tirada: dependen solo del historial.

**Datos usados.** 383 resultados de aire libre, de los cuales **269 tienen historial previo** (83 arqueros). Se usan todos, incluidos **12 con una sola ronda** (media de 173 puntos frente a 453 con dos rondas).

**Control de puntuación máxima.** Aire libre: 36 flechas por ronda x 10 = 360 por ronda (720 en dos rondas); sala: 30 flechas x 10 = 300 por ronda (600 en dos). La X vale 10 al sumar. Una puntuación baja no es un error; sí lo es superar el máximo. Se comprueba en el control de calidad y en el experimento: **ningún resultado supera el máximo** (la ronda más alta es 342 y el total más alto 679).

**Riesgos controlados.**

- **Fuga de información.** Ninguna variable usa la competición que se predice ni posteriores; la media del grupo usa solo fechas estrictamente anteriores.
- **Escala.** Cada división y clase puntúa distinto (distancias y dianas diferentes). Por eso el historial es del mismo arquero **y** división, y el modelo estima la diferencia respecto a la media del propio arquero.
- **Rondas incompletas.** Si un arquero se retira a mitad de una ronda, el listado solo da el total y no se sabe cuántas flechas tiró: su puntuación por ronda queda infravalorada. No puede comprobarse con estos datos (el listado de resultados no trae flechas).
- **Sesgo y tamaño.** Pocas competiciones (seis) y como máximo cinco resultados previos por arquero en validación. Las conclusiones valen para esta liga y no se extrapolan a otras.

## 3. Baseline y selección de modelos

| Modelo | Descripción |
|---|---|
| `baseline_ultima` | repetir el último resultado |
| `baseline_media` | media de sus resultados anteriores |
| `ridge` | regresión lineal regularizada (alpha = 10, variables estandarizadas); simple e interpretable |
| `gradient_boosting` | 100 árboles de profundidad 2 (tasa de aprendizaje 0,05, submuestreo 0,8); recoge relaciones no lineales |

Los dos modelos de ML estiman la diferencia respecto a la media previa y se suma a ella. Se eligen modelos sencillos: con tan pocos datos un algoritmo complejo no se justifica y se desajustaría con facilidad.

## 4. Validación y evaluación

**Estrategia.** Validación **hacia delante en el tiempo**: para predecir una competición se entrena únicamente con las anteriores. No se usa validación cruzada aleatoria, que emplearía resultados futuros para predecir pasados. Hay cuatro competiciones de prueba (03-05, 17-05, 31-05 y 05-07-2026), con **230 resultados** evaluados (220 de dos rondas y 10 de una).

**Métricas.** Error absoluto medio (MAE) y raíz del error cuadrático medio (RMSE), en puntos **por ronda**. `MAE total` expresa el error en puntos de la tirada realmente disputada (predicción por ronda x rondas disputadas).

| Modelo | MAE por ronda | RMSE por ronda | MAE total |
|---|---|---|---|
| `baseline_ultima` | 22,8 | 32,2 | 42,6 |
| **`baseline_media`** | **19,6** | **27,5** | **36,7** |
| `ridge` | 23,1 | 30,7 | 43,0 |
| `gradient_boosting` | 23,3 | 31,1 | 43,4 |

MAE por ronda en cada competición de prueba:

| Competición | `baseline_media` | `baseline_ultima` | `ridge` | `gradient_boosting` |
|---|---|---|---|---|
| 03-05-2026 | 16,6 | 18,5 | 21,2 | 22,8 |
| 17-05-2026 | 24,8 | 26,5 | 29,8 | 30,7 |
| 31-05-2026 | 18,2 | 23,5 | 22,8 | 21,6 |
| 05-07-2026 | 19,2 | 22,4 | 18,9 | 18,7 |

**Errores y limitaciones.**

- Ningún modelo de ML mejora a la media del arquero de forma consistente: en la última competición `ridge` y `gradient_boosting` tienen un error algo menor que la media (18,9 y 18,7 frente a 19,2; diferencia dentro del ruido con 60 resultados), y en las otras tres la media gana.
- **Las tiradas de una ronda se predicen mal**: error de 60,6 puntos por ronda en 10 resultados frente a 17,8 en 220 de dos rondas. En esos 10 la puntuación real quedó siempre por debajo de la esperada (sesgo medio de -61). Cuatro de los diez mayores errores son de este tipo.
- **Concentración en una fecha.** 11 de las 12 tiradas de una ronda son de la competición del 17-05-2026 (11 de sus 60 resultados; las 10 de la prueba son todas de esa fecha) y la otra es del 19-04-2026. Una causa común (por ejemplo, una tirada acortada) es **una hipótesis sin comprobar**; el listado no lo indica.
- Mantener esas tiradas empeora algo el error global: 36,7 puntos de MAE total con todas (230 resultados) frente a 34,9 si se excluyen de historial y prueba (220 resultados). Las filas evaluadas no son exactamente las mismas, así que la comparación es orientativa. Es el precio de no descartar datos válidos, y puede deberse a rondas incompletas (hipótesis sin comprobar).
- El error es mayor en recurvo (MAE 26,5 por ronda en 93 resultados) que en el resto (de 10,7 a 18,1), pero 6 de las 10 tiradas de una ronda son de recurvo; con solo dos rondas el error de recurvo baja a 23,1 (87 resultados), que sigue siendo el más alto. Que además se mezclen clases de edad y niveles es una hipótesis sin comprobar.
- Con más historial el error baja ligeramente (de 23,1 con un resultado previo a 18,3 con cuatro y 16,4 con cinco o más), aunque con 20 a 74 resultados por grupo no es concluyente.

## 5. Decisión y uso en el producto

**Solución elegida.** Para el MVP, la **media por ronda de los resultados anteriores del arquero en la misma división**, multiplicada por el número de rondas de la tirada, con un rango de **± 30,2 puntos por ronda** al mezclar todas las rondas (percentil 80 del error absoluto en validación). Al separar las posibles rondas a medias, el rango del producto es de **± 28,3 por ronda** (± 56,6 para dos rondas), calculado solo con rondas completas; ver la entrega 4. Es la opción más simple, la de menor error y la más fácil de explicar al usuario ("tu media en las tiradas anteriores"). Los modelos de ML se descartan por ahora, no por completo: la evaluación se repite cuando el Gold tenga más competiciones y más modalidades.

**Mejora frente al baseline.** Ninguno de los modelos de ML supera al baseline de la media; la aportación del experimento es contar con una referencia validada y un procedimiento reproducible para decidir cuándo compensa pasar a ML.

**Salida para el frontal.** Tabla `proxima_tirada` (hoja del Excel `ml_score_forecast.xlsx` en la carpeta Gold): por arquero y división, `esperada_ronda`, `esperada_2_rondas`, `rango_bajo`, `rango_alto` y `prev_n`.

- **Significado.** "Puntuación habitual esperada y rango en el que cae la mayoría de las tiradas"; no es una garantía.
- **Cautelas.** Con uno o dos resultados previos la estimación es poco fiable y el frontal debe indicarlo; una competición distinta (campeonato, otra distancia) o una retirada pueden salirse del rango; el rango es una referencia para interpretar, no para evaluar al arquero.

**Reproducción.** `python main.py --ml` (necesita `scikit-learn`) o `notebooks/03_machine_learning.ipynb`. Con los datos de demostración no hay suficientes competiciones de aire libre para validar y el experimento lo indica.

## Cambios y mejoras respecto a la entrega anterior

La entrega 2 no se modifica; estos son los cambios posteriores, todos comprobados en la ejecución actual con los datos reales.

- **Demostración sin `sample/`.** Los PDF ficticios están en `data_demo/raw/` (misma estructura que `data/`); `python main.py --demo` trabaja directamente ahí.
- **Hojas de Silver y de Gold.** El flujo explica que 157 hojas en Silver son 153 con puntuaciones (Gold) y 4 de arqueros inscritos que no tiraron.
- **Validación del ranking.** Los empates en el primer puesto son válidos (se comparte el puesto) y ya no se tratan como error. En los PDF que no imprimen desempates (3D del Bosque y Campeonato 3D) se acepta cualquier puesto dentro del empate.
- **Identificación.** La misma licencia es la misma persona; el mismo nombre con otra licencia solo se une si coincide el club y, si no, se anota en `possible_duplicates` para revisión manual (`--merge-archers`).
- **Control de puntuación máxima.** Aviso si un resultado supera el máximo (sala 300 y aire libre 360 por ronda); las puntuaciones bajas no se tratan como error. La X vale 10 también al convertir flechas en puntos. Ningún resultado lo supera.
- **Nuevos lectores (`src/data/read_federation.py`).** Se leen 11 PDF de la Federación Cántabra que antes se excluían: tiradas 3ª a 5ª de la Liga de Sala, Campeonato de Sala (clasificación), 1ª tirada de aire libre (formato manual), jornadas 1 y 2 de 3D, tiradas 3ª a 5ª del Bosque y Campeonato 3D. Pasan los mismos controles de sumas y puestos que el resto. Los PDF de las ligas acumuladas (sala y 3D) no se cargan como competición, porque repetirían resultados: se usan para validar. Resultado del cruce: todos los totales coinciden (0 distintos en las 8 comparaciones: 3 tiradas de sala y 5 jornadas de 3D).
- **Datos totales.** Pasan de 7 competiciones y 392 resultados a 18 competiciones y 1.088 resultados (más las 157 hojas de puntuación).
- **Documentos de referencia.** El libro de reglas de World Archery se clasifica como documento de referencia y no como excluido.
- **Clubes.** Los nombres se normalizan (mayúsculas, acentos, espacios, prefijo CDE) con una tabla `club_aliases.xlsx` editable. Arqueros con más de un club: 22 de 177 tras normalizar (106 de 168 antes de normalizar, en una ejecución previa a completar los clubes de las tiradas de sala). Los 22 restantes incluyen siglas (ASB) y nombres que pueden ser cambios reales de club; la tabla propone, no decide.
- **Fuente registrada.** La página de resultados de la Federación Cántabra consta en `sources.xlsx`. Su Aviso Legal (versión 3.0, 10-03-2021) permite descargar y guardar solo para uso personal y exige autorización escrita para distribuir, comunicar públicamente o enlazar el sitio. Las descargas se hicieron a mano y no hay descarga automática.
- **Machine Learning.** Experimento (`--ml`) con todos los resultados válidos, por ronda y con validación hacia delante. Al incorporar la 1ª tirada de aire libre las cifras de la sección 4 cambian respecto a la versión anterior del documento (383 resultados en lugar de 329; mejor modelo sigue siendo la media: MAE 19,6 por ronda) y la conclusión no cambia.

**Pendiente (no resuelto).**

- Tres PDF de eliminatorias y equipos se reconocen pero no tienen lector (extra previsto).
- Filas no cargadas: 24 en total, todas con motivo en `data/private/rows_not_loaded.xlsx`. Son arqueros sin puntos ni puesto (0 puntos) y clases infantiles o de Arco y Salud que el PDF da sin división (Alevín, Benjamín, AS2, Novel), además de una fila de la 3ª tirada de sala con una cifra perdida.
- Seis competiciones (jornadas 3D, tiradas del Bosque y la 3ª tirada de sala) no indican fecha en el PDF: se cargan sin fecha hasta que se rellene `competition_dates.xlsx`. En 3D, la cifra extra que el PDF del Bosque imprime en los empates se guarda como primer desempate sin que el PDF indique su significado; falta confirmarlo.
- Sala de las tiradas 3ª a 5ª: el club se toma de la liga acumulada (el PDF no lo trae) y se asigna solo si es único.
- Nombres de club del Campeonato 3D con espacios partidos en el PDF: se recomponen con los clubes conocidos y, si no, con la variante de menos espacios; revisar en la tabla de alias.
- Clases de edad: solo se unifica la escritura (Sub15 = U15 = Sub 15); no se asigna equivalencia entre Cadete, Juvenil y U18.
- Las tablas derivadas (siglas, club y resultados) no se publican y no tienen un mecanismo de protección propio. El análisis de reidentificación (k-anonimato) está en `notebooks/06_privacidad_y_acceso.ipynb`: con los datos reales (254 arqueros en 93 grupos) hay 60 grupos de un solo arquero y el 52 % de los arqueros está en grupos de menos de 5.
- En campo, la edad no figura en las hojas. La ficha de la aplicación Streamlit lo avisa expresamente (`age_unconfirmed` en `src/services/ficha_view.py`); la comparación entre arqueros no usa la edad deducida.
- Las causas de los errores grandes (retiradas, tiradas acortadas, mezcla de clases de edad) son hipótesis sin comprobar.
