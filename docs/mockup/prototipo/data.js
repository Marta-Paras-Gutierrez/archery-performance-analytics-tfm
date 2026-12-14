/* Datos ficticios del prototipo. Nada de aquí procede de datos reales:
 * los identificadores son seudónimos de ejemplo y los clubes están inventados. */
"use strict";

const DATA = {
  PASSWORD: "1234",
  PER_ROUND_RANGE: 28.3,        // rango por ronda con rondas completas (src/ml/range_check.py)
  LOW_HISTORY: 2,               // con tantos resultados previos o menos, el rango es poco fiable
  MAX_ARCHERS_PER_COACH: 10,      // el cupo de un cursillo; una familia ya son varios arqueros
  CONSENT_MONTHS: 12,

  /* Usuarios de prueba. "todo" reúne arquero, entrenador, juez y administración en una sola cuenta. */
  USERS: {
    arquera: { name: "Arquera de prueba", profiles: ["archer"], archerId: "DEM-0001" },
    entrenador: { name: "Entrenador de prueba", profiles: ["coach"] },
    menor: { name: "Arquera menor de prueba", profiles: ["archer"], archerId: "DEM-0007" },
    juez: { name: "Juez de prueba", profiles: ["judge"] },
    admin: { name: "Administradora", profiles: ["admin"] },
    todo: { name: "Cuenta con todas las vistas", profiles: ["archer", "coach", "judge", "admin"], archerId: "DEM-0002", demoSelf: true },
  },

  PROFILE_LABELS: { archer: "Arquero", coach: "Entrenador", judge: "Juez", admin: "Administración" },

  /* Competiciones de la ficha. type: outdoor (aire libre), indoor (sala) o 3d. */
  COMPETITIONS: [
    { id: "c1", name: "1ª tirada Liga Aire Libre", date: "2026-03-08", type: "outdoor", planned: 2 },
    { id: "c2", name: "2ª tirada Liga Aire Libre", date: "2026-04-19", type: "outdoor", planned: 2 },
    { id: "c3", name: "3ª tirada Liga Aire Libre", date: "2026-05-03", type: "outdoor", planned: 2 },
    { id: "c4", name: "4ª tirada Liga Aire Libre", date: "2026-05-17", type: "outdoor", planned: 2 },
    { id: "c5", name: "5ª tirada Liga Aire Libre", date: "2026-05-31", type: "outdoor", planned: 2 },
    { id: "c6", name: "Campeonato de Cantabria 2026", date: "2026-07-05", type: "outdoor", planned: 2 },
    { id: "c7", name: "Campeonato 3D (recorrido de 24 dianas)", date: "2026-09-20", type: "3d", planned: 1 },
    { id: "c8", name: "Liga de Sala 1ª tirada", date: "2026-11-15", type: "indoor", planned: 2 },
  ],

  /* Diferencias por diana frente al grupo (3D): 24 valores por arquero. */
  TARGET_DIFFS: [-0.1, 0.1, -1.5, -0.1, 1.4, 0.2, -0.8, 0.0, -1.3, 0.7, -0.9, 1.2,
                 -0.9, 0.8, 0.5, -1.0, 1.1, 1.3, 0.3, 0.3, -1.4, -1.1, 0.1, -1.0],

  /* Arqueros. results: [competición, puntuación de cada ronda disputada, puesto, tamaño del grupo, diferencia con el primero]. */
  ARCHERS: {
    "DEM-0001": { name: "Arquera Ficticia Uno", group: "Recurvo · Senior · Mujer", club: "Club Ficticio de Tiro", code: "7A3F-91C2", shift: 0,
      results: [["c1", [228, 214], 6, 7, 71], ["c2", [233, 243], 5, 7, 54], ["c3", [247, 241], 5, 6, 46], ["c4", [205], 6, 7, 63],
                ["c5", [254, 270], 3, 6, 22], ["c6", [260, 250], 4, 6, 38], ["c7", [181], 4, 9, 33], ["c8", [260, 264], 3, 8, 24]] },
    "DEM-0002": { name: "Arquero Ficticio Dos", group: "Compuesto · Senior · Hombre", club: "Arqueros del Norte", code: "2B6D-0E48", shift: 5,
      results: [["c1", [347, 329], 4, 6, 29], ["c2", [338, 346], 3, 6, 21], ["c3", [343, 355], 2, 6, 12], ["c4", [343, 339], 3, 6, 22],
                ["c5", [345, 359], 2, 6, 9], ["c6", [353, 341], 2, 5, 11], ["c7", [197], 2, 7, 8], ["c8", [284, 290], 2, 5, 6]] },
    "DEM-0003": { name: "Arquero Ficticio Tres", group: "Recurvo · Senior · Hombre", club: "Club Arco Demo", code: "C5D1-4F7A", shift: 11,
      results: [["c5", [209, 201], 7, 7, 92], ["c6", [221, 207], 6, 6, 79]] },
    "DEM-0004": { name: "Arquero Ficticio Cuatro", group: "Recurvo · Senior · Hombre", club: "Club Ficticio de Tiro", code: "9E20-B3C6", shift: 17,
      results: [["c2", [245, 255], 3, 7, 32], ["c3", [250, 244], 3, 6, 33], ["c4", [198], 7, 7, 118], ["c5", [248, 264], 2, 6, 18],
                ["c6", [266, 256], 2, 6, 14], ["c7", [176], 6, 9, 41]] },
    "DEM-0005": { name: "Arquera Ficticia Cinco", group: "Compuesto · Senior · Mujer", club: "Arqueros del Sur", code: "4D8A-1F05", shift: 3,
      results: [["c1", [299, 303], 3, 4, 40], ["c2", [318, 300], 3, 4, 33], ["c3", [312, 320], 2, 4, 20], ["c4", [306, 318], 2, 4, 24]] },
    "DEM-0006": { name: "Arquero Ficticio Seis", group: "Recurvo · Veterano · Hombre", club: "Arqueros del Norte", code: "E9B7-62D0", shift: 8,
      results: [["c1", [230, 226], 2, 3, 15], ["c2", [226, 240], 2, 3, 12], ["c3", [237, 225], 3, 3, 19]] },
    "DEM-0007": { name: "Arquera Ficticia Siete", minor: true, group: "Recurvo · U15 · Mujer", club: "Club Arco Demo", code: "5C1E-A7B3", shift: 14,
      results: [["c5", [187, 193], 2, 3, 35], ["c6", [205, 197], 2, 3, 28]] },
  },

  /* Consentimientos de partida. status: pending, granted, denied, revoked. */
  CONSENTS: [
    { id: 1, archer: "DEM-0003", coach: "entrenador", status: "granted", requested: "2026-06-10", decided: "2026-06-12", expires: "2026-12-20" },
    { id: 2, archer: "DEM-0006", coach: "entrenador", status: "denied", requested: "2026-09-01", decided: "2026-09-02", expires: null },
    { id: 3, archer: "DEM-0001", coach: "entrenadora.ficticia", status: "pending", requested: "2026-11-30", decided: null, expires: null },
    /* Para la demostración con una sola cuenta: "todo" pide acceso a su propio arquero y puede aceptar, denegar, retirar y renovar cambiando de vista. */
    { id: 4, archer: "DEM-0002", coach: "todo", status: "pending", requested: "2026-12-02", decided: null, expires: null },
    /* Arquera menor: necesita la aceptación de ella y la de su padre, madre o tutor. */
    { id: 5, archer: "DEM-0007", coach: "entrenador", status: "pending", requested: "2026-12-03", decided: null, expires: null, archerOk: false, guardian: "pending" },
  ],
  COACH_LABELS: { entrenador: "Entrenador de prueba", todo: "Cuenta con todas las vistas", "entrenadora.ficticia": "Entrenadora ficticia" },

  /* Tiradas propias de ejemplo (se generan con target.js, de forma determinista). */
  SESSIONS: [
    { id: "s1", archer: "DEM-0001", date: "2026-10-14", format: "wa18", sigma: 3.4, seed: 11 },
    { id: "s2", archer: "DEM-0001", date: "2026-11-05", format: "wa18", sigma: 2.9, seed: 12, extraArrows: 6 },
    { id: "s3", archer: "DEM-0001", date: "2026-11-18", format: "wa70", sigma: 15, seed: 21 },
    { id: "s4", archer: "DEM-0001", date: "2026-11-25", format: "free", distance: 18, face: "wa18", perEnd: 3, arrows: 24, sigma: 3.1, seed: 31 },
    { id: "s5", archer: "DEM-0001", date: "2026-11-28", format: "wa18", sigma: 3.0, seed: 41, limit: 30 },
    { id: "s7", archer: "DEM-0001", date: "2026-10-20", format: "wa70", sigma: 17, seed: 61 },
    { id: "s8", archer: "DEM-0001", date: "2026-12-02", format: "wa70", sigma: 14, seed: 62 },
    { id: "s6", archer: "DEM-0002", date: "2026-11-20", format: "wa18", sigma: 2.4, seed: 51 },
  ],

  /* Competición del juez (sala, 18 m). dns: no presentado. */
  JUDGE_COMPETITION: { id: "j1", name: "Liga de Sala 2ª tirada", date: "2026-12-06", install: "sala", rounds: ["Ronda 1", "Ronda 2"] },
  JUDGE_GROUPS: {
    RH: { label: "Recurvo · Senior · Hombre", rows: [
      ["ARQ-0101", "Club Ficticio de Tiro", 571, 24, 9], ["ARQ-0102", "Arqueros del Norte", 566, 22, 8],
      ["ARQ-0103", "Club Arco Demo", 559, 19, 6], ["ARQ-0104", "Arqueros del Sur", 553, 18, 5],
      ["ARQ-0105", "Club Ficticio de Tiro", 548, 15, 4], ["ARQ-0106", "Arqueros del Norte", 541, 14, 3],
      ["ARQ-0107", "Club Arco Demo", 533, 12, 2], ["ARQ-0108", "Arqueros del Sur", 520, 9, 1]] },
    RM: { label: "Recurvo · Senior · Mujer", rows: [
      ["ARQ-0201", "Arqueros del Norte", 528, 17, 5], ["ARQ-0202", "Club Ficticio de Tiro", 521, 14, 4],
      ["ARQ-0203", "Club Arco Demo", 509, 11, 2], ["ARQ-0204", "Club Ficticio de Tiro", 497, 9, 2],
      ["ARQ-0205", "Arqueros del Sur", 486, 6, 1], ["ARQ-0206", "Arqueros del Norte", 471, 4, 0]] },
    CH: { label: "Compuesto · Senior · Hombre", rows: [
      ["ARQ-0301", "Club Arco Demo", 588, 40, 22], ["ARQ-0302", "Arqueros del Norte", 584, 36, 17],
      ["ARQ-0303", "Club Ficticio de Tiro", 584, 36, 17], ["ARQ-0304", "Arqueros del Sur", 579, 31, 12],
      ["ARQ-0305", "Club Arco Demo", 571, 27, 9]] },
    CM: { label: "Compuesto · Senior · Mujer", rows: [
      ["ARQ-0401", "Arqueros del Sur", 562, 24, 9], ["ARQ-0402", "Club Ficticio de Tiro", 555, 21, 7],
      ["ARQ-0403", "Arqueros del Norte", 541, 17, 5]] },
  },
  /* Equipos de la clasificación (datos ficticios): cada equipo suma a sus tres mejores arqueros del club en la misma división y sexo.
   * members: [identificador, puntuación, dieces, equis]. Los equipos mixtos se calculan en app.js con el mejor hombre y la mejor mujer de cada club. */
  JUDGE_TEAMS: {
    RH: [
      { club: "Club Ficticio de Tiro", members: [["ARQ-0101", 571, 24, 9], ["ARQ-0105", 548, 15, 4], ["ARQ-0109", 510, 8, 1]] },
      { club: "Arqueros del Norte", members: [["ARQ-0102", 566, 22, 8], ["ARQ-0106", 541, 14, 3], ["ARQ-0110", 505, 7, 1]] },
      { club: "Club Arco Demo", members: [["ARQ-0103", 559, 19, 6], ["ARQ-0107", 533, 12, 2], ["ARQ-0111", 500, 6, 1]] },
      { club: "Arqueros del Sur", members: [["ARQ-0104", 553, 18, 5], ["ARQ-0108", 520, 9, 1], ["ARQ-0112", 498, 5, 0]] } ],
    RM: [
      { club: "Arqueros del Norte", members: [["ARQ-0201", 528, 17, 5], ["ARQ-0206", 471, 4, 0], ["ARQ-0207", 462, 3, 0]] },
      { club: "Club Ficticio de Tiro", members: [["ARQ-0202", 521, 14, 4], ["ARQ-0204", 497, 9, 2], ["ARQ-0208", 470, 4, 1]] },
      { club: "Club Arco Demo", members: [["ARQ-0203", 509, 11, 2], ["ARQ-0209", 455, 2, 0], ["ARQ-0210", 448, 2, 0]] },
      { club: "Arqueros del Sur", members: [["ARQ-0205", 486, 6, 1], ["ARQ-0211", 452, 2, 0], ["ARQ-0212", 440, 1, 0]] } ],
    CH: [
      { club: "Club Arco Demo", members: [["ARQ-0301", 588, 40, 22], ["ARQ-0305", 571, 27, 9], ["ARQ-0309", 560, 22, 6]] },
      { club: "Arqueros del Norte", members: [["ARQ-0302", 584, 36, 17], ["ARQ-0310", 565, 24, 7], ["ARQ-0311", 555, 20, 5]] },
      { club: "Club Ficticio de Tiro", members: [["ARQ-0303", 584, 36, 17], ["ARQ-0312", 570, 26, 8], ["ARQ-0313", 550, 18, 4]] } ],
    CM: [
      { club: "Arqueros del Sur", members: [["ARQ-0401", 562, 24, 9], ["ARQ-0407", 550, 20, 6], ["ARQ-0408", 540, 17, 5]] },
      { club: "Club Ficticio de Tiro", members: [["ARQ-0402", 555, 21, 7], ["ARQ-0409", 548, 19, 6], ["ARQ-0410", 535, 15, 4]] },
      { club: "Arqueros del Norte", members: [["ARQ-0403", 541, 17, 5], ["ARQ-0411", 530, 14, 3], ["ARQ-0412", 520, 12, 2]] } ],
  },
  /* Formato de los partidos de eliminatoria (tabla de la RFETA). ends: tandas o sets; arrows: flechas por tanda y equipo;
   * tieArrows: flechas del desempate (una por componente: 1 en individual, 3 en equipo, 2 en mixto). face: cara de la diana según la tabla ((1) y (2) son
   * las notas al pie de la tabla original, que no se han trasladado aquí). */
  BRACKET_FORMATS: {
    sala: { distance: "18 m, todas las clases",
      R: { individual: { ends: 5, arrows: 3, tieArrows: 1, face: "40 cm R triple (1)" }, mixed: { ends: 4, arrows: 4, tieArrows: 2, face: "2 × 40 cm R doble (1)" }, team: { ends: 4, arrows: 6, tieArrows: 3, face: "2 × 40 cm R triple (1)" } },
      C: { individual: { ends: 5, arrows: 3, tieArrows: 1, face: "40 cm C triple (1)" }, mixed: { ends: 4, arrows: 4, tieArrows: 2, face: "2 × 40 cm C doble (1)" }, team: { ends: 5, arrows: 6, tieArrows: 3, face: "2 × 40 cm C triple (1)" } },
    },
    aire: { distance: "según clase: 70 m (H/M, U21), 60 m (U18 y 50+), 40 m (U15) en recurvo; 50 m (H/M, U21, U18 y 50+), 40 m (U15) en compuesto",
      R: { individual: { ends: 5, arrows: 3, tieArrows: 1, face: "122 cm" }, mixed: { ends: 4, arrows: 4, tieArrows: 2, face: "122 cm" }, team: { ends: 4, arrows: 6, tieArrows: 3, face: "122 cm" } },
      C: { individual: { ends: 5, arrows: 3, tieArrows: 1, face: "80 cm 6 aros (2)" }, mixed: { ends: 4, arrows: 4, tieArrows: 2, face: "2 × 80 cm 6 aros (2)" }, team: { ends: 4, arrows: 6, tieArrows: 3, face: "2 × 80 cm 6 aros (2)" } },
    },
  },
  /* Sedes de las competiciones pasadas (ficticias) y calendario de próximas competiciones (fechas relativas a hoy para que la demo no caduque).
   * status: ok, venue_changed (sede cambiada) o cancelled (anulada). Los enlaces al mapa se construyen con el texto de la sede. */
  VENUES: {
    c1: ["Campo de tiro ficticio «Las Pruebas»", "Localidad de ejemplo"], c2: ["Campo de tiro ficticio «Las Pruebas»", "Localidad de ejemplo"],
    c3: ["Campo de tiro ficticio «El Mirador»", "Localidad de ejemplo"], c4: ["Campo de tiro ficticio «El Mirador»", "Localidad de ejemplo"],
    c5: ["Campo de tiro ficticio «Las Pruebas»", "Localidad de ejemplo"], c6: ["Campo de tiro ficticio «Las Pruebas»", "Localidad de ejemplo"],
    c7: ["Bosque ficticio de demostración", "Localidad de ejemplo"], c8: ["Pabellón ficticio de demostración", "Localidad de ejemplo"],
  },
  EVENTS_FUTURE: [
    { id: "f1", days: 6, name: "Liga de Sala 3ª tirada", type: "indoor", venue: "Pabellón ficticio de demostración", place: "Localidad de ejemplo", status: "ok" },
    { id: "f2", days: 20, name: "Liga de Sala 4ª tirada", type: "indoor", venue: "Pabellón ficticio «Nuevo»", place: "Localidad de ejemplo", status: "venue_changed", previousVenue: "Pabellón ficticio de demostración", note: "La sede cambia por una incidencia en las instalaciones." },
    { id: "f3", days: 41, name: "Campeonato de Sala (individual)", type: "indoor", venue: "Pabellón ficticio de demostración", place: "Localidad de ejemplo", status: "cancelled", note: "Anulada por la organización; se publicará una nueva fecha." },
    { id: "f4", days: 95, name: "1ª tirada Liga Aire Libre", type: "outdoor", venue: "Campo de tiro ficticio «Las Pruebas»", place: "Localidad de ejemplo", status: "ok" },
  ],

  SUSPENSION_REASONS: ["Meteorología", "Seguridad en la línea de tiro", "Fallo del material de la instalación", "Otro (indicar)"],

  /* Administración. */
  DUPLICATES: [
    { id: "d1", a: "ABC-0012", b: "ABC-0087", reason: "mismo nombre, otro club" },
    { id: "d2", a: "LMN-0031", b: "LMN-0150", reason: "mismo nombre, otra licencia" },
    { id: "d3", a: "XYZ-0044", b: "XYZ-0102", reason: "nombre muy parecido" },
  ],
  CLUB_ALIASES: [
    { alias: "C.A. Ficticio", club: "Club Ficticio de Tiro" },
    { alias: "Arq. del Norte", club: "Arqueros del Norte" },
    { alias: "Club Arco Demo S.L.", club: "Club Arco Demo" },
  ],
  /* Archivos de competición subidos por arqueros. rows: [arquero, puntuación de cada ronda, total]. region: comunidad autónoma. */
  UPLOADS: [
    { id: "u1", by: "DEM-0004", file: "liga_aire_libre_6.pdf", region: "Cantabria", competition: "6ª tirada Liga Aire Libre", max: 720, dup: false,
      rows: [["ARQ-0501", [251, 247], 498], ["ARQ-0502", [240, 236], 476], ["ARQ-0503", [222, 230], 452]] },
    { id: "u2", by: "DEM-0002", file: "sala_1_resultados.pdf", region: "Cantabria", competition: "Liga de Sala 1ª tirada", max: 600, dup: false,
      rows: [["ARQ-0601", [574], 574], ["ARQ-0602", [561], 561], ["ARQ-0603", [548], 548]] },
    { id: "u7", by: "DEM-0005", file: "liga_sala_1.pdf", region: "Castilla y León", competition: "Liga de Sala 1ª tirada", max: 600, dup: false,
      rows: [["ARQ-0901", [566], 566], ["ARQ-0902", [552], 552]] },
    { id: "u3", by: "DEM-0005", file: "campeonato_3d.pdf", region: "Asturias", competition: "Campeonato 3D", max: 264, dup: false,
      rows: [["ARQ-0701", [188], 188], ["ARQ-0702", [176], 176]] },
    { id: "u4", by: "DEM-0003", file: "liga_aire_libre_5.pdf", region: "Castilla y León", competition: "5ª tirada Liga Aire Libre", max: 720, dup: false,
      rows: [["ARQ-0801", [210, 205], 425], ["ARQ-0802", [220, 215], 435]] },
    { id: "u5", by: "DEM-0006", file: "sala_marzo.pdf", region: "Cantabria", competition: "Liga de Sala 1ª tirada", max: 600, dup: false,
      rows: [["ARQ-0611", [590, 210], 800], ["ARQ-0612", [541], 541]] },
    { id: "u6", by: "DEM-0001", file: "liga_aire_libre_3.pdf", region: "Cantabria", competition: "3ª tirada Liga Aire Libre", max: 720, dup: true,
      rows: [["ARQ-0511", [244, 244], 488]] },
  ],
  /* Distancias en metros. Se editan aquí. Las de cada categoría están en la tabla de la RFETA. */
  DISTANCES: { rounds: [12, 18, 22, 30, 40, 50, 60, 70], special: [5, 10, 90] },
  REGIONS: ["Andalucía", "Aragón", "Asturias", "Illes Balears", "Canarias", "Cantabria", "Castilla y León", "Castilla-La Mancha", "Cataluña", "Comunitat Valenciana", "Extremadura", "Galicia", "La Rioja", "Comunidad de Madrid", "Región de Murcia", "Navarra", "País Vasco", "Ceuta", "Melilla"],
  UPLOAD_FORMATS: [["indoor", "Sala (18 m): 1 serie, máximo 600", 600, 1], ["outdoor", "Aire libre (70 m): 2 series, máximo 720", 720, 2]],
  AUDIT_START: [
    { at: "2026-11-30 09:12", who: "admin", text: "Proceso de carga ejecutado: 18 competiciones, 1088 resultados" },
    { at: "2026-11-30 09:20", who: "admin", text: "Alias de club añadido: C.A. Ficticio" },
  ],
};

