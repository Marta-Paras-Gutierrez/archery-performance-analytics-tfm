/* Pruebas de la lógica pura (diana y cuadro). Uso: node pruebas.js */
"use strict";
const assert = require("assert");
const Target = require("./target.js");
const Bracket = require("./bracket.js");

let passed = 0;
const failures = [];

function test(name, fn) {
  try {
    fn();
    passed += 1;
    console.log(`  ok   ${name}`);
  } catch (error) {
    failures.push(name);
    console.log(`  FALLA ${name}\n       ${error.message}`);
  }
}

/* ---------- Diana ---------- */
console.log("Diana");

test("el centro es X y la zona dorada vale 10", () => {
  assert.strictEqual(Target.scoreAt("wa18", 0, 0).label, "X");
  assert.strictEqual(Target.scoreAt("wa18", 0, 0).value, 10);
});

test("anillos de la diana de 40 cm (flecha en el centro de cada anillo)", () => {
  const expected = { 10: 1.5, 9: 3, 8: 5, 7: 7, 6: 9, 5: 11, 4: 13, 3: 15, 2: 17, 1: 19 };
  Object.entries(expected).forEach(([ring, dist]) => {
    // sumando el radio de la flecha para que la distancia efectiva caiga en el centro del anillo
    const d = dist + Target.FACES.wa18.arrowRadiusCm;
    assert.strictEqual(Target.labelAtDistance(d, "wa18"), ring, `anillo ${ring}`);
  });
});

test("diana negra de campo: mismo tamaño, valores 6 a 1, sin X y M fuera", () => {
  for (const [id, d] of [["campo80", 80], ["campo60", 60], ["campo40", 40], ["campo20", 20]]) {
    const f = Target.FACES[id];
    assert.strictEqual(f.diameterCm, d);
    const ring = d / 2 / 6;
    assert.strictEqual(Target.labelAtDistance(0, id), "6");
    assert.strictEqual(Target.labelAtDistance(ring * 1.5, id), "5");
    assert.strictEqual(Target.labelAtDistance(ring * 5.5, id), "1");
    assert.strictEqual(Target.labelAtDistance(d / 2 + 5, id), "M");
    assert.deepStrictEqual(Target.faceRings(id).rings.map((r) => r.ring), [1, 2, 3, 4, 5, 6]);
  }
  assert.deepStrictEqual(Target.labelsFor("campo40"), ["6", "5", "4", "3", "2", "1", "M"]);
  assert.deepStrictEqual(Target.labelsFor("wa18").length, 12);
  // dos flechas en la misma diana del triple: la de mayor valor pasa a M; sin diana (teclado) no se toca
  const dup = Target.resolveSpots("triple40", [{ label: "10", spot: 1 }, { label: "9", spot: 1 }, { label: "8", spot: 0 }]);
  assert.deepStrictEqual(dup.map((a) => a.label), ["M", "9", "8"]);
  assert.strictEqual(dup[0].raw, "10");
  assert.deepStrictEqual(Target.resolveSpots("triple40", dup.slice(0, 1)).map((a) => a.label), ["10"]);
  assert.deepStrictEqual(Target.resolveSpots("triple40", [{ label: "10" }, { label: "9" }]).map((a) => a.label), ["10", "9"]);
  assert.deepStrictEqual(Target.resolveSpots("wa18", [{ label: "10", spot: 0 }, { label: "9", spot: 0 }]).map((a) => a.label), ["10", "9"]);
  assert.deepStrictEqual(Target.labelsFor("triple40"), ["X", "10", "9", "8", "7", "6", "M"]);
  assert.deepStrictEqual(Target.labelsFor("wa40x5"), ["X", "10", "9", "8", "7", "6", "M"]);
  assert.deepStrictEqual(Target.labelsFor("vegas40"), ["X", "10", "9", "8", "7", "6", "M"]);
});

