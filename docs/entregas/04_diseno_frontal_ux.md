# Entrega 4 - Diseño del frontal y experiencia de usuario

Archery Performance Analytics. Este documento diseña el frontal del MVP y recoge el **prototipo interactivo ya implementado** (HTML, CSS y JavaScript, sin servidor). El MVP funcional se presenta el 10 de diciembre de 2026. Todas las pantallas usan **datos ficticios** y arqueros seudonimizados (`DEM-0001`, `DEM-0002`…).

## 1. Utilidad y valor del producto

**Usuarios.** El arquero de tiro con arco que compite en ligas y campeonatos, el entrenador (solo con el consentimiento del arquero), el juez y la administradora. Cada perfil tiene su propia vista; la del arquero es la principal.

**Problema.** Los resultados se publican en PDF de formatos distintos y no permiten saber cómo va cada arquero: dónde quedó respecto a su grupo, cómo evoluciona entre competiciones, qué dianas se le dan mejor o peor y qué puntuación cabe esperar en la próxima tirada.

**Funcionalidades esenciales del MVP.**

- Posición en una competición, dentro de su grupo (división, clase y sexo).
- Evolución de la puntuación entre competiciones.
- Mejores y peores dianas frente al grupo (campo y 3D, donde hay hoja de puntuación).
- Puntuación esperada de la próxima tirada, con un rango y sus rondas previstas.
- Ventana de administración, solo para la administradora, para cargar PDF, revisar duplicados y avisos de calidad sin usar la terminal.

**Qué podrá decidir o hacer.** Ver si una tirada fue mejor o peor de lo habitual, fijarse un objetivo realista para la siguiente y saber en qué dianas conviene entrenar. La puntuación esperada es una referencia, no una garantía.

## 2. Flujo de usuario

1. **Acceso.** El arquero entra con su perfil. Solo ve su ficha; ver la de otra persona exige su consentimiento, que puede retirar.
2. **Selección.** Elige la competición y las **rondas previstas** (las que se disputan en esa tirada, dato que conoce antes de competir).
3. **Resultado.** Recibe en una sola pantalla su posición, su puntuación, la evolución entre tiradas, la puntuación esperada con su rango y, en campo y 3D, sus mejores y peores dianas.
4. **Después.** Puede cambiar de competición, comparar con la media de su grupo o consultar el reglamento (extra: asistente normativo).
5. **Administración (solo administradora).** Sube los PDF nuevos, lanza el proceso, revisa avisos de calidad y posibles duplicados, y confirma fusiones de fichas y nombres de club.

Se prioriza un flujo corto: dos selectores y un resultado, sin pasos intermedios.

## 3. Diseño del frontal

El **prototipo interactivo** está en `docs/mockup/prototipo/`. Se abre con doble clic en `index.html`, sin instalar nada. Las imágenes de abajo son capturas de ese prototipo (se regeneran con `python prueba_humo.py <carpeta>`).

| Archivo | Contenido |
|---|---|
| `index.html`, `styles.css` | Estructura, estilos, enfoque visible y versión móvil e impresión |
| `data.js` | Datos ficticios (usuarios, arqueros, competiciones, consentimientos, tiradas, juez, administración) |
| `target.js` | Lógica pura de la diana: puntuación por impacto, tandas, hoja de puntuación, P.B. y dispersión descriptiva |
| `bracket.js` | Lógica pura del cuadro: cabezas de serie de la WA, byes, marcadores, avance y desempate |
| `app.js` | Pantallas y eventos |
| `pruebas.js` | 42 pruebas de `target.js` y `bracket.js` con node (`node pruebas.js`) |
| `prueba_humo.py` | Prueba de humo con Playwright: 234 comprobaciones, incluida la ausencia de desbordes en móvil |

**Acceso.** Usuarios de prueba `arquera`, `entrenador`, `juez`, `admin` y `todo`, todos con contraseña `1234`. La cuenta `todo` reúne las vistas de arquero, entrenador y juez, y el selector «Ver como» solo le muestra esos tres perfiles; el resto de cuentas no lo ven.

