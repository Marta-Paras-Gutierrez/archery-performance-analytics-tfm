# Trabajo futuro: lo que falta y lo que se haría

Recoge lo que no ha dado tiempo a hacer y lo que se haría si el proyecto siguiera. Está ordenado por valor para el usuario y por esfuerzo. Lo que se ha descartado, con su motivo, está al final.

## Estado de partida

| Parte | Estado |
|---|---|
| Datos (lectores, calidad, seudónimos, duplicados, alias de club) | Hecho y probado |
| Modelo (validación hacia delante, estadística, registro, vigilancia) | Hecho y probado |
| Acceso con consentimiento (código privado, caducidad, registro de cambios) | Hecho en código, probado; sin pantalla definitiva |
| Frontal | Prototipo HTML/JS completo con datos ficticios (plan B) y aplicación Streamlit con cuentas, ficha, acceso con consentimiento (menores con tutor), entrenador con alias y avisos, clasificación del juez y acta en PDF. Todas las pantallas del prototipo están también en Streamlit (registro de tiradas, eliminatorias, registro de la competición, subidas, administración, cronómetro y asistente); el registro sin conexión funciona como PWA. Quedan la sincronización automática y campo/3D fuera de línea |
| Asistente del reglamento | Integrado; falta confirmar su arranque con la base indexada y convertirlo en página |

## Siguiente paso: aplicación funcional

1. **Aplicación en Streamlit conectada a los datos reales:** ficha del arquero con los selectores de competición y rondas previstas, orden elegible y P.B. marcado.
2. **Una sola cuenta con varias vistas** (arquero, entrenador, juez): selector «Ver como» con los perfiles que tenga la cuenta, que concede la administradora. Un límite configurable de arqueros por entrenador.
3. **Acceso:** el arquero ve y gestiona las solicitudes de sus entrenadores (aceptar, denegar, retirar, renovar). Cuentas con contraseña cifrada; en la demostración, usuarios de prueba.
4. **Administración:** cargar PDF y ejecutar el proceso, duplicados, avisos de calidad y registro de cambios.

## Mejoras con valor para el arquero

El prototipo HTML ya muestra casi todo lo siguiente con datos ficticios; lo pendiente es llevarlo a la aplicación real con datos guardados.

- **Registrar tiradas propias** (entrenamiento o competición): teclado de puntuaciones con los colores de la diana y siempre con el número, tandas de las que se quiera (en un entrenamiento se pueden añadir más tandas que las de la competición), y listado de otros días con el **P.B.** marcado.
- **Hoja de puntuación en PDF con formato de tablilla** (filas de 12 flechas en dos tandas de 6, total de tanda, aciertos, dieces, docena y acumulado), con los colores de cada zona y su número.
- **Impactos sobre la diana, sin consejos:** tocar la diana para anotar dónde ha caído cada flecha (la puntuación se calcula sola) y mostrar de forma descriptiva dónde caen y cuánto se dispersan. Requiere las caras y sus medidas; los animales del 3D llevan zonas distintas y quedan para después.
- **Subida de archivos de competición por el propio arquero** con revisión por excepción: controles automáticos (sumas, máximo, duplicados); los que los pasan quedan como provisionales y solo afectan al promedio de quien los sube hasta que la administradora los apruebe de una vez; solo se miran los que fallan.

## Mejoras para el juez

También están en el prototipo, sin guardar nada. Pendiente: contrastar la colocación de cabezas de serie con el reglamento y guardar marcadores y registro de la competición.

- **Cuadro de eliminatorias** a partir de la clasificación, con la colocación de cabezas de serie de la normativa, marcadores por partido, avance automático del ganador, desempate y partido por el bronce.
- **No presentados:** se quitan del cuadro y los demás se recolocan.
- **Registro de la competición:** horas de inicio de cada ronda, rondas de entrenamiento oficial y suspensión con su motivo.
- **Acta como formulario:** hace falta el formato que se use.

## Mejoras para el entrenador

- Una ventana por cada arquero con acceso (cada uno con su consentimiento).
- **Notas cortas** dentro de la ficha del arquero («practica esto esta semana»), en lugar de un chat libre.
- Contenido del curso de entrenadores si se consiguen los libros.

## Modelo y datos