test("hoja por series: acumulado propio de cada serie, X, 10, M y media", () => {
  const labels = [];
  for (let e = 0; e < 20; e++) labels.push(...(e === 0 ? ["X", "10", "M"] : ["9", "9", "9"]));
  const card = Target.seriesCard(makeSession("wa18", labels));
  assert.strictEqual(card.series.length, 2);
  assert.strictEqual(card.series[0].rows.length, 10);
  assert.strictEqual(card.series[0].rows[0].et, 20);
  assert.strictEqual(card.series[0].rows[1].acc, 47);
  assert.strictEqual(card.series[1].rows[0].acc, 27);       // la serie 2 empieza de cero
  assert.strictEqual(card.series[1].total, 270);
  assert.strictEqual(card.series[0].xs, 1);
  assert.strictEqual(card.series[0].tens, 2);
  assert.strictEqual(card.totals.ms, 1);
  assert.strictEqual(Math.round(card.totals.mean * 100) / 100, 8.88);
});

test("fuera de la diana es M y vale 0", () => {
  assert.strictEqual(Target.scoreAt("wa18", 25, 0).label, "M");
  assert.strictEqual(Target.valueOf("M"), 0);
  assert.strictEqual(Target.valueOf("X"), 10);
});

test("la flecha que toca la línea vale la zona mayor", () => {
  const face = Target.FACES.wa18;
  // el centro justo en el borde del 10 (2 cm) con la flecha tocando la línea: sigue siendo 10
  assert.strictEqual(Target.labelAtDistance(face.ringCm + face.arrowRadiusCm - 0.01, "wa18"), "10");
  assert.strictEqual(Target.labelAtDistance(face.ringCm + face.arrowRadiusCm + 0.2, "wa18"), "9");
});

test("diana de 122 cm: X, 10 y fuera", () => {
  assert.strictEqual(Target.scoreAt("wa70", 1, 1).label, "X");
  assert.strictEqual(Target.scoreAt("wa70", 5, 0).label, "10");
  assert.strictEqual(Target.scoreAt("wa70", 70, 0).label, "M");
  assert.strictEqual(Target.scoreAt("wa70", 0, -40).label, "4");
});

test("conversión de pantalla a cm (y hacia arriba)", () => {
  const rect = { left: 100, top: 50, width: 200, height: 200 };
  const centre = Target.clientToCm(rect, 200, 150, 22);
  assert.ok(Math.abs(centre.x) < 1e-9 && Math.abs(centre.y) < 1e-9);
  const topRight = Target.clientToCm(rect, 300, 50, 22);
  assert.ok(Math.abs(topRight.x - 22) < 1e-9 && Math.abs(topRight.y - 22) < 1e-9);
});

test("estadísticas de una tanda: total, hits, golds, dieces y X", () => {
  const s = Target.stats(["X", "10", "9", "M", "7", "5"], 9);
  assert.deepStrictEqual([s.total, s.hits, s.golds, s.tens, s.xs], [41, 5, 3, 2, 1]);
});

function makeSession(format, labels, extraLabels) {
  const perEnd = Target.FORMATS[format].perEnd || 3;
  const toEnds = (list, extra) => {
    const ends = [];
    for (let i = 0; i < list.length; i += perEnd) ends.push({ extra, arrows: list.slice(i, i + perEnd).map((label) => ({ label })) });
    return ends;
  };
  return { id: "t", date: "2026-01-01", format, ends: toEnds(labels, false).concat(toEnds(extraLabels || [], true)) };
}

test("hoja en tablilla: filas de 12 en dos tandas de 6 con ET, Doz y RT", () => {
  const labels = Array(72).fill("9");
  const card = Target.scorecard(makeSession("wa70", labels));
  assert.strictEqual(card.rows.length, 6);
  const row = card.rows[0];
  assert.strictEqual(row.tandas.length, 2);
  assert.strictEqual(row.tandas[0].arrows.length, 6);
  assert.strictEqual(row.tandas[0].et, 54);
  assert.strictEqual(row.doz, 108);
  assert.strictEqual(card.rows[5].rt, 648);
  assert.strictEqual(card.totals.hits, 72);
  assert.strictEqual(card.totals.golds, 72);   // en 70 m el oro es 9 y 10
});

test("hoja parcial: la última fila queda a medias con huecos", () => {
  const card = Target.scorecard(makeSession("wa18", ["10", "9", "8", "X", "M", "7", "6", "5"]));
  assert.strictEqual(card.rows.length, 1);
  assert.strictEqual(card.rows[0].tandas[0].arrows.length, 6);
  assert.strictEqual(card.rows[0].tandas[1].arrows.filter((a) => a === "").length, 4);
  assert.strictEqual(card.rows[0].doz, 10 + 9 + 8 + 10 + 0 + 7 + 6 + 5);
});