**Arquero: ficha.** Tres selectores (competición, rondas previstas y, en 3D, orden de dianas). La puntuación esperada es la de una ronda por las rondas previstas, con el rango multiplicado igual. Para enseñar la diferencia entre un caso normal y una posible ronda a medias basta cambiar la competición de la misma ficha:

![Ficha: caso normal](../mockup/01_ficha_caso_normal.png)

![Ficha: posible ronda a medias](../mockup/02_ficha_ronda_a_medias.png)

En el caso a medias el resultado se muestra aparte: se avisa, no entra en la media del rango y no se compara con el rango de las rondas previstas. Los avisos de pocos resultados previos y de sin datos por diana salen de los propios datos (el arquero `DEM-0003` tiene pocos resultados, visto desde la vista de entrenador).

**Arquero: registrar tirada.** Formato WA 18 m, WA 70 m o entrenamiento libre. Se anota con el teclado de puntuaciones (colores de la diana y siempre el número) o tocando la diana, que calcula la puntuación y guarda dónde cae. X vale 10 y M vale 0. Con la parte oficial completa el teclado se bloquea y solo se escribe en una **tanda extra** pedida a propósito; las extras no cuentan para el total oficial ni para el P.B. Una tirada incompleta se puede guardar, con aviso. La dispersión es descriptiva (centro del grupo, apertura, radio medio) y no da consejos. El teclado muestra solo las zonas de la diana elegida (por ejemplo X a 6 y M en el triple vertical). En el triple vertical y en Vegas, si se tocan dos flechas en la misma diana de una tanda, puntúa la de menor valor y la de mayor valor pasa a M; con el teclado no se sabe en qué diana cayó cada flecha y no se aplica (regla por confirmar con el reglamento).

![Registrar tirada](../mockup/03_registrar_tirada.png)

**Arquero: mis tiradas.** Listado con selector de orden (por defecto fecha, de más reciente a más antigua), filtro por formato y la marca «★ P.B.» (mejor tirada oficial completa de cada formato, sin tandas extra; el entrenamiento libre no tiene P.B.). Cada tirada abre su **hoja de puntuación imprimible en formato tablilla**: filas de 12 flechas en dos tandas de 6, con ET, Doz, RT, Hits y Golds, los colores de cada zona con su número y las firmas.

![Hoja de puntuación](../mockup/04_hoja_puntuacion.png)

![Mis tiradas](../mockup/05_mis_tiradas.png)

En Streamlit «Mis tiradas» es una pantalla propia del menú del arquero, con las mismas reglas que el prototipo: orden y filtro, ★ P.B. (solo tiradas completas), comparación por periodos de 15 o 30 días, hoja de puntuación y descripción de los impactos (la lógica está en `src/services/my_sessions.py`, con sus tests). Los impactos se dibujan como puntos en centímetros, sin los anillos de la diana.

**Consentimiento en ambos lados.** El entrenador escribe el código privado del arquero y la solicitud queda pendiente, sin mostrar datos. Su cupo es de 3 arqueros (cuentan accesos vigentes y solicitudes pendientes) y cada arquero con acceso tiene su pestaña. El arquero, en «Mi acceso», acepta, deniega, retira o renueva; el consentimiento caduca a los 12 meses y avisa cuando quedan 30 días o menos.

![Mi acceso](../mockup/06_mi_acceso.png)

![Entrenador con solicitudes pendientes](../mockup/07_entrenador_pendiente.png)

![Entrenador: ficha con acceso](../mockup/08_entrenador_ficha.png)

**Juez.** Clasificación por grupo, ordenable, con empates exactos avisados y «No presentado», que saca al arquero del cuadro y recoloca a los demás. **Eliminatorias:** cuadro de 1/4, 1/2, final y bronce con la colocación de cabezas de serie de la WA, byes solo en la primera ronda, marcador por partido, avance automático y desempate (flecha y, si vuelve a empatar, la más cercana al centro). En las rondas siguientes un hueco vacío significa «rival aún desconocido», nunca bye. **Registro de la competición:** inicio de rondas, rondas de entrenamiento oficial, suspensión con motivo. **Acta:** formulario con todos los apartados del modelo de la liga (`docs/referencias/`): datos, horarios, evaluación de 1 a 5 con promedio, 36 comprobaciones, impresiones, amonestaciones, jurado de apelación, participación y relación de jueces. Los horarios, los arqueros retirados y la participación por categoría y sexo vienen rellenados desde el registro y la clasificación; el resto lo escribe el juez. La vista final se imprime o se guarda como PDF.