- Candidatos adicionales de Machine Learning (perceptrón multicapa) con la misma validación hacia delante.
- Modelos para sala, campo y 3D cuando haya más competiciones de cada una.
- Lector de eliminatorias y equipos (ya se reconocen, sin lector).
- Fechas de las competiciones que no las traen en el PDF.
- Evaluación del asistente del reglamento con preguntas reales (acierto del artículo recuperado).

## Calidad y operación

- Docker y su publicación; alertas automáticas de deriva; las ejecuciones de la integración continua en GitHub.
- LLMOps del asistente: trazas, evaluación con umbral, control de coste.
- Puesta en producción: ver `despliegue_y_costes.md`, incluido el permiso de la Federación.

## Descartado o no recomendado

| Idea | Motivo |
|---|---|
| Consejos automáticos de ajuste del visor o de la técnica a partir de los impactos | No hay coordenadas de impacto en los datos actuales, y recomendar ajustes de material o técnica sin validarlos con un entrenador puede ser perjudicial. Solo estadística descriptiva. |
| Chat libre entrenador-arquero | No se puede limitar a un tema, exige moderación y un servidor, y hay arqueros menores de edad. Mejor notas cortas. |
| Adjuntar automáticamente archivos de competición sin revisión | Entrarían datos erróneos o repetidos. Se sustituye por la revisión por excepción. |
| Descarga automática desde las federaciones | Su aviso legal solo permite el uso personal y exige autorización escrita. |
| React con API propia | Más trabajo que valor para el alcance actual. |

## Acta de la competición

El prototipo ya tiene el acta como formulario (pestaña «Acta» del juez) con todos los apartados del modelo (`docs/referencias/Modelo_Informe_Acta_Liga_Aire_Libre_y_Sala.docx`). Los horarios, los arqueros retirados y la participación por categoría y sexo se rellenan desde el registro y la clasificación.

- **Pendiente en la app real:** guardar el borrador (hoy solo vive en el navegador) y exportar a Word rellenando el propio modelo con `python-docx`, para conservar el formato. Ahora se imprime o se guarda como PDF desde el navegador.
- **Datos personales:** nombres de jueces, licencias y atletas sancionados no entran en el repositorio; solo se versiona el modelo vacío.

## Novedades del prototipo (diciembre)

- **Cronómetro de tanda** (preparación 0/10/20/30 s, tiro 40 s a 4 min, pitidos 2-1-3, aviso de los últimos 30 s, contador de tandas y cronómetro libre).
- **Avisos del entrenador:** notas cortas de un solo sentido; el arquero las ve con un contador de no leídas.
- **Asistente del reglamento** en arquero, entrenador y juez (maqueta con la estructura Libro · Capítulo · Artículo; sin texto de normas inventado).
- **Cupo del entrenador:** 10 arqueros. La caducidad del acceso (12 meses) se mantiene.
- **Catálogo de dianas** por datos (`target.js`): 122, 80, 60, 40 y 20 cm, triple vertical, Vegas y 40 cm de 5 zonas. Se amplía añadiendo una línea.
- **Admin:** vista previa de cada archivo y comunidad autónoma de origen.
- **Acta:** instalación (sala, aire libre con terreno, campo o 3D bosque, en línea e indoor), vocal, categorías de juez, participación editable, línea de eliminatorias opcional, cabecera, pie con página y títulos con franja azul al imprimir.
- **Demo con dos pestañas:** los cambios de consentimiento y avisos se sincronizan por `localStorage` (solo en el mismo navegador).

### Pendiente
- **Rango de la puntuación esperada:** ±28,3 por ronda es empírico (cobertura 81,7 %, objetivo 80 %). Reducirlo a una tanda haría que fallara mucho más; hace falta el dato real y recalcular.
- **Dianas Worcester, de campo (WA Field, NFAA Field, Hunter) y 60/80 cm completas:** no están; hay que confirmar la geometría con el reglamento. La NFAA de 5 manchas y las dianas 3D ya están (ver «Eliminatorias de equipos, NFAA y 3D»).
- **Cuadro:** confirmar el orden de siembra WA y la geometría de la diana de 80 cm reducida.

### Acta: aspecto del modelo, frases habituales y firma