test("las tandas extra no cuentan en el total oficial ni en la hoja", () => {
  const session = makeSession("wa18", Array(60).fill("10"), ["10", "10", "10"]);
  assert.strictEqual(Target.officialTotal(session), 600);
  assert.strictEqual(Target.scorecard(session).rows.length, 5);
  assert.strictEqual(Target.scorecard(session).extra.length, 1);
  assert.ok(Target.isComplete(session));
});

test("P.B.: solo parte oficial completa, por formato, sin libre y sin extras", () => {
  const a = Object.assign(makeSession("wa18", Array(60).fill("9")), { id: "a", date: "2026-01-01" });
  const b = Object.assign(makeSession("wa18", Array(60).fill("9"), ["10", "10", "10"]), { id: "b", date: "2026-02-01" });
  const c = Object.assign(makeSession("wa18", Array(30).fill("10")), { id: "c", date: "2026-03-01" });   // incompleta
  const d = Object.assign(makeSession("wa70", Array(72).fill("8")), { id: "d", date: "2026-04-01" });
  const e = Object.assign(makeSession("free", ["10", "10", "10"]), { id: "e", date: "2026-05-01" });
  const best = Target.personalBests([a, b, c, d, e]);
  assert.strictEqual(best.wa18.id, "a");            // b empata a 540 con las extras fuera: gana el más antiguo
  assert.strictEqual(best.wa18.total, 540);
  assert.strictEqual(best.wa70.id, "d");
  assert.strictEqual(best.free, undefined);
});

test("dispersión: centro, apertura y aviso con pocas flechas", () => {
  const s = Target.scatter([{ x: 1, y: 2 }, { x: 3, y: 2 }, { x: 2, y: 0 }, { x: 2, y: 4 }]);
  assert.ok(Math.abs(s.cx - 2) < 1e-9 && Math.abs(s.cy - 2) < 1e-9);
  assert.ok(s.fewArrows);
  const text = Target.describeScatter([{ x: 1, y: 2 }, { x: 3, y: 2 }]).join(" ");
  assert.ok(text.includes("a la derecha") && text.includes("por encima"));
  assert.ok(!/debe|deber|conviene|ajust|mejor/i.test(text), "no debe dar consejos");
  assert.strictEqual(Target.scatter([]), null);
});

test("la simulación es determinista y respeta las tandas extra", () => {
  const one = Target.simulateEnds("wa18", { sigmaCm: 4, seed: 7, extraArrows: 6 });
  const two = Target.simulateEnds("wa18", { sigmaCm: 4, seed: 7, extraArrows: 6 });
  assert.deepStrictEqual(one, two);
  assert.strictEqual(one.length, 22);
  assert.strictEqual(one.filter((e) => e.extra).length, 2);
});


test("catálogo: el ancho de anillo sale del diámetro y de las zonas", () => {
  assert.strictEqual(Target.FACES.wa18.ringCm, 2);
  assert.strictEqual(Target.FACES.wa70.ringCm, 6.1);
  assert.strictEqual(Target.FACES.wa80.ringCm, 4);
  assert.strictEqual(Target.FACES.wa40x5.ringCm, 4);        // 5 zonas en 20 cm de radio
  assert.strictEqual(Target.FACES.wa40x5.xCm, 2);
});

test("diana de 5 zonas (6-X): lo que sería zona 5 o menos es fallo", () => {
  const face = Target.FACES.wa40x5;
  assert.strictEqual(Target.labelAtDistance(face.arrowRadiusCm + 3, "wa40x5"), "10");
  assert.strictEqual(Target.labelAtDistance(face.arrowRadiusCm + 18, "wa40x5"), "6");
  assert.strictEqual(Target.labelAtDistance(face.arrowRadiusCm + 22, "wa40x5"), "M");
  assert.deepStrictEqual(Target.faceRings("wa40x5").rings.map((r) => r.ring), [6, 7, 8, 9, 10]);
});