![Cuadro de eliminatorias](../mockup/09_cuadro.png)

![Cuadro con byes](../mockup/10_cuadro_con_byes.png)

![Registro de la competición](../mockup/11_registro_competicion.png)

![Acta (vista final)](../mockup/15_acta.png)

**Administración.** Posibles duplicados con «Fusionar» y «Son distintos»; carga de PDF con ejecución del proceso (simulada en el prototipo); archivos subidos por arqueros con **revisión por excepción** (los que pasan los controles quedan provisionales y se aprueban de una vez, y solo se revisan los que fallan); alias de club y registro de cambios, que se rellena con cada acción de la demostración. **Calendario de competiciones:** carga del PDF del calendario (RFETA o Federación Cántabra), revisión de las filas leídas con sus avisos (fecha supuesta, aplazada) y publicación; anulación y cambio de sede, que avisan al arquero. En el prototipo la lectura del PDF es simulada; en Streamlit la hace `src/data/read_calendar.py` y se guarda en `data/reference/calendar.xlsx`.

![Administración](../mockup/12_administracion.png)

**Móvil.** Las pantallas se apilan sin desbordes (comprobado en 390 px para los cuatro perfiles).

![Móvil: ficha](../mockup/13_movil_ficha.png)

![Móvil: diana](../mockup/14_movil_diana.png)

Cada elemento sale de datos que ya existen:

| Elemento de la pantalla | Origen |
|---|---|
| Posición, puntuación y distancia al primero | `gold_results` (`position`, `total_score`, `gap_to_first`, `group_size`) |
| Evolución entre tiradas | `gold_results` (puntuación por ronda de cada competición) |
| Mejores y peores dianas | `gold_target_performance` (`diff_vs_group`) |
| Puntuación esperada y rango | experimento de Machine Learning (media de las tiradas anteriores) |
| Club actual | `gold_archer_clubs` |
| Duplicados, alias de club y filas no cargadas | `possible_duplicates`, `club_aliases.xlsx`, `rows_not_loaded.xlsx` |

## 4. Experiencia de usuario

**Claridad de la información.** Arriba, cuatro cifras con su contexto (posición, puntuación, esperada, diferencia con su media). Debajo, los gráficos. Cada cifra lleva una frase que dice de dónde sale.

**Gráficos y controles.**

- Evolución: línea con una banda que marca el rango; es lo más directo para ver si una tirada queda dentro de lo habitual.
- Puntuación esperada: una barra con el rango y la cifra central, en lugar de un número suelto, para que se vea la incertidumbre.
- Dianas: barras hacia arriba y hacia abajo respecto al grupo; las tres mejores y las tres peores van resaltadas.
- Controles: tres selectores (arquero, competición y rondas previstas). No hay formularios largos.

**Resultados inciertos y errores** (pantalla de estados).

- *Pocos resultados previos:* con uno o dos, el rango se marca como poco fiable.
- *Posible ronda a medias:* un resultado con menos rondas que las previstas en esa competición se muestra aparte y no se usa para calcular el rango. El listado no dice si fue una retirada o un resultado bajo, y la puntuación sigue contando. Esta decisión sale del feedback de la entrega 3.
- *Sin datos por diana:* en aire libre y sala solo hay totales por ronda, y el mensaje lo explica.
- *Sin consentimiento:* se explica por qué no se puede ver la ficha y cómo darlo.
- *Resultados dudosos:* competiciones sin fecha, posibles duplicados y puntuaciones por encima del máximo se avisan, no se ocultan.

**Criterios de usabilidad (tutoría con el profesor).**