- La vista final reproduce el modelo de la liga (cabecera con escudo en cada página, franjas azules, cuadrícula de evaluación con casillas, lista de comprobaciones a dos columnas, pie con número de página). `docs/mockup/acta_ejemplo_datos_ficticios.pdf` es una salida de prueba con datos inventados.
- **Frases habituales:** al elegir «Sala» se rellenan los campos vacíos con las frases de un acta de ejemplo (sin nombres ni sedes) y se pueden cambiar; «Guardar las respuestas actuales» las convierte en las frases propias para la próxima competición. Solo hay frases de sala; para aire libre y bosque se parte de la primera acta guardada.
- **Firma:** se carga una imagen (PNG o JPG, máximo 500 KB) que se imprime junto al nombre. No es una firma electrónica con certificado: eso (por ejemplo AutoFirma sobre el PDF) queda como trabajo futuro.
- **Escudo:** ya no está en el repositorio. Se inserta como imagen al generar el acta (HTML y Streamlit) y, sin imagen, el acta sale sin escudo. Usarlo en una versión pública exige permiso de la RFETA.
- **Datos personales:** nombres, licencias y firmas no se versionan.

### Subir competición (arquero)

El arquero sube el PDF con el listado de resultados de una competición (como los de la liga: posición, licencia, atleta, club, series, total, 10 y 9) y elige el tipo (sala, aire libre, campo o 3D), la comunidad autónoma y el nombre. No escribe puntuaciones ni número de series: eso lo lee el proceso de carga. Llega a Administración con vista previa; en el prototipo la lectura del PDF es simulada y no se muestran filas. En la aplicación real las filas pasan los controles (suma de series, máximo posible) y los PDF no se publican.

**Tipo de competición en el registro:** el selector es Sala, Aire libre, Campo, 3D o Entrenamiento (antes «WA 18» y «WA 70»). Sala (60 flechas) y aire libre (72) tienen parte oficial y cuentan para el P.B.; campo, 3D y entrenamiento son libres porque falta definir su estructura de flechas y puntuación.

### Distancias y dianas especiales

- **Distancia:** el registro de tirada tiene selector de distancia (tiradas: 12, 18, 22, 30, 40, 50, 60 y 70 m; entrenamiento y especiales: 5, 10 y 90 m) y la distancia queda en la hoja y en el listado. No condiciona la puntuación: lo hace la diana. Las distancias y dianas de cada categoría están en la tabla de la RFETA; la lista se edita en `data.js` (`DISTANCES`).
- **Pendiente:** negras de campo (WA Field, NFAA Field, Hunter), Worcester y 60/80 cm completas (la NFAA de 5 manchas ya está). Falta confirmar con el reglamento su geometría y puntuación antes de añadirlas al catálogo (`target.js`, una línea por diana).

## Novedades de la demo (5 dic 2026)

- La ficha del arquero titula la evolución como «Evolución de la liga de sala / aire libre / campo / 3D» según la modalidad.
- Una competición tiene como máximo 2 rondas (selector 1–2).
- Cronómetro: «Repetir tanda» reinicia a mitad de tiempo; el cronómetro libre muestra una tabla Vuelta / Parcial / Total.
- Acta: tipos «3D bosque», «3D en línea» y «3D indoor» en lugar de «bosque».
- Enfrentamientos de jueces: marcador por tandas con suma (sets en recurvo, acumulado en compuesto).
- Dianas negras de campo (80, 60, 40 y 20 cm, valores 6 a 1, sin X, M fuera de la diana). **Pendiente de confirmar:** colores (centro 6 y 5 en amarillo, resto negro) y que en campo y 3D se anoten así las flechas.
- Sigue pendiente: Worcester y 60/80 cm completas (faltan medidas y puntuación). La NFAA de 5 manchas se añadió después.

## Novedades de la demo (5 dic 2026, segunda tanda)