test("triple vertical: la flecha puntúa en la diana más cercana y guarda su posición relativa", () => {
  const spots = Target.FACES.triple40.spots;
  assert.strictEqual(spots.length, 3);
  const top = Target.locate("triple40", spots[0].x + 1, spots[0].y + 1);
  assert.strictEqual(top.spot, 0);
  assert.strictEqual(top.label, "X");
  assert.ok(Math.abs(top.x - 1) < 1e-9 && Math.abs(top.y - 1) < 1e-9);
  const bottom = Target.locate("triple40", spots[2].x + 5, spots[2].y);
  assert.strictEqual(bottom.spot, 2);
  assert.strictEqual(Target.locate("triple40", 100, 0).label, "M");
});

test("Vegas: tres dianas en triángulo y encuadre que las contiene", () => {
  const face = Target.FACES.vegas40;
  assert.strictEqual(face.spots.length, 3);
  const view = Target.viewOf("vegas40");
  face.spots.forEach((s) => {
    assert.ok(s.x - face.radiusCm >= view.x - 1e-9 && s.x + face.radiusCm <= view.x + view.w + 1e-9);
    assert.ok(-s.y - face.radiusCm >= view.y - 1e-9 && -s.y + face.radiusCm <= view.y + view.h + 1e-9);
  });
});

test("clientToCm con encuadre rectangular (triple vertical)", () => {
  const view = Target.viewOf("triple40");
  const rect = { left: 0, top: 0, width: view.w, height: view.h };
  const centreOfMiddleSpot = Target.clientToCm(rect, -view.x, -view.y, view);
  assert.ok(Math.abs(centreOfMiddleSpot.x) < 1e-9 && Math.abs(centreOfMiddleSpot.y) < 1e-9);
  assert.strictEqual(Target.locate("triple40", centreOfMiddleSpot.x, centreOfMiddleSpot.y).spot, 1);
});

test("cada formato lista sus dianas y todas existen en el catálogo", () => {
  Object.values(Target.FORMATS).forEach((f) => f.faces.forEach((id) => assert.ok(Target.FACES[id], `${f.id}: ${id}`)));
  assert.ok(Target.FORMATS.wa18.faces.includes("triple40"));
});

/* ---------- Cuadro ---------- */
console.log("Cuadro");

const archers = (n) => Array.from({ length: n }, (_, i) => ({ id: `A${i + 1}`, name: `Arquero ${i + 1}`, score: 700 - i, tens: 20, xs: 5 }));

test("colocación de cabezas de serie de la WA", () => {
  assert.deepStrictEqual(Bracket.seedOrder(4), [1, 4, 2, 3]);
  assert.deepStrictEqual(Bracket.seedOrder(8), [1, 8, 4, 5, 2, 7, 3, 6]);
  assert.deepStrictEqual(Bracket.seedOrder(16), [1, 16, 8, 9, 4, 13, 5, 12, 2, 15, 7, 10, 3, 14, 6, 11]);
});

test("el 1 y el 2 están en mitades opuestas y los cruces suman N+1", () => {
  [4, 8, 16, 32].forEach((size) => {
    const order = Bracket.seedOrder(size);
    assert.ok(order.indexOf(1) < size / 2 && order.indexOf(2) >= size / 2, `tamaño ${size}`);
    for (let i = 0; i < size; i += 2) assert.strictEqual(order[i] + order[i + 1], size + 1);
  });
});

test("tamaño del cuadro y nombres de las rondas", () => {
  assert.strictEqual(Bracket.sizeFor(3), 4);
  assert.strictEqual(Bracket.sizeFor(8), 8);
  assert.strictEqual(Bracket.sizeFor(9), 16);
  const names = Bracket.build(archers(8), {}).rounds.map((r) => r.name);
  assert.deepStrictEqual(names, ["1/4 de final", "1/2 final", "Final"]);
});

test("8 arqueros: sin byes y cruces 1-8, 4-5, 2-7, 3-6", () => {
  const b = Bracket.build(archers(8), {});
  assert.ok(b.rounds[0].matches.every((m) => !m.bye));
  const pairs = b.rounds[0].matches.map((m) => `${m.a.seed}-${m.b.seed}`);
  assert.deepStrictEqual(pairs, ["1-8", "4-5", "2-7", "3-6"]);
});