- *Claridad y consistencia:* cada perfil tiene un menú corto, con los mismos nombres y la misma disposición en todas las pantallas.
- *Pantallas poco cargadas y adaptables al móvil:* una idea por tarjeta y columnas que se apilan en pantallas estrechas.
- *Decisiones del usuario:* selectores de competición, rondas previstas y orden; el usuario elige, no solo mira.
- *No usar solo el color:* cada dato lleva también texto, número, signo o forma (▲ y ▼, rayado en lo peor, la etiqueta «P.B.»).
- *Orden cuidado y elegible:* por defecto, el que mejor encaja en cada caso (clasificaciones por puesto, evolución por fecha, tiradas de la más reciente a la más antigua), con un selector para cambiarlo.
- *Una sola cuenta con varias vistas:* quien es arquero, entrenador y juez no cambia de cuenta; el selector «Ver como» muestra solo los perfiles que tiene.
- *Usabilidad, no relleno:* solo se añade lo que ayuda a decidir; lo demás está en `docs/trabajo_futuro.md`.

El prototipo cumple estos criterios: selectores en cada pantalla, una sola cuenta con varias vistas, nada solo con color (▲ y ▼, rayado, «P.B.», texto en cada estado), orden elegible y enfoque visible con el teclado. La app real con datos reales (Streamlit) los repite con la misma lógica de perfiles.

**Puntuación de cada ronda.** La ficha muestra la puntuación de cada ronda (por ejemplo 260 + 250), porque en una tirada real las rondas casi nunca coinciden. La gráfica y la previsión usan la media de las rondas, que es la unidad con la que se calculó el rango.

**Cómo se calcula el total esperado.** Puntuación esperada por ronda por las rondas previstas, con el rango multiplicado igual. Todo se calcula en `src/ml/range_check.py`.

**Comprobación del rango.** Con los datos reales, el rango por ronda es de ±28,3 puntos cuando se calcula solo con rondas completas (±30,2 mezclándolas todas). Calculando el rango de cada competición solo con las anteriores, 138 de 169 puntuaciones de rondas completas cayeron dentro (81,7 %; el objetivo es el 80 %), con porcentajes parecidos en cada competición (81,8 %, 81,5 % y 81,7 %). De los 10 resultados de una sola ronda, todos del 17-05-2026, solo 2 cayeron dentro. Esta comprobación se repite al cargar cada tirada nueva (`python main.py --ml`).

## 5. Continuidad hacia el MVP final

**Qué se enseña en la presentación del 10 de diciembre.** El prototipo navegable con datos ficticios: ficha en un caso normal y en uno de posible ronda a medias, registro de una tirada con teclado y con diana, hoja de puntuación, consentimiento entre entrenador y arquero, cuadro de eliminatorias y administración. Es el plan B de la demostración y también la referencia de comportamiento de la aplicación real.

**Qué se construye con datos reales.** Aplicación en Streamlit (`app/streamlit_app.py`, `streamlit run app/streamlit_app.py`) sobre `src/services/archer_sheet.py` y `ficha_view.py`: ficha del arquero con rondas previstas y posible ronda a medias, registro de tiradas propias con teclado (`src/services/scoring.py` y `own_sessions.py`) y comparación al terminar con las últimas cinco del mismo formato y distancia, accesos y consentimientos (con aceptación del tutor en menores), notas cortas entrenador-arquero, vista del entrenador con alias, clasificación para jueces, acta en PDF descargable y administración. Las cuentas se guardan con contraseña con hash (PBKDF2) y la primera ejecución crea la cuenta de administración. Se ha probado con un Streamlit simulado en las pruebas automáticas; falta recorrerla en un servidor Streamlit real.

**Orden de las flechas.** En la lista de tandas y en la hoja de puntuación, las flechas de cada tanda se muestran de mayor a menor (la X antes que el 10, el fallo al final), como se apuntan en una hoja de papel. Es solo la forma de mostrarlas: se guardan en el orden en que se anotaron, de modo que «deshacer» sigue quitando la última flecha anotada y los totales no cambian.

**Registro de tiradas en Streamlit.** Se anota con teclas (botones que se ajustan al ancho del móvil, uno por valor posible de la diana elegida) o tocando la diana. La diana táctil es un componente propio (`src/ui/target_frontend/`) que carga el mismo `target.js` que el prototipo, de modo que la puntuación es idéntica; una prueba comprueba que los dos archivos son iguales. Se aplica la regla de la doble flecha del triple vertical y Vegas, la tanda extra tras la parte oficial, deshacer flecha a flecha y la hoja de puntuación por series. Las flechas de cada tanda se muestran de mayor a menor con el color de su zona.