- Hoja de puntuación por series (como la de la competición): una fila por tanda, con tanda, acumulado propio de cada serie, X y 10; debajo, total, fallos (M) y media por flecha.
- La gráfica de evolución es interactiva: al tocar un punto cambia la competición mostrada en toda la ficha.
- Eliminatorias: en los formatos por sets cada tanda se elige con un desplegable 0/1/2 (el rival se completa solo); el compuesto sigue siendo acumulado. El desempate pide la flecha y, si coincide, quién está más cerca.
- Entrenador: alias por alumno (o el nombre, si el arquero lo comparte al aceptar); sin aviso de chat.
- Menores: el acceso del entrenador necesita la aceptación del arquero y la de su padre, madre o tutor. En la demo la del tutor se simula con un botón; en la app real el tutor tendría su propia cuenta vinculada al menor (pendiente).
- Jueces: registro de entradas a tanda con ronda, tanda, turno (AB, CD o sin letra) y hora; no va al acta. El orden de turnos se alterna entre rondas.
- Acta: «Sala» en lugar de «Sala (pabellón)».
- **3D (hecho en parte, ver «Eliminatorias de equipos, NFAA y 3D»):** los 4 grupos de tamaño y la puntuación por zona están; falta dibujar los animales y anotar por posición. Referencias de dianas: crantarget3d.com, granarco.com, cerraarchery.com, moitoarchery.com.

## Novedades de la demo (5 dic 2026, tercera tanda)

- Dianas de color: sala y aire libre ofrecen 122, 80, 60, 40 completa y 40 de 5 zonas; triple vertical y Vegas solo en sala.
- Eliminatorias: desplegables más anchos; en compuesto cada tanda de 3 flechas admite como máximo 30 (150 en el acumulado) y la flecha de desempate, 10, con aviso si se pasa.
- Registro de jueces: entradas por serie (no por ronda) con «tandas por serie» (6 o 10); al acabar la serie 1 se pasa a la 2, y el orden de turnos se alterna (serie 1: AB y CD; serie 2: CD y AB).

## Demo con datos reales seudonimizados

`python tools/export_demo_data.py` lee `data/archery.db` (tablas Gold) y escribe `docs/mockup/prototipo/datos_reales.js`, que está en `.gitignore`. Si el archivo existe, la demo usa esas competiciones y esos arqueros (solo `archer_id`, club y resultados; sin nombres); si no, usa los datos ficticios. Las competiciones sin fecha en la base no se incluyen. Las cuentas de prueba se asignan a arqueros reales con más aire libre; las vistas de juez, las tiradas de ejemplo y los cuadros siguen siendo ficticios.

## Aplicación Streamlit: qué hay y qué falta

- **Hay:** cuentas con contraseña cifrada y «Ver como», ficha del arquero (competición, rondas previstas, puntuación esperada con rango, evolución con selector de periodo, entrenamientos propios y escala por rondas en `src/services/ficha_chart.py`), «Mis tiradas» (orden, filtro, P.B., comparación por periodos, hoja de puntuación y descripción de impactos) y «Registrar tirada» (sala, aire libre, NFAA y entrenamiento libre; anotación por teclado tanda a tanda; guardado privado; comparación al terminar con las últimas cinco del mismo formato y distancia, por media por flecha, con récord personal y aviso de poca fiabilidad), «Mi acceso» (código, aceptar, retirar, renovar), menores con autorización del tutor registrada por la administración, cupo y alias del entrenador, avisos cortos, clasificación del juez, «Registro de la competición» (`src/services/judge_log.py`), «Subir competición» y «Archivos subidos» (`src/services/uploads.py`), «Duplicados», «Carga de PDF» y «Alias de club» (`src/services/admin_tools.py`), «Cronómetro» (`src/ui/timer_frontend/timer.html`), «Asistente del reglamento» como pestaña, «Eliminatorias» (cuadro individual, por equipos y mixto; `src/services/bracket.py`, port de `bracket.js` con las mismas pruebas), acta en PDF y administración (cuentas, tutores, registro de cambios).
- **Señalado por el profesor (13-12-2026): registro sin conexión.** Hecho como PWA de la versión HTML (instalable, funciona sin cobertura, tiradas guardadas en el dispositivo sin caducidad, exportación a JSON e importación en Streamlit; ver `docs/desplegar_streamlit.md`). Falta la sincronización automática con la cuenta (hoy es manual), probarlo en varios móviles y navegadores, y llevar a la PWA las dianas de campo y 3D.
- **Falta:** en Streamlit, anotar sin conexión (Streamlit necesita servidor; se resuelve con la PWA de la versión HTML), las dianas de campo y 3D, lectura automática de los PDF subidos por los arqueros (hoy solo se comprueba que sean PDF y que no estén duplicados), cuenta propia para el tutor, ocultar grupos pequeños en tablas agregadas y cifrar la base privada si se despliega en un servidor.
- **Por comprobar en tu equipo:** las pantallas se probaron con un Streamlit simulado (que no dibuja), no con el servidor real; hay que abrirlas y recorrerlas una vez.
- **Evaluación del asistente:** `python tools/evaluate_assistant.py` mide acierto@k y MRR cuando haya preguntas de prueba reales en `data/reference/assistant_eval.xlsx`.