test("6 arqueros: los dos primeros tienen bye solo en la primera ronda", () => {
  const b = Bracket.build(archers(6), {});
  const byes = b.rounds[0].matches.filter((m) => m.bye);
  assert.strictEqual(byes.length, 2);
  assert.deepStrictEqual(byes.map((m) => (m.a.kind === "archer" ? m.a.seed : m.b.seed)).sort(), [1, 2]);
  byes.forEach((m) => assert.strictEqual(m.state, "bye"));
  // lección: en la segunda ronda un hueco no es bye, es rival aún desconocido
  b.rounds.slice(1).forEach((round) => round.matches.forEach((m) => {
    assert.strictEqual(m.bye, false);
    [m.a, m.b].forEach((slot) => assert.notStrictEqual(slot.kind, "bye"));
  }));
  const semi = b.rounds[1].matches[0];
  assert.strictEqual(semi.a.kind, "archer");     // el 1 ya está en la semifinal por su bye
  assert.strictEqual(semi.b.kind, "tbd");        // el rival se conocerá al jugarse el otro partido
});

test("el ganador avanza solo y se rellena el hueco", () => {
  let results = {};
  let b = Bracket.build(archers(8), results);
  results = Bracket.setResult(results, b.rounds[0].matches[0], { sa: 6, sb: 2 });
  b = Bracket.build(archers(8), results);
  assert.strictEqual(b.rounds[0].matches[0].winner, "a");
  assert.strictEqual(b.rounds[1].matches[0].a.archer.id, "A1");
  assert.strictEqual(b.rounds[1].matches[0].b.kind, "tbd");
});

test("desempate: flecha y, si vuelve a empatar, la más cercana", () => {
  assert.strictEqual(Bracket.decide({ sa: 5, sb: 5 }).state, "empate");
  assert.strictEqual(Bracket.decide({ sa: 5, sb: 5 }).winner, null);
  assert.strictEqual(Bracket.decide({ sa: 5, sb: 5, tba: 10, tbb: 9 }).winner, "a");
  assert.strictEqual(Bracket.decide({ sa: 5, sb: 5, tba: 9, tbb: 9 }).state, "empate-mas-cercana");
  assert.strictEqual(Bracket.decide({ sa: 5, sb: 5, tba: 9, tbb: 9, closer: "b" }).winner, "b");
  assert.strictEqual(Bracket.decide({ sa: 3 }).winner, null);
});

function playAll(entrants) {
  let results = {};
  for (let guard = 0; guard < 40; guard++) {
    const b = Bracket.build(entrants, results);
    const open = b.rounds.flatMap((r) => r.matches).concat(b.bronze ? [b.bronze] : [])
      .find((m) => m.a.kind === "archer" && m.b.kind === "archer" && !m.winner);
    if (!open) return b;
    const aWins = open.a.seed < open.b.seed || open.id === "BRONCE" && open.a.archer.id < open.b.archer.id;
    results = Bracket.setResult(results, open, aWins ? { sa: 6, sb: 0 } : { sa: 0, sb: 6 });   // gana el mejor cabeza de serie
  }
  throw new Error("el cuadro no termina");
}

test("cuadro completo de 8: campeón, plata y bronce", () => {
  const b = playAll(archers(8));
  assert.strictEqual(b.podium.gold.id, "A1");
  assert.strictEqual(b.podium.silver.id, "A2");
  assert.ok(b.podium.bronze, "debe haber bronce");
  assert.strictEqual(b.podium.bronze.id, "A3");
});

test("cuadro de 6 con byes llega al final", () => {
  const b = playAll(archers(6));
  assert.strictEqual(b.podium.gold.id, "A1");
  assert.strictEqual(b.podium.silver.id, "A2");
  assert.strictEqual(b.podium.bronze.id, "A3");
});

test("con 3 arqueros no hay partido de bronce: el tercero es el perdedor de la única semifinal", () => {
  const b = playAll(archers(3));
  assert.strictEqual(b.bronze.state, "sin-partido");
  assert.strictEqual(b.podium.gold.id, "A1");
  assert.strictEqual(b.podium.silver.id, "A2");
  assert.strictEqual(b.podium.bronze.id, "A3");
});