**Aspecto y navegación de Streamlit.** Usa la paleta del prototipo (verde `#1f5f4a`, fondo gris claro, tarjetas con borde) mediante `.streamlit/config.toml` y un bloque de CSS. En lugar de una fila de pestañas, que en el móvil no cabe, la navegación es un menú lateral que se pliega detrás del botón ≡. Hay una guía para desplegarla con un enlace (`docs/desplegar_streamlit.md`) y un modo demostración con datos y cuentas ficticias. Este estilo no se ha podido ver en un servidor real desde el entorno de desarrollo: queda por revisar en el móvil.

**Qué es solo del prototipo.**

- Los datos viven en memoria: al recargar la página vuelven al punto de partida («Reiniciar demo» hace lo mismo).
- Las cuentas y la contraseña `1234` son de prueba; las cuentas reales con contraseña con hash existen solo en la aplicación Streamlit.
- El anotar sin conexión, el cuadro de eliminatorias y el registro de tandas de los jueces solo están en el prototipo. La aplicación Streamlit registra tiradas con teclas o tocando la diana, muestra la hoja de puntuación por series y las compara con las anteriores, pero necesita conexión.
- La carga de PDF y la ejecución del proceso están simuladas; el proceso real es `python main.py`.
- El botón «Rellenar con datos de ejemplo» del registro existe solo para acortar la demostración.

**Criterios del prototipo que conviene confirmar.** La colocación de cabezas de serie sigue el esquema estándar de la WA (1-N, 2 en la mitad opuesta) y debe contrastarse con el reglamento; «Golds» cuenta los 9 y 10 en 70 m y los 10 y X en 18 m; la puntuación de un impacto resta el radio de la flecha, de modo que una flecha que toca la línea vale la zona mayor.

**Qué queda como mejora futura** (detalle y descartes en `docs/trabajo_futuro.md`). Arquero que rellena y exporta hojas en la app real, impactos en la app real, acta guardada (la exportación a PDF ya existe), derecho de supresión desde la pantalla, equipos, calendario de competiciones y asistente normativo como página de la aplicación. El asistente del reglamento de World Archery ya está incorporado como módulo (`src/assistant/`), con detección automática de cada libro; falta confirmar que arranca con la base indexada.

**Tecnología.** Se propone **Streamlit** para el MVP, con el mockup en HTML como ya está hecho. Razones:

- Se usó en el módulo de IA y el prototipo del asistente normativo ya está en Streamlit.
- Lee directamente la base SQLite y las funciones de `src/`, sin una capa de API.
- Tiene páginas múltiples; el acceso con usuario se resolvió con una tabla de cuentas propia (`src/security/accounts.py`), sin proveedor externo.

Límites que se asumen: Streamlit no trae roles ni consentimientos, que se guardan en tablas propias de SQLite (`data/private/access.db`: cuentas, consentimientos, códigos de arquero, notas y registro de auditoría). Django sí ofrece usuarios, grupos, permisos y panel de administración, y sería la opción si el producto se publica con login y roles reales. Para evitar quedar atado a Streamlit, la lógica (fusionar arqueros, alias, carga de PDF, supresión) vive en `src/` y la pantalla solo la llama.

**Administración.** Para el MVP, acceso solo local con contraseña guardada como hash fuera del repositorio, una sola administradora y cada acción registrada (quién, qué y cuándo) en una tabla de auditoría. No es adecuado para publicarlo en internet.

**Privacidad de la administradora.** Es el único perfil que necesita ver nombres reales: para decidir si dos fichas son la misma persona y para comprobar que una hoja se ha leído bien. Se resuelve con tres medidas, no con una promesa:
1. *Mínimo necesario.* Los nombres reales solo aparecen en las pantallas de revisión (duplicados, carga de PDF, avisos de lectura). El resto de la aplicación, los informes y las gráficas usan el código de arquero. Los datos reales no salen del equipo de la administradora (carpeta `data/`, fuera del repositorio).
2. *Trazabilidad.* Cada fusión, borrado o consulta de revisión queda en el registro de auditoría (quién, qué y cuándo); la administradora también queda sujeta a control.
3. *Compromiso y sustitución.* La administradora usa los datos solo para la finalidad del servicio (federaciones y competiciones ya publican esos resultados) y firma un compromiso de confidencialidad. Si otra persona ocupa el puesto, se crea una cuenta nueva con el mismo registro; no se comparte la contraseña.