/* Acta de la competición: apartados del modelo (docs/referencias/Modelo_Informe_Acta_Liga_Aire_Libre_y_Sala.docx). */
DATA.ACTA = {
  RATINGS: [[1, "1 · Escaso"], [2, "2 · Justo"], [3, "3 · Satisfactorio"], [4, "4 · Bueno"], [5, "5 · Excelente"]],
  EVALUATION: ["Parapetos", "Dianas", "Equipamiento deportivo en general", "Sistema de control de tiempo", "Walkie-talkies",
    "Espacio para jueces", "Catering", "Cooperación con el comité organizador"],
  CHECKS: ["Seguridad en general", "Muro de seguridad", "Distancias", "Línea de dianas", "Línea de tiro", "Línea de espera",
    "Línea de 3 metros", "Línea de prensa", "Calles entre dianas", "Refuerzos para los parapetos", "Dianas (cantidad, calidad)",
    "Montaje de dianas", "Altura de los parapetos", "Ángulo de parapetos", "Fijación de los parapetos", "Posición de los números de diana",
    "Banderas (tamaño y altura)", "Mangas de viento (cantidad, tamaño y altura)", "Números de diana en la línea de tiro",
    "Puestos de tiro (marcados y medidas)", "Señales visuales y acústicas", "Sistema de megafonía (DOS)",
    "Sistema de control de tiempo (marca, eficacia)", "Sistema de control de tiempo de repuesto", "Parapetos de repuesto", "Dianas de repuesto",
    "Campo de prácticas (seguridad y capacidad)", "Publicidad (reflejos, obstrucciones)", "Números telefónicos de emergencia",
    "Lugar para la revisión de material", "Sistema de resultados utilizado", "Asientos y refugio para jueces y tanteadores",
    "Jueces y sistema de comunicación DOS", "Iluminación interior", "Plataformas, moqueta", "Jurado de apelación (quién, dónde)"],
  CHECK_STATES: [["", "Sin revisar"], ["ok", "✔ Correcto"], ["mejorable", "⚠ A mejorar"], ["na", "– No procede"]],
  NOTES: [["worked", "¿Qué funcionó bien?"], ["failed", "¿Qué no funcionó bien?"], ["suggestions", "Sugerencias para mejorar el evento"],
    ["gear", "Notas sobre la revisión de material"], ["practice", "Notas y evaluaciones de las prácticas"],
    ["rules", "¿Reglas o interpretaciones a revisar para mejorar los procedimientos de arbitraje?"],
    ["dq", "Descalificaciones: nombre del atleta y motivo"], ["judgeErrors", "Errores de los jueces: nombre, error y cómo se manejó"],
    ["captains", "Observaciones del presidente en la reunión de capitanes de equipo"]],
  WARNINGS: ["Aperturas altas o laterales", "Infracciones de vestimenta", "Infracciones de equipo", "Acreditaciones actualizadas", "Comportamientos antideportivos"],
  CATEGORIES: ["Veterano", "Sénior", "Júnior", "Cadete", "Menores de 14 años", "Novel", "Alevín", "Benjamín", "Pre-benjamín"],
  JUDGE_ROLES: ["P.C.T. (presidente de la comisión de jueces)", "Director de tiro", "Vocal", "Juez", "Juez en prácticas"],
  JUDGE_CATEGORIES: ["Juez Nivel Regional", "Juez Nivel I", "Juez Nivel II", "Juez Nivel III"],
  /* Frases habituales de una sala. Salen del acta de ejemplo de la liga, sin nombres, sedes ni licencias. Se editan aquí. */
  TEMPLATES: { sala: {
    checks: {
      "Seguridad en general": "Se cumplen las normas de la RFETA.", "Muro de seguridad": "Red de seguridad.", "Distancias": "18 metros.",
      "Línea de dianas": "Marcados los centros de los parapetos y posiciones de los arqueros.", "Línea de tiro": "Marcada correctamente.",
      "Línea de espera": "Marcada a 5 metros y con espacio amplio detrás.", "Línea de 3 metros": "Marcada correctamente.",
      "Línea de prensa": "No existe.", "Calles entre dianas": "No se marcan.", "Refuerzos para los parapetos": "No necesarios.",
      "Dianas (cantidad, calidad)": "Suficientes para realizar los cambios pertinentes.", "Montaje de dianas": "Correcto.",
      "Altura de los parapetos": "Toda la línea de parapetos homogénea.", "Fijación de los parapetos": "Espacio cerrado, no es necesario fijación.",
      "Posición de los números de diana": "Centrados en la parte baja del parapeto intercalando colores amarillo y negro.",
      "Banderas (tamaño y altura)": "No necesarias.", "Mangas de viento (cantidad, tamaño y altura)": "No necesarias.",
      "Números de diana en la línea de tiro": "Conos amarillos a 1 metro de la línea de 3 metros o a 4 metros de la línea de tiro.",
      "Puestos de tiro (marcados y medidas)": "Marcados al centro del parapeto respetando la distancia reglamentaria.",
      "Señales visuales y acústicas": "Semáforos con bocina de sonido potente.", "Sistema de megafonía (DOS)": "No hay.",
      "Sistema de control de tiempo de repuesto": "Manual: silbato y cronómetro.", "Parapetos de repuesto": "Suficientes en caso de ser necesarios.",
      "Dianas de repuesto": "Las necesarias para realizar los cambios oportunos a criterio del juez.",
      "Campo de prácticas (seguridad y capacidad)": "El mismo que el del evento.", "Publicidad (reflejos, obstrucciones)": "Ninguna.",
      "Números telefónicos de emergencia": "Los proporcionados por el organizador.", "Lugar para la revisión de material": "El mismo de la competición.",
      "Plataformas, moqueta": "Ninguna.", "Jurado de apelación (quién, dónde)": "Sí, el asignado por la organización.",
    },
    notes: { worked: "La organización y la tirada en general.", gear: "Sin incidencias.", dq: "Ninguna.", judgeErrors: "Ninguna.", captains: "Ninguna." },
  } },
  INSTALLATIONS: [["", "—"], ["sala", "Sala"], ["aire", "Aire libre"], ["campo", "Campo"], ["3d-bosque", "3D bosque"], ["3d-linea", "3D en línea"], ["3d-indoor", "3D indoor"]],
  TERRAINS: [["", "—"], ["futbol", "Campo de fútbol"], ["rugby", "Campo de rugby"], ["explanada", "Explanada sin obstáculos"], ["otro", "Otro"]],
  TABS: [["data", "Datos y horarios"], ["eval", "Evaluación"], ["checks", "Comprobaciones"], ["notes", "Impresiones"], ["warn", "Amonestaciones"], ["people", "Jueces y firma"], ["final", "Vista final"]],
};

/* Asistente del reglamento (maqueta): preguntas de ejemplo. No hay respuestas inventadas: la real sale de los libros indexados (src/assistant/). */
DATA.RULES_EXAMPLES = [
  "¿Cuánto tiempo hay para tirar una serie de tres flechas en sala?",
  "¿Qué pasa si una flecha rebota en la diana?",
  "¿Cuándo se puede suspender una competición?",
];