## Eliminatorias de equipos, NFAA y 3D (prototipo HTML)

- **Equipos y equipos mixtos:** el cuadro de eliminatorias tiene un selector «Encuentro» (individual, equipo mixto, equipo) y toma el formato de la tabla de la RFETA (`BRACKET_FORMATS` en `data.js`): sala 18 m, recurvo y desnudo, individual 5 sets de 3 flechas, equipo mixto 4 sets de 4 y equipo 4 sets de 6; compuesto individual 5 tandas de 3, mixto 4 tandas de 4 y equipo 5 tandas de 6 (en aire libre, 4 tandas de 6). El máximo por tanda sale de las flechas (30, 40 o 60) y el cuadro avisa si se pasa.
- **Cómo se forman los equipos (datos ficticios):** el equipo suma a los tres mejores arqueros del club en la misma división y sexo; el equipo mixto, al mejor hombre y a la mejor mujer del club en la misma división. Los equipos masculinos y femeninos de la demo están escritos a mano en `JUDGE_TEAMS`.
- **Desempate:** una flecha por componente (1 en individual, 2 en mixto, 3 en equipo). Es lo que recuerdo del reglamento de la WA y está sin contrastar con el libro; confirmarlo antes de usarlo.
- **Sets por equipo:** con 4 tandas gana quien llega a 5 puntos de set; 4-4 va a desempate (con 5 tandas, 6 y 5-5).
- **Notas de la tabla:** los «(1)» y «(2)» de la columna de la cara de la diana son notas al pie de la tabla original; no se han trasladado y la imagen recibida tenía una columna más cortada a la derecha.
- **Fuera de la aplicación Streamlit:** las eliminatorias siguen solo en el prototipo.
- **NFAA 5 manchas (sala):** hoja de 17 × 17 pulgadas con cinco manchas de 16 cm (cuatro en las esquinas y una en el centro); blanco central 5, azul 4 (las dos franjas azules valen igual) y fuera 0. Tirada de 12 tandas de 5 flechas (60 flechas, máximo 300): cuenta para el P.B. y se bloquea el teclado al completarla. Orden libre: se puede tirar a las cinco manchas en el orden que se quiera y poner varias flechas en la misma, con un máximo de 5 por tanda (la regla de la doble flecha del triple vertical no se aplica). El aro interior vale 5 y se anota como `5X`, para contarlo aparte como desempate; si la flecha toca una línea vale la zona mayor. **Provisional:** el círculo blanco mide la mitad del azul (8 cm) y el aro X 4 cm hasta confirmar las medidas. **Pendiente:** en torneos profesionales de la NFAA la X puede contar 6 puntos o ser solo un punto extra de desempate según la ronda; no se ha implementado esa variante.
- **3D:** formato «3D» con los cuatro grupos por tamaño de la zona vital (I más de 13 cm, II de 11 a 12,9, III de 7 a 10,9, IV de 2 a 6,9) y teclado por zona (11 centro exacto, 10 círculo interior de la zona vital, 8 zona vital, 5 cuerpo, M). El animal no se dibuja, no hay modo diana y la tanda es de 1 o 2 flechas. Pendiente: dibujar animales y anotar por posición.

## Calendario, entrenamientos en la gráfica y comparación por periodos (prototipo HTML)