Queda fuera del MVP, y se declara como límite, un acceso con doble comprobación y la separación entre quien sube los PDF y quien aprueba las fusiones. Esta redacción no sustituye una evaluación jurídica del tratamiento (RGPD), que haría falta antes de abrir el producto a otros usuarios.

**Cómo conecta con las entregas anteriores.** La interfaz lee `gold_results`, `gold_target_performance` y `gold_archer_clubs` de la entrega 2 y la puntuación esperada del experimento de la entrega 3, que sigue usando la media de las tiradas anteriores porque ningún modelo de Machine Learning la mejoró.

**Ciclo del modelo.** La ficha usa el modelo registrado como `champion` (`models/score_forecaster/`), que se entrena, se
promueve y se vigila con comandos propios (`docs/modelo_y_reentrenamiento.md`); la autoevaluación con la rúbrica de madurez
MLOps está en `docs/rubrica_madurez.md`.

**Pendiente y no resuelto.**

- El frontal real (Streamlit) está implementado pero solo probado con un Streamlit simulado; faltan el anotar sin conexión, las eliminatorias y el registro de tandas de los jueces, que solo están en el prototipo.
- Seis competiciones no traen fecha en el PDF y se cargan sin ella hasta rellenarlas.
- La Federación Cántabra solo permite el uso personal de sus resultados y exige autorización escrita para distribuirlos o enlazarlos: publicar la aplicación con esos datos requiere pedirla.
- Los datos reales no se muestran en el mockup ni se publican; el sistema solo muestra nombres seudonimizados.
- Las tablas derivadas no se publican. El análisis de reidentificación (k-anonimato) está en `notebooks/06_privacidad_y_acceso.ipynb`: con los datos reales (254 arqueros en 93 grupos) hay 60 grupos de un solo arquero y el 52 % de los arqueros está en grupos de menos de 5, así que no hay un mecanismo de protección adicional y los datos reales siguen sin publicarse.

## Eliminatorias en Streamlit

La pantalla «Eliminatorias» del perfil juez usa la misma lógica que el prototipo (`src/services/bracket.py`, con las mismas pruebas que `bracket.js`): cabezas de serie de la WA, byes solo en la primera ronda, bronce, marcador por sets (recurvo y desnudo) o acumulado (compuesto), desempate con flecha y «más cerca del centro», y no presentados que recolocan el cuadro y descartan los marcadores de rivales cambiados. Diferencias con el HTML: en sets se elige el resultado de cada tanda (2-0, 1-1, 0-2) en un solo desplegable, así que no hay combinaciones inválidas; la base de Streamlit no guarda dieces ni X, de modo que los empates exactos se resuelven con la flecha de desempate; los equipos se forman con la clasificación de la base (tres mejores del club, o mejor hombre y mejor mujer en el mixto) y los marcadores viven solo en la sesión abierta.

## Registro de la competición en Streamlit

La pantalla «Registro de la competición» del juez recoge las horas de inicio de rondas, los entrenamientos oficiales, las entradas a tanda (con la regla de turnos AB y CD: la serie 1 empieza por AB y la 2 por CD, y la siguiente entrada se propone sola) y la suspensión con su reanudación (`src/services/judge_log.py`, con pruebas). Alimenta el campo «Horarios» del acta, que se vuelve a generar si cambia el registro y se puede corregir a mano. Como en el HTML, las entradas a tanda no van al acta. Diferencia: el registro vive en la sesión abierta y no se guarda en la base; las rondas son siempre «Ronda 1» y «Ronda 2».

## Subir competición y archivos subidos en Streamlit