test("no presentado: se quita y los demás se recolocan; el marcador de rivales cambiados se descarta", () => {
  const all = archers(8);
  let results = {};
  let b = Bracket.build(all, results);
  results = Bracket.setResult(results, b.rounds[0].matches[0], { sa: 6, sb: 0 });   // A1 - A8
  const without3 = all.filter((a) => a.id !== "A3");
  b = Bracket.build(without3, results);
  assert.strictEqual(b.count, 7);
  assert.strictEqual(b.rounds[0].matches.filter((m) => m.bye).length, 1);   // con 7 solo el 1 tiene bye
  const first = b.rounds[0].matches[0];
  assert.strictEqual(first.bye, true);                                      // el 1 ya no juega contra el 8
  assert.ok(b.dropped.includes("R0M0"), "el marcador antiguo se descarta");
});

test("clasificación: orden por puntuación, dieces y X; los empates comparten puesto y se marcan", () => {
  const rows = [
    { id: "B", score: 600, tens: 20, xs: 4 },
    { id: "A", score: 610, tens: 10, xs: 1 },
    { id: "C", score: 600, tens: 20, xs: 4 },
    { id: "D", score: 600, tens: 25, xs: 0 },
    { id: "N", score: 999, tens: 99, xs: 9, dns: true },
  ];
  const ranked = Bracket.rankEntrants(rows);
  assert.deepStrictEqual(ranked.map((r) => r.id), ["A", "D", "B", "C"]);
  assert.deepStrictEqual(ranked.map((r) => r.place), [1, 2, 3, 3]);
  assert.deepStrictEqual(ranked.map((r) => r.tie), [false, false, true, true]);
});

test("menos de 2 arqueros: no hay cuadro", () => {
  assert.ok(Bracket.build(archers(1), {}).error);
});


/* ---------- marcador por tandas ---------- */
test("sets: 2 por tanda ganada, 1 por empate, gana quien llega a 6", () => {
  const r = Bracket.matchScore("sets", [2, 0, 1, 2, 1], [0, 2, 1, 0, 1]);
  assert.deepStrictEqual(r.setsA, [2, 0, 1, 2, 1]);
  assert.deepStrictEqual(r.setsB, [0, 2, 1, 0, 1]);
  assert.strictEqual(r.sa, 6);
  assert.strictEqual(r.complete, true);
});

test("sets: no cuenta las tandas posteriores a los 6 puntos y 5-5 queda para desempate", () => {
  const early = Bracket.matchScore("sets", [2, 2, 2, 0, 0], [0, 0, 0, 2, 2]);
  assert.deepStrictEqual([early.sa, early.sb, early.setsA.length], [6, 0, 3]);
  const tie = Bracket.matchScore("sets", [2, 0, 2, 0, 1], [0, 2, 0, 2, 1]);
  assert.deepStrictEqual([tie.sa, tie.sb, tie.complete], [5, 5, true]);
});

test("sets: parcial sin terminar y tandas incompletas", () => {
  const r = Bracket.matchScore("sets", [2, 0, 1], [0, 2, undefined]);
  assert.deepStrictEqual([r.sa, r.sb, r.complete], [2, 2, false]);
  const bad = Bracket.matchScore("sets", [2, 2], [0, 1]);
  assert.deepStrictEqual([bad.sa, bad.invalid, bad.complete], [2, 1, false]);
});

test("compuesto: acumulado de cinco tandas (135 y 130)", () => {
  const r = Bracket.matchScore("total", [27, 28, 26, 27, 27], [26, 27, 27, 28, 22]);
  assert.deepStrictEqual([r.sa, r.sb, r.complete], [135, 130, true]);
  const partial = Bracket.matchScore("total", [27, 28], [26, undefined]);
  assert.deepStrictEqual([partial.sa, partial.sb, partial.complete], [55, 26, false]);
});

