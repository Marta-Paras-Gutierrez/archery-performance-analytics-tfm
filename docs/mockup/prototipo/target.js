/* Lógica pura de la diana: puntuación por impacto, tandas, hoja de puntuación, P.B. y dispersión.
 * Sin DOM: se usa en el navegador (window.Target) y en node (pruebas.js). */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Target = factory();
}(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  /* Catálogo de dianas. El diámetro es el del anillo exterior que puntúa y minRing es la zona más baja que tiene
   * (1 = diana completa de 10 zonas; 6 = solo 6-X). El ancho de anillo sale de ahí, así que una diana nueva
   * se añade con una línea. spots: centros de cada diana en la hoja (triples). */
  function makeFace(id, label, diameterCm, minRing, spots, opts) {
    const o = Object.assign({ top: 10, hasX: true, palette: "wa" }, opts);   // top: valor del centro; hasX: la zona central es X (10)
    const count = o.top - minRing + 1;
    const ringCm = diameterCm / 2 / count;
    return {
      id, label, diameterCm, minRing, count, ringCm, xCm: o.hasX ? ringCm / 2 : 0, radiusCm: diameterCm / 2, top: o.top, hasX: o.hasX, palette: o.palette,
      arrowRadiusCm: diameterCm <= 40 ? 0.4 : 0.3,         // se resta al medir: si toca la línea vale la zona mayor
      spots: spots || [{ x: 0, y: 0 }],
    };
  }

  const gap = (d) => d + 2;                                  // separación entre centros de un triple (cm)
  const FACES = {
    wa18: makeFace("wa18", "Diana de 40 cm completa", 40, 1),
    wa70: makeFace("wa70", "Diana de 122 cm", 122, 1),
    wa80: makeFace("wa80", "Diana de 80 cm reducida", 80, 1),
    wa60: makeFace("wa60", "Diana de 60 cm", 60, 1),
    wa20: makeFace("wa20", "Diana de 20 cm", 20, 1),
    wa40x5: makeFace("wa40x5", "Diana de 40 cm, 5 zonas (6-X)", 40, 6),
    triple40: makeFace("triple40", "Triple vertical de 40 cm (6-X)", 40, 6, [{ x: 0, y: gap(40) }, { x: 0, y: 0 }, { x: 0, y: -gap(40) }]),
    vegas40: makeFace("vegas40", "Vegas, 3 dianas de 40 cm (6-X)", 40, 6, [
      { x: 0, y: gap(40) * Math.sqrt(3) / 3 }, { x: -gap(40) / 2, y: -gap(40) * Math.sqrt(3) / 6 }, { x: gap(40) / 2, y: -gap(40) * Math.sqrt(3) / 6 }]),
  };

  /* Dianas negras de campo: mismo tamaño que las de colores y puntúan de 6 (centro) a 1, sin X. */
  const FIELD = { top: 6, hasX: false, palette: "field" };
  FACES.campo80 = makeFace("campo80", "Campo negra de 80 cm (6-1)", 80, 1, null, FIELD);
  FACES.campo60 = makeFace("campo60", "Campo negra de 60 cm (6-1)", 60, 1, null, FIELD);
  FACES.campo40 = makeFace("campo40", "Campo negra de 40 cm (6-1)", 40, 1, null, FIELD);
  FACES.campo20 = makeFace("campo20", "Campo negra de 20 cm (6-1)", 20, 1, null, FIELD);

  /* NFAA 5 manchas (sala): hoja de 17 × 17 pulgadas con cinco manchas de unos 16 cm (cuatro en las esquinas y una en el centro).
   * Blanco central 5 y azul 4 (las dos franjas azules valen igual); fuera, fallo. El aro X vale 5 y se cuenta aparte para desempatar:
   * por eso su etiqueta es "5X" (valor 5, cuenta como X). Las medidas del blanco y del aro X son provisionales hasta confirmarlas. */
  const NFAA_SPOT_CM = 16, NFAA_OFFSET_CM = (17 * 2.54) / 2 - NFAA_SPOT_CM / 2;
  FACES.nfaa5 = makeFace("nfaa5", "NFAA 5 manchas de 16 cm (5-4)", NFAA_SPOT_CM, 4, [
    { x: 0, y: 0 }, { x: -NFAA_OFFSET_CM, y: NFAA_OFFSET_CM }, { x: NFAA_OFFSET_CM, y: NFAA_OFFSET_CM },
    { x: -NFAA_OFFSET_CM, y: -NFAA_OFFSET_CM }, { x: NFAA_OFFSET_CM, y: -NFAA_OFFSET_CM }], { top: 5, hasX: true, palette: "nfaa" });

  /* Dianas 3D: se puntúa por zona del animal (11 centro exacto, 10 círculo interior de la zona vital, 8 zona vital, 5 cuerpo).
   * El animal no se dibuja: solo hay teclado. Los grupos van por tamaño de la zona vital. */
  const D3_GROUPS = [
    { id: "d3g1", roman: "I", name: "animales grandes", vital: "más de 13 cm", examples: "ciervo, ciervo rojo, alce, jabalí grande, oso" },
    { id: "d3g2", roman: "II", name: "animales medianos-grandes", vital: "de 11 a 12,9 cm", examples: "gamo, muflón, lobo, jabalí mediano, cabra montés" },
    { id: "d3g3", roman: "III", name: "animales medianos", vital: "de 7 a 10,9 cm", examples: "corzo, zorro, tejón, castor, lince, buitre" },
    { id: "d3g4", roman: "IV", name: "animales pequeños", vital: "de 2 a 6,9 cm", examples: "liebre, conejo, perdiz, armiño, mapache (suelen colocarse duplicadas en el puesto)" },
  ];
  D3_GROUPS.forEach((g) => {
    FACES[g.id] = { id: g.id, label: `3D grupo ${g.roman} (zona vital ${g.vital})`, palette: "3d", noGeometry: true, d3: g, top: 11, minRing: 5, hasX: false,
      diameterCm: 0, radiusCm: 1, ringCm: 1, xCm: 0, arrowRadiusCm: 0, count: 0, spots: [{ x: 0, y: 0 }] };
  });
  const D3_STYLES = {
    11: { name: "centro exacto", bg: "#f2c230", fg: "#111111" }, 10: { name: "círculo interior de la zona vital", bg: "#f2c230", fg: "#111111" },
    8: { name: "zona vital", bg: "#c9302c", fg: "#ffffff" }, 5: { name: "cuerpo", bg: "#1f6fb5", fg: "#ffffff" },
  };

  /* goldMin: puntuación mínima que cuenta como "Golds" en la hoja (criterio del prototipo). */
  const FORMATS = {
    wa18: { id: "wa18", label: "Sala", face: "wa18", faces: ["wa18", "wa40x5", "wa60", "wa80", "wa70", "triple40", "vegas40"], arrows: 60, perEnd: 3, goldMin: 10, series: 2 },
    wa70: { id: "wa70", label: "Aire libre", face: "wa70", faces: ["wa70", "wa80", "wa60", "wa18", "wa40x5"], arrows: 72, perEnd: 6, goldMin: 9, series: 2 },
    campo: { id: "campo", label: "Campo", face: "campo40", faces: ["campo80", "campo60", "campo40", "campo20"], arrows: null, perEnd: null, goldMin: 10 },
    nfaa: { id: "nfaa", label: "Sala NFAA (5 manchas)", face: "nfaa5", faces: ["nfaa5"], arrows: 60, perEnd: 5, goldMin: 5 },   // 12 tandas de 5 flechas, máximo 300
    d3: { id: "d3", label: "3D", face: "d3g1", faces: D3_GROUPS.map((g) => g.id), arrows: null, perEnd: null, goldMin: 10 },
    free: { id: "free", label: "Entrenamiento", face: null, faces: Object.keys(FACES), arrows: null, perEnd: null, goldMin: 10 },
  };

  const ROW_ARROWS = 12;   // flechas por fila de la hoja
  const TANDA = 6;         // flechas por tanda en la hoja

  /* Colores por anillo (el número siempre se muestra: el color nunca va solo). */
  const ZONES = [
    { from: 1, to: 2, name: "blanco", bg: "#f4f4ef", fg: "#111111" },
    { from: 3, to: 4, name: "negro", bg: "#222222", fg: "#ffffff" },
    { from: 5, to: 6, name: "azul", bg: "#1f6fb5", fg: "#ffffff" },
    { from: 7, to: 8, name: "rojo", bg: "#c9302c", fg: "#ffffff" },
    { from: 9, to: 10, name: "oro", bg: "#f2c230", fg: "#111111" },
  ];
  const MISS_STYLE = { name: "fallo", bg: "#d9dde2", fg: "#111111" };

  const LABELS = ["X", "10", "9", "8", "7", "6", "5", "4", "3", "2", "1", "M"];

  /* ---------- Valores y estilos ---------- */
  function valueOf(label) {
    if (label === "X") return 10;
    if (label === "5X") return 5;                          // NFAA: el aro X vale 5 y cuenta como X
    if (label === "M" || label === "" || label == null) return 0;
    return Number(label);
  }

  function styleOf(label, faceId) {
    const value = valueOf(label);
    if (label === "M") return MISS_STYLE;
    const face = faceId && FACES[faceId];
    if (face && face.palette === "nfaa") return value === 5 ? { name: "blanco", bg: "#f4f4ef", fg: "#111111" } : { name: "azul", bg: "#1f6fb5", fg: "#ffffff" };
    if (face && face.palette === "3d") return D3_STYLES[value] || MISS_STYLE;
    return ZONES.find((z) => value >= z.from && value <= z.to) || MISS_STYLE;
  }

  /* Diana negra de campo: centro amarillo (6 y 5) y el resto negro. El número siempre se muestra. */
  function fieldStyle(n) {
    return n >= 5 ? { name: "oro", bg: "#f2c230", fg: "#111111" } : { name: "negro", bg: "#222222", fg: "#ffffff" };
  }

  /* Teclas de puntuación de una diana. */
  function labelsFor(faceId) {
    const face = FACES[faceId];
    if (face && face.palette === "nfaa") return ["5X", "5", "4", "M"];
    if (face && face.palette === "3d") return ["11", "10", "8", "5", "M"];
    if (face && face.palette === "field") return ["6", "5", "4", "3", "2", "1", "M"];
    if (!face) return LABELS;
    return LABELS.filter((l) => l === "M" || (l === "X" ? face.hasX : Number(l) >= face.minRing));      // solo las zonas que tiene la diana (p. ej. 6-X)
  }

  /* ---------- Puntuación de un impacto ---------- */
  /* Distancia al centro en cm. Se resta el radio de la flecha: si toca la línea, vale la zona mayor. */
  function labelAtDistance(distCm, faceId) {
    const face = FACES[faceId];
    const d = Math.max(0, distCm - face.arrowRadiusCm);
    if (face.hasX && d <= face.xCm) return face.palette === "nfaa" ? "5X" : "X";
    if (d <= face.ringCm) return String(face.top);
    const ring = face.top + 1 - Math.ceil(d / face.ringCm);
    return ring >= face.minRing ? String(ring) : "M";
  }

  /* Diana más cercana al punto (en triples hay tres). */
  function nearestSpot(faceId, xCm, yCm) {
    const spots = FACES[faceId].spots;
    let best = 0, bestDist = Infinity;
    spots.forEach((s, i) => {
      const d = Math.hypot(xCm - s.x, yCm - s.y);
      if (d < bestDist) { bestDist = d; best = i; }
    });
    return { index: best, dist: bestDist, x: xCm - spots[best].x, y: yCm - spots[best].y };
  }

  /* Triple vertical y Vegas: una flecha por diana. Si caen dos o más en la misma diana de una tanda, solo puntúa la de menor valor
   * y la de mayor valor pasa a M (se guarda el valor original en raw y la marca dup). Se recalcula siempre desde el valor original.
   * Las flechas sin diana asignada (anotadas con el teclado) no se tocan. */
  function resolveSpots(faceId, arrows) {
    const face = FACES[faceId];
    if (!face || face.spots.length < 2 || face.palette === "nfaa") return arrows;   // NFAA: orden libre y varias flechas en la misma mancha
    const orig = arrows.map((a) => (a.dup ? Object.assign({}, a, { label: a.raw }) : a));
    const out = orig.map((a) => { const o = Object.assign({}, a); delete o.raw; delete o.dup; return o; });
    const bySpot = {};
    orig.forEach((a, i) => { if (a.spot != null) (bySpot[a.spot] = bySpot[a.spot] || []).push(i); });
    Object.values(bySpot).filter((idx) => idx.length > 1).forEach((idx) => {
      const keep = idx.reduce((best, i) => (valueOf(orig[i].label) < valueOf(orig[best].label) ? i : best), idx[0]);
      idx.forEach((i) => { if (i !== keep) out[i] = Object.assign({}, out[i], { label: "M", raw: orig[i].label, dup: true }); });
    });
    return out;
  }

  /* Punto de la hoja -> puntuación y posición relativa al centro de su diana. */
  function locate(faceId, xCm, yCm) {
    const spot = nearestSpot(faceId, xCm, yCm);
    const label = labelAtDistance(spot.dist, faceId);
    return { label, value: valueOf(label), spot: spot.index, x: spot.x, y: spot.y };
  }

  function scoreAt(faceId, xCm, yCm) {
    const hit = locate(faceId, xCm, yCm);
    return { label: hit.label, value: hit.value };
  }

  /* Encuadre del SVG en cm (y hacia abajo, como en pantalla) para una diana, con un margen. */
  function viewOf(faceId) {
    const face = FACES[faceId], r = face.radiusCm * 1.1;
    const xs = face.spots.map((s) => s.x), ys = face.spots.map((s) => -s.y);
    const x = Math.min(...xs) - r, y = Math.min(...ys) - r;
    return { x, y, w: Math.max(...xs) + r - x, h: Math.max(...ys) + r - y };
  }

  /* Pixel del cursor a cm desde el centro (y hacia arriba). view: encuadre {x, y, w, h} o, si es un número, la mitad de un encuadre cuadrado. */
  function clientToCm(rect, clientX, clientY, view) {
    const v = typeof view === "number" ? { x: -view, y: -view, w: 2 * view, h: 2 * view } : view;
    return {
      x: v.x + ((clientX - rect.left) / rect.width) * v.w,
      y: -(v.y + ((clientY - rect.top) / rect.height) * v.h),
    };
  }

  /* Anillos de fuera a dentro para dibujar la diana. */
  function faceRings(faceId) {
    const face = FACES[faceId];
    const rings = [];
    for (let n = face.minRing; n <= face.top; n++) {
      const style = face.palette === "field" ? fieldStyle(n) : styleOf(String(n), faceId);
      rings.push({ ring: n, r: (face.top + 1 - n) * face.ringCm, bg: style.bg, fg: style.fg, name: style.name });
    }
    return { rings, xRadius: face.xCm, radius: face.radiusCm, spots: face.spots, ringCm: face.ringCm };
  }

  /* ---------- Tandas, totales y hoja ---------- */
  function stats(labels, goldMin) {
    let total = 0, hits = 0, golds = 0, tens = 0, xs = 0;
    labels.forEach((label) => {
      const v = valueOf(label);
      total += v;
      if (label !== "M" && label !== "") hits += 1;
      if (v >= goldMin && label !== "M" && label !== "") golds += 1;
      if (v === 10) tens += 1;
      if (label === "X" || label === "5X") xs += 1;
    });
    return { total, hits, golds, tens, xs, count: labels.length };
  }

  function officialEnds(session) { return session.ends.filter((e) => !e.extra); }
  function extraEnds(session) { return session.ends.filter((e) => e.extra); }
  function flat(ends) { return ends.flatMap((e) => e.arrows.map((a) => a.label)); }

  function officialTotal(session) {
    return stats(flat(officialEnds(session)), 10).total;
  }

  function isComplete(session) {
    const format = FORMATS[session.format];
    return format.arrows != null && flat(officialEnds(session)).length === format.arrows;
  }

  /* P.B. por formato: solo parte oficial completa; si hay empate, el más antiguo. Libre no tiene P.B. */
  function personalBests(sessions) {
    const best = {};
    const ordered = sessions.slice().sort((a, b) => (a.date + a.id).localeCompare(b.date + b.id));
    ordered.forEach((s) => {
      if (FORMATS[s.format].arrows == null || !isComplete(s)) return;
      const total = officialTotal(s);
      if (!best[s.format] || total > best[s.format].total) best[s.format] = { id: s.id, total };
    });
    return best;
  }

  /* Hoja en formato tablilla: filas de 12 flechas en dos tandas de 6, con ET, Hits, Golds, Doz y RT. */
  function scorecard(session) {
    const format = FORMATS[session.format];
    const labels = flat(officialEnds(session));
    const rows = [];
    let running = 0;
    for (let i = 0; i < labels.length; i += ROW_ARROWS) {
      const chunk = labels.slice(i, i + ROW_ARROWS);
      const tandas = [chunk.slice(0, TANDA), chunk.slice(TANDA)].map((arrows) => ({
        arrows: arrows.concat(Array(TANDA - arrows.length).fill("")),
        et: arrows.length ? stats(arrows, format.goldMin).total : null,
      }));
      const row = stats(chunk, format.goldMin);
      running += row.total;
      rows.push({ n: rows.length + 1, tandas, doz: row.total, hits: row.hits, golds: row.golds, rt: running });
    }
    const all = stats(labels, format.goldMin);
    const extra = extraEnds(session).map((end) => ({ labels: end.arrows.map((a) => a.label), et: stats(end.arrows.map((a) => a.label), format.goldMin).total }));
    return { rows, totals: all, extra, goldMin: format.goldMin };
  }

  /* Hoja por series, como la de la competición: una fila por tanda, serie 1 a la izquierda y serie 2 a la derecha.
     Cada serie lleva su propio acumulado (no se suma una serie con la otra). */
  function seriesCard(session) {
    const format = FORMATS[session.format];
    const ends = officialEnds(session);
    const nSeries = Math.max(1, format.series || 1);
    const size = Math.ceil(ends.length / nSeries) || 0;
    const width = Math.max(1, ...ends.map((e) => e.arrows.length));
    const series = [];
    for (let s = 0; s < nSeries; s++) {
      let acc = 0;
      const rows = ends.slice(s * size, (s + 1) * size).map((end, i) => {
        const labels = end.arrows.map((a) => a.label), st = stats(labels, format.goldMin);
        acc += st.total;
        return { n: i + 1, arrows: sortLabels(labels).concat(Array(width - labels.length).fill("")), et: st.total, acc, xs: st.xs, tens: st.tens };
      });
      series.push({ rows, total: acc, xs: rows.reduce((a, r) => a + r.xs, 0), tens: rows.reduce((a, r) => a + r.tens, 0) });
    }
    const all = stats(flat(ends), format.goldMin);
    const ms = all.count - all.hits;
    const extra = extraEnds(session).map((end) => ({ labels: end.arrows.map((a) => a.label), et: stats(end.arrows.map((a) => a.label), format.goldMin).total }));
    return { series, size, width, extra, goldMin: format.goldMin, totals: Object.assign({ ms, mean: all.count ? all.total / all.count : 0 }, all) };
  }

  /* ---------- Dispersión descriptiva (sin consejos) ---------- */
  function mean(values) { return values.reduce((a, b) => a + b, 0) / values.length; }
  function sd(values) {
    if (values.length < 2) return 0;
    const m = mean(values);
    return Math.sqrt(values.reduce((s, v) => s + (v - m) ** 2, 0) / (values.length - 1));
  }

  function scatter(points) {
    if (!points.length) return null;
    const cx = mean(points.map((p) => p.x));
    const cy = mean(points.map((p) => p.y));
    const radial = points.map((p) => Math.hypot(p.x - cx, p.y - cy));
    let spread = 0;
    for (let i = 0; i < points.length; i++) {
      for (let j = i + 1; j < points.length; j++) spread = Math.max(spread, Math.hypot(points[i].x - points[j].x, points[i].y - points[j].y));
    }
    return {
      n: points.length, cx, cy,
      sdX: sd(points.map((p) => p.x)), sdY: sd(points.map((p) => p.y)),
      meanRadius: mean(radial), maxSpread: spread, fewArrows: points.length < 6,
    };
  }

  const fmt1 = (n) => n.toFixed(1).replace(".", ",");

  /* Frases solo descriptivas: dónde está el centro del grupo y cuánto se abre. */
  function describeScatter(points) {
    const s = scatter(points);
    if (!s) return [];
    const side = (value, neg, pos) => (Math.abs(value) < 0.05 ? "sin desvío" : `${fmt1(Math.abs(value))} cm ${value < 0 ? neg : pos}`);
    const lines = [
      `Flechas con posición: ${s.n}.`,
      `Centro del grupo: ${side(s.cx, "a la izquierda", "a la derecha")} y ${side(s.cy, "por debajo", "por encima")} del centro de la diana.`,
      `Apertura: desviación típica de ${fmt1(s.sdX)} cm en horizontal y ${fmt1(s.sdY)} cm en vertical.`,
      `Radio medio del grupo: ${fmt1(s.meanRadius)} cm; separación máxima entre dos flechas: ${fmt1(s.maxSpread)} cm.`,
    ];
    if (s.fewArrows) lines.push("Hay menos de 6 flechas: estos valores son poco estables.");
    return lines;
  }

  /* ---------- Simulación determinista (solo datos de ejemplo) ---------- */
  function mulberry32(seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function simulateEnds(formatId, opts) {
    const format = FORMATS[formatId];
    const faceId = format.face || opts.face;
    const perEnd = format.perEnd || opts.perEnd;
    const total = (format.arrows != null ? format.arrows : opts.arrows) + (opts.extraArrows || 0);
    const rand = mulberry32(opts.seed);
    const normal = () => Math.sqrt(-2 * Math.log(rand() + 1e-12)) * Math.cos(2 * Math.PI * rand());
    const ends = [];
    for (let i = 0; i < total; i += perEnd) {
      const arrows = [];
      for (let k = 0; k < perEnd && i + k < total; k++) {
        const x = normal() * opts.sigmaCm + (opts.biasX || 0);
        const y = normal() * opts.sigmaCm + (opts.biasY || 0);
        arrows.push({ label: scoreAt(faceId, x, y).label, x: Math.round(x * 10) / 10, y: Math.round(y * 10) / 10 });
      }
      ends.push({ extra: format.arrows != null && i >= format.arrows, arrows });
    }
    return ends;
  }

  /* Etiquetas de una tanda de mayor a menor valor; a igual valor, la X va antes que el 10 (y el 5X antes que el 5). Solo para mostrar. */
  const labelRank = (l) => valueOf(l) * 2 + (l === "X" || l === "5X" ? 1 : 0);
  function sortLabels(labels) {
    return labels.map((l, i) => [l, i]).sort((a, b) => labelRank(b[0]) - labelRank(a[0]) || a[1] - b[1]).map((x) => x[0]);
  }

  return {
    FACES, FORMATS, ZONES, LABELS, ROW_ARROWS, TANDA,
    D3_GROUPS, valueOf, labelRank, sortLabels, styleOf, labelsFor, resolveSpots, labelAtDistance, nearestSpot, locate, scoreAt, viewOf, clientToCm, faceRings,
    stats, officialEnds, extraEnds, officialTotal, isComplete, personalBests, scorecard, seriesCard,
    scatter, describeScatter, simulateEnds,
  };
}));
