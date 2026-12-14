# Hoja de ruta

Funciones previstas que todavía no están implementadas. Se priorizan después del prototipo
de la ficha del arquero.

## Asistente de normativa (perfil de juez)

Un apartado de la aplicación para hacer preguntas breves y buscar la respuesta **solo** en los
libros de World Archery y en las tablas de edades por distancias (después, documentos de cada
federación).

- Responde en el idioma de la pregunta.
- Primero muestra el **texto literal** encontrado, con su procedencia: libro, capítulo,
  artículo y página (y la versión del libro).
- Después, si se pide, añade una explicación más detallada, claramente separada del texto
  literal para que no se confunda con la norma.
- Si no encuentra la información en esas fuentes, lo dice ("no se ha encontrado") y no
  inventa respuesta.
- Enfoque técnico: dividir los libros en fragmentos con su referencia (libro, artículo,
  página), recuperar los más relevantes para la pregunta y generar la respuesta solo con
  esos fragmentos (recuperación + generación, RAG). Los libros se actualizan sin calendario
  fijo, así que se guardan con versión y fecha.

## Consentimiento y acceso a la ficha de otra persona

Ver `src/security/roles.py`: permiso concedido por el arquero, revocable, renovado
automáticamente mientras sea válido.

## Competiciones repetidas

Si cada arquero sube sus resultados, la misma competición puede llegar varias veces con
archivos de nombre distinto. Detectarla por nombre, fecha y conjunto de puntuaciones, y no
duplicar posiciones.

## Categoría de edad

Deducirla de otras competiciones del mismo arquero cuando falte, teniendo en cuenta que
cambia: los menores pueden subir hasta senior pero no bajar, los veteranos pueden pasar a
senior y los senior no cambian. Tomar la clase de la misma temporada y marcar el valor como
deducido.

## Listados de clubes y arqueros

Cargar el listado de clubes (número de licencia y nombre) y el de arqueros (clase, club y
comunidad autónoma) como tablas de referencia, con el nombre del arquero pasando por el
registro privado (solo `archer_id` en la base de datos).

## Eliminatorias y enfrentamientos

Las eliminatorias aportan información distinta de la clasificación: son enfrentamientos
directos con más presión. Posible uso: comparar el rendimiento del arquero en clasificación y
en eliminatoria para identificar su situación y proponer un apartado de mejora o consejos.

Modo de práctica entre compañeros (opcional, al final): en compuesto, puntuación acumulada;
en el resto, sistema de sets: gana el set quien puntúa más (2 puntos), empate 1, derrota 0.

## Lectores de formatos pendientes

Hechos: sala (tiradas y campeonato), 3D, aire libre de la 1ª tirada (manual) y ligas acumuladas
(solo para validar). Pendientes: equipos y eliminatorias (reconocidos, sin lector). Unificar los
nombres de clase de edad entre fuentes (Cadete, Juvenil, Junior, Novel... frente a U18, U21): solo
se ha unificado la escritura de Sub 15 / U15. Nombres de club: tabla `club_aliases.xlsx`, a revisar.

## Desempates y flecha de desempate

En la clasificación, los empates se resuelven por orden de conteos según la modalidad (sala: 10 y
9; aire libre: X y 10; campo: 6 y 5; 3D: 11 y 10). Si persiste el empate, el puesto se comparte.
Solo para pasar a las eliminatorias la normativa exige una flecha de desempate, que no aparece en
los listados de clasificación y se tratará con las eliminatorias.

## Clubes que cambian de nombre o de arquero

`gold_archer_clubs` guarda los clubes por los que pasa cada arquero y cuál es el actual (el de su
resultado más reciente), y se actualiza con cada clasificación nueva. En la liga de aire libre
aparecen renombrados (p. ej. "CDE ATALANTA ASB" y "CDE ATALANTA ARCHERY SPORT BEZANA"), por lo que
falta una tabla de equivalencias de clubes (alias) apoyada en el listado de clubes con licencia.


## Feedback de la entrega 3 y siguientes pasos del MVP

- Separar las rondas completas de las que pudieron quedar a medias (hecho en `src/ml/range_check.py`:
  rondas previstas de cada competición = las que disputa la mayoría).
- Mostrar el total esperado como puntuación por ronda x rondas previstas antes de competir (hecho en
  `range_check.py`; falta la pantalla).
- Comprobar con cada tirada nueva cuántas puntuaciones caen dentro del rango mostrado: se calcula con
  `python main.py --ml`. Con los datos actuales, 138 de 169 rondas completas (81,7 %).
- Pendiente: protección de tablas derivadas contra reidentificación, ventana de administración,
  asistente normativo (integrar el prototipo del reglamento), ficha ampliada y resto de extras.

## Asistente normativo

Incorporado en `src/assistant/` (libros detectados solos con `books.py`, indexación con
`tools/index_rulebooks.py`, app en `chat_app.py`). La detección da las mismas secciones que la
configuración manual en los 8 libros. Pendiente: probarlo con la clave de la API y la base indexada,
y convertirlo en una página de la aplicación del MVP.

## MLOps

Pruebas automáticas, integración continua, logging, validación estadística y monitorización de la
cobertura del rango: ver `docs/mlops_y_reproducibilidad.md`.