El arquero puede enviar el PDF de una competición que no está en su ficha (tipo, comunidad, nombre y archivo) y ve el estado de sus envíos; puede retirar los pendientes. La administración los revisa por excepción en «Archivos subidos»: los que pasan los controles quedan provisionales y se aprueban de una vez, y solo se miran los que fallan (con descarga del PDF, «Aprobar igualmente» y «Rechazar»). Los controles son los que se pueden hacer sin leer el contenido: que sea un PDF, que pese menos de 10 MB y que no esté duplicado. La suma de rondas y el máximo posible por fila, que sí hace el HTML sobre datos de ejemplo, necesitarían leer el PDF, y eso sigue siendo el proceso de carga. El PDF se guarda en la tabla `uploads` de la base privada (`data/private/access.db`), nunca en el repositorio, y se borra con el derecho de supresión del arquero.

## Acta en Streamlit

La «Acta final» del HTML es la vista para imprimir; en Streamlit esa función es el PDF que genera «Acta». Se han añadido los campos que faltaban para igualar al HTML: terreno (aire libre), amonestaciones, arco adaptado, campo y 3D, otros comentarios y cargos de los jueces con lista.

## Duplicados, carga de PDF y alias de club en Streamlit

En el HTML estas tres pantallas eran maquetas con datos de ejemplo. En Streamlit se conectan a lo que ya existe en el proyecto:

- **Duplicados:** lista la hoja `possible_duplicates` del registro privado. «Fusionar» llama a `merge_archers` y «Son distintos» a la nueva `dismiss_duplicate` (quita el par sin unir nada; los pares solo se detectan al crear una ficha nueva, así que no reaparecen). Por defecto solo se ven identificadores y motivo; los nombres se muestran con una casilla. Tras fusionar hay que regenerar Silver y Gold.
- **Carga de PDF:** guarda los PDF subidos en `data/raw/` (solo si son PDF, con nombre limpio y sin pisar los existentes) y ejecuta `main.py` con su salida en pantalla. En la demostración no hace nada.
- **Alias de club:** muestra y edita `reference/club_aliases.xlsx` (nombre oficial y estado), añade alias nuevos (la clave se calcula con la misma normalización que el proceso, así que mayúsculas, acentos y puntos no crean duplicados) y quita filas; si el club vuelve a salir en un PDF, el proceso lo propone otra vez.

Cada acción queda en el registro de cambios. Los tests de `tests/test_admin_tools.py` cubren las tres.

## Cronómetro y asistente del reglamento en Streamlit

- **Cronómetro:** la misma pantalla que el prototipo (preparación, tiro, últimos 30 s, fin de tanda con tres pitidos, pausa, repetir, saltar la preparación, tandas completadas y cronómetro libre con vueltas), como una página HTML autónoma incrustada (`src/ui/timer_frontend/timer.html`). El reloj corre en el navegador, porque Streamlit no puede contar décimas ni dar pitidos; no se guarda nada en el servidor. Está probado con Chromium adelantando el reloj (`tests/test_timer_component.py`).
- **Asistente del reglamento:** `src/assistant/chat_app.py` pasa a tener una función `main(embedded=True)` y es una pestaña más para arquero, entrenador y juez. Solo se activa si hay clave `GEMINI_API_KEY`, libros indexados (`tools/index_rulebooks.py`) y las librerías del asistente; si falta algo, la pestaña explica qué. Las preguntas se envían a Google (Gemini), y la pantalla lo avisa. No se ha probado con la clave real en este entorno.

## Registro sin conexión (PWA)

Respuesta al comentario del profesor sobre llevar el registro sin conexión a la aplicación. Streamlit necesita servidor, así que la parte sin conexión se hace con la versión HTML convertida en aplicación web instalable: `manifest.webmanifest` e iconos propios, un `service worker` (`sw.js`) que guarda los archivos en el dispositivo y un aviso «Sin conexión». Las tiradas propias se guardan en el dispositivo (`localStorage`, clave `apa-mis-tiradas-v1`) sin la caducidad de 30 minutos de la demostración, se exportan a JSON y se importan en Streamlit (`own_sessions.import_json`, que valida formato, diana y flechas y salta las repetidas). Pruebas: `tests/test_pwa.py` (Chromium sin red: recarga offline, tirada guardada, demostración caducada y exportación) y `tests/test_own_sessions.py`. Limitaciones y pasos de instalación en `docs/desplegar_streamlit.md`.