- **Clasificación de jueces:** las puntuaciones de cada grupo de la demo son ahora claramente distintas (recurvo mujer en torno a 470-530, compuesto hombre en torno a 570-590) para que se note el cambio al elegir el grupo. Son datos ficticios.
- **Gráfica de evolución:** tiene un selector de periodo (toda la temporada, últimos 6 meses o últimos 3 meses, contados hacia atrás desde la última competición de esa modalidad) y, solo en la ficha propia, la opción de mostrar los entrenamientos junto con las tiradas (activada por defecto; si no salen, comprobar que el selector «Mis entrenamientos» no está en «No mostrarlos» y que existen entrenamientos de ese formato). Los entrenamientos se normalizan a una ronda (media por flecha de la parte oficial × 36 flechas en aire libre con el formato de 70 m, × 30 en sala con el de 18 m, que es media tirada igual que en aire libre) para poder compararlos con una competición. En campo y 3D no se muestran porque no hay una ronda equivalente. Un entrenador no ve los entrenamientos.
- **Comparación por periodos:** en «Mis tiradas», media por flecha de la parte oficial en periodos de 15 o de 30 días hacia atrás desde la última tirada del formato elegido, con el cambio frente al periodo anterior. Solo compara tiradas del mismo formato y avisa cuando hay menos de dos tiradas en alguno de los periodos.
- **Calendario:** pestaña con las competiciones pasadas y las próximas, su sede con un enlace de búsqueda en Google Maps (no se guarda ninguna dirección real: las sedes de la demo son ficticias), aviso de cambio de sede o de anulación en la propia pestaña y en un número del menú. Las fechas de las próximas son relativas a hoy para que la demo no caduque. Con los datos reales no hay sedes ni calendario futuro.
- **Falta en Streamlit:** nada de esto está en la aplicación Streamlit. Para tener sedes y cambios reales haría falta una tabla de calendario que mantenga la administración y una fuente fiable (la Federación no ofrece una descarga automática).

## Clasificación en directo con anotación por QR (futuro, no se construye para la presentación)

Idea: un organizador sube el listado de inscritos y se genera una clasificación en directo parecida a la de Ianseo; en cada diana, uno de los arqueros anota la hoja de puntuaciones desde el móvil, entrando con un QR, sin necesidad de cuenta.

- **Qué hace falta:** un servidor con base de datos compartida y actualización en directo. El prototipo HTML no sirve (solo guarda en el navegador de cada persona). Streamlit puede refrescar la clasificación, pero para anotar desde muchos móviles a la vez conviene una API sencilla (por ejemplo FastAPI, ya usada en el curso) con un servicio aparte.
- **Roles:** organizador (sube el listado y los grupos, reparte dianas y cierra tandas), anotador por diana (sin cuenta, solo con el QR), juez (valida, corrige y firma) y público (ve la clasificación).
- **Flujo:** 1) subida del listado de inscritos y reparto de dianas y letras (AB, CD); 2) un QR por diana con un código aleatorio de un solo uso y caducidad que abre la hoja de esa diana; 3) el anotador apunta cada tanda y el otro arquero de la diana la confirma; 4) la clasificación se recalcula tras cada tanda; 5) el juez revisa diferencias y cierra; 6) el resultado final se publica o se guarda como una competición más.
- **Privacidad:** la clasificación pública usa el nombre que el organizador ya publica en la competición; el QR no da acceso a nada más que a esa diana y caduca; no se guardan datos del móvil del anotador; los menores no tienen una pantalla distinta, pero el consentimiento para publicar lo gestiona la organización.
- **Riesgos:** sin cobertura en la instalación (hace falta anotar sin conexión y sincronizar), dos personas anotando a la vez, correcciones tras firmar (auditoría de cambios) y QR reenviados fuera de la diana.
- **Fases propuestas:** primero un solo evento con anotación por tanda y clasificación; después confirmación cruzada y auditoría; por último, integración con el cuadro de eliminatorias y con el acta.


## App instalable en el móvil (PWA)
El prototipo se puede añadir a la pantalla de inicio, pero no es una PWA: faltan el manifiesto, los iconos propios (no se usará el escudo de la RFETA sin permiso) y un service worker para uso sin conexión, que exige servir por HTTPS. Pendiente de decidir si compensa frente a una app nativa.

## Vincular una tirada propia con su competición oficial
Una tirada anotada por el arquero en el formato de aire libre o sala es privada y cuenta en la gráfica como entrenamiento; no se registra como competición. La competición entra solo cuando se sube y se aprueba su listado oficial. Falta emparejar ambas (misma fecha, formato y total aproximado) para avisar de que «esta tirada corresponde a la competición X» y no contarla dos veces, o convertirla en el desglose por flechas de esa competición si el arquero lo acepta.