test("equipos (4 tandas): gana quien llega a 5 puntos de set y 4-4 queda para desempate", () => {
  const win = Bracket.matchScore("sets", [2, 2, 1, 2], [0, 0, 1, 0], { ends: 4 });
  assert.deepStrictEqual([win.sa, win.sb, win.complete], [5, 1, true]);
  const early = Bracket.matchScore("sets", [2, 2, 1, 0], [0, 0, 1, 2], { ends: 4 });
  assert.deepStrictEqual([early.sa, early.sb, early.complete], [5, 1, true]);
  assert.strictEqual(early.setsA.length, 3, "no cuenta la 4ª tanda tras llegar a 5");
  const tie = Bracket.matchScore("sets", [2, 0, 2, 0], [0, 2, 0, 2], { ends: 4 });
  assert.deepStrictEqual([tie.sa, tie.sb, tie.complete], [4, 4, true]);
  const open = Bracket.matchScore("sets", [2, 0, 2, 0], [0, 2, 0, 2]);
  assert.strictEqual(open.complete, false, "con 5 tandas por defecto aún falta la quinta");
});

test("equipos compuesto: acumulado de 4 tandas (equipo mixto) y de 5 (equipo en sala)", () => {
  const mixed = Bracket.matchScore("total", [38, 40, 39, 40], [37, 39, 40, 38], { ends: 4 });
  assert.deepStrictEqual([mixed.sa, mixed.sb, mixed.complete], [157, 154, true]);
  const short = Bracket.matchScore("total", [38, 40, 39], [37, 39, 40], { ends: 4 });
  assert.strictEqual(short.complete, false);
});

test("NFAA 5 manchas: 5 en el blanco, 4 en el azul, fallo fuera y cinco manchas en la hoja", () => {
  const f = Target.FACES.nfaa5;
  assert.strictEqual(f.spots.length, 5);
  assert.strictEqual(Target.scoreAt("nfaa5", 1, 0).label, "5X");
  assert.strictEqual(Target.scoreAt("nfaa5", 3, 0).label, "5");
  assert.strictEqual(Target.scoreAt("nfaa5", 6, 0).label, "4");
  assert.strictEqual(Target.scoreAt("nfaa5", 9, 0).label, "M");
  const corner = f.spots[1];
  const hit = Target.locate("nfaa5", corner.x + 1, corner.y);
  assert.deepStrictEqual([hit.label, hit.spot], ["5X", 1], "una flecha cerca de la esquina puntúa en esa mancha");
  assert.deepStrictEqual(Target.labelsFor("nfaa5"), ["5X", "5", "4", "M"]);
  // las flechas de una tanda se muestran de mayor a menor (la X antes que el 10, el fallo al final)
  assert.deepStrictEqual(Target.sortLabels(["8", "M", "10", "X", "9", "10"]), ["X", "10", "10", "9", "8", "M"]);
  assert.deepStrictEqual(Target.sortLabels(["4", "5", "5X", "M", "5"]), ["5X", "5", "5", "4", "M"]);
  // el aro X vale 5 y cuenta como X; varias flechas en la misma mancha no se anulan
  const st = Target.stats(["5X", "5", "4", "M", "5X"], 5);
  assert.deepStrictEqual([st.total, st.xs], [19, 2]);
  const same = [0, 0, 0].map(() => ({ label: "5", spot: 1 }));
  assert.deepStrictEqual(Target.resolveSpots("nfaa5", same).map((a) => a.label), ["5", "5", "5"]);
  assert.strictEqual(Target.FORMATS.nfaa.arrows, 60);
  assert.strictEqual(Target.styleOf("5", "nfaa5").name, "blanco");
  assert.strictEqual(Target.styleOf("4", "nfaa5").name, "azul");
});

test("3D: grupos I a IV, teclado 11-10-8-5-M y suma por zona", () => {
  assert.deepStrictEqual(Target.D3_GROUPS.map((g) => g.roman), ["I", "II", "III", "IV"]);
  assert.deepStrictEqual(Target.labelsFor("d3g1"), ["11", "10", "8", "5", "M"]);
  assert.strictEqual(Target.stats(["11", "10", "8", "5", "M"], 10).total, 34);
  assert.strictEqual(Target.styleOf("11", "d3g2").name, "centro exacto");
  assert.strictEqual(Target.styleOf("8", "d3g3").name, "zona vital");
  assert.deepStrictEqual(Target.FORMATS.d3.faces, ["d3g1", "d3g2", "d3g3", "d3g4"]);
});

console.log(`\n${passed} pruebas correctas, ${failures.length} con fallo`);
if (failures.length) process.exit(1);