**Rondas desiguales en la previsión:** la ficha ya muestra la puntuación de cada ronda, pero el rango (±28,3) se calculó sobre la media por ronda. Un estudio de cuánto varía la segunda ronda respecto a la primera (el efecto del descanso) permitiría una previsión por ronda; no se ha hecho.

**Temporadas y años anteriores:** el selector de periodo de la ficha tiene «Todas las temporadas» (todos los años de la misma modalidad, sin límite), «Última temporada» y los últimos 6 o 3 meses. Los resultados se guardan con su fecha, así que al empezar otra temporada los anteriores siguen disponibles para comparar. Por ahora la temporada es el año natural de la última competición; la sala va de otoño a primavera y cruza dos años, y su corte exacto no se ha definido. Pendiente: una vista por temporada concreta (2024, 2025, 2026) y la comparación entre dos temporadas.

**Segunda tirada tras la oficial:** hoy, al completar la parte oficial (por ejemplo 72 flechas), lo que se sigue tirando va a una «tanda extra» que no cuenta. Si se tiran otra vez las mismas tandas, se podría ofrecer «guardar como otra tirada de entrenamiento» y repartir las flechas. No está hecho; mientras tanto se registra una sesión nueva.

**Asistente del reglamento:** vive en `src/assistant/` como página aparte de Streamlit (adaptado del proyecto de IA generativa, mismo modelo de embeddings y misma colección `reglamento_wa`). Falta integrarlo como página de la aplicación y ejecutar la evaluación con preguntas propias; ambas cosas necesitan la clave de Gemini y la base indexada.

**Sugerencia del profesor tras la defensa: registrar una ronda desde el móvil, incluso sin cobertura, y compararla al terminar con las últimas del mismo formato y distancia.** La comparación ya existe en Streamlit («Registrar tirada», con la media por flecha de las últimas cinco) y el prototipo HTML ya anota sin servidor. Lo que falta es unir las dos cosas sin conexión: convertir el prototipo en aplicación instalable (PWA con service worker, que exige HTTPS o localhost), guardar las tiradas en el móvil y sincronizarlas con el servidor al recuperar la cobertura, con la misma regla de comparación que `src/services/scoring.py`. Streamlit por sí solo no puede funcionar sin conexión.

## Correcciones tras probar la app en Streamlit (13-12-2026)

- **Sala sin X:** en el formato de sala (18 m) no se ofrece la tecla X y una flecha tocada en el centro de la diana se anota como 10; la pantalla de registro y la hoja de puntuación no muestran X en sala. Las tiradas antiguas con X siguen valiendo 10. En aire libre la X se mantiene. **Pendiente:** aplicar lo mismo en el prototipo HTML y confirmar la regla con el reglamento de sala (el aro interior se usa como desempate en algunas competiciones).
- **Ficha:** la etiqueta de puntuación muestra la puntuación de cada ronda («2 rondas: 224 + 225 · media 224,5»); la gráfica empieza siempre en 0 y llega al máximo posible (300 por ronda en sala, 360 en aire libre; en otras modalidades, el máximo de los datos).
- **Dónde cayeron las flechas:** dibuja los aros de la diana de fondo con ejes iguales (solo dianas de un blanco). Los datos de la demo son ficticios y sin agrupación, por eso parecen aleatorios.
- **Eliminatorias:** cada arquero tiene su fila con las tandas en horizontal y el total a la derecha, como en el prototipo. En recurvo y desnudo (sets) al elegir los puntos de uno el otro se completa solo (2-0, 1-1, 0-2) si está vacío; en compuesto se escribe la puntuación de cada tanda y no hay complemento.
- **Carga de PDF en la demo:** la pantalla se ve con los controles desactivados.
- **Calendario:** cuadrícula mensual (lunes a domingo) con navegación por meses y las competiciones publicadas marcadas en su día, en Streamlit y en el prototipo HTML; debajo siguen las listas de próximas y pasadas con sus avisos. **Pendiente:** festivos nacionales y de la comunidad del arquero (la base no guarda la comunidad: habría que elegirla en el perfil, y los festivos salen de una fuente oficial), que el arquero apunte sus propias tiradas con aviso a la administración y la opción de ver o no las no oficiales.
- **Prototipo HTML:** también sin X en sala (la prueba de humo pasa a 234 comprobaciones); el service worker sube a `apa-v2` para que los móviles descarguen la versión nueva.
