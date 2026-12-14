/* Lógica pura del cuadro de eliminatorias: clasificación, cabezas de serie, byes, marcadores y avance.
 * Sin DOM: se usa en el navegador (window.Bracket) y en node (pruebas.js).
 *
 * Regla importante: un hueco vacío solo es "bye" en la primera ronda.
 * En las siguientes significa "rival aún desconocido" (kind: "tbd"). */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Bracket = factory();
}(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  /* ---------- Clasificación y cabezas de serie ---------- */

  /* Orden: puntuación, dieces y equis (de mayor a menor). Si todo empata, se marca tie y se mantiene el orden de entrada. */
  function rankEntrants(rows) {
    const sorted = rows.filter((r) => !r.dns).sort((a, b) => b.score - a.score || b.tens - a.tens || b.xs - a.xs);
    let place = 0;
    return sorted.map((row, i) => {
      const prev = sorted[i - 1];
      const same = prev && prev.score === row.score && prev.tens === row.tens && prev.xs === row.xs;
      if (!same) place = i + 1;
      const next = sorted[i + 1];
      const tiesNext = next && next.score === row.score && next.tens === row.tens && next.xs === row.xs;
      return Object.assign({}, row, { place, tie: Boolean(same || tiesNext) });
    });
  }

  /* Colocación estándar de la WA: 1-N, ..., con 1 y 2 en mitades opuestas. */
  function seedOrder(size) {
    let order = [1, 2];
    while (order.length < size) {
      const n = order.length * 2;
      order = order.flatMap((s) => [s, n + 1 - s]);
    }
    return order;
  }

  function sizeFor(count) {
    let size = 2;
    while (size < count) size *= 2;
    return size;
  }

  function roundName(matchesInRound) {
    if (matchesInRound === 1) return "Final";
    if (matchesInRound === 2) return "1/2 final";
    return `1/${matchesInRound} de final`;
  }

  /* ---------- Resultado de un partido ---------- */

  const isNum = (v) => typeof v === "number" && !Number.isNaN(v);

  /* Gana quien tenga más; si empatan, la flecha de desempate; si vuelve a empatar, la más cercana al centro. */
  function decide(res) {
    if (!res || !isNum(res.sa) || !isNum(res.sb)) return { winner: null, state: "pendiente" };
    if (res.sa !== res.sb) return { winner: res.sa > res.sb ? "a" : "b", state: "jugado" };
    if (isNum(res.tba) && isNum(res.tbb)) {
      if (res.tba !== res.tbb) return { winner: res.tba > res.tbb ? "a" : "b", state: "desempate" };
      if (res.closer === "a" || res.closer === "b") return { winner: res.closer, state: "desempate" };
      return { winner: null, state: "empate-mas-cercana" };
    }
    return { winner: null, state: "empate" };
  }

  /* ---------- Marcador por tandas ----------
   * mode "sets" (recurvo y desnudo): se anotan los puntos de set de cada tanda (2 al que gana, 1 a cada uno si empatan, 0 al que pierde);
   *   los dos deben sumar 2 en cada tanda. Gana quien supera la mitad de los puntos posibles (6 con 5 tandas, 5 con 4) o, al acabar, quien tiene más;
   *   si empatan a la mitad, desempate.
   * mode "total" (compuesto): puntuación acumulada de todas las tandas.
   * cfg.ends: número de tandas (5 en individual; 4 en equipo y equipo mixto en recurvo; ver DATA.BRACKET_FORMATS).
   * ea y eb: en "sets", puntos de set de cada tanda; en "total", suma de las flechas de la tanda (undefined si aún no se ha tirado). */
  const DEFAULT_ENDS = 5;

  function matchScore(mode, ea, eb, cfg) {
    ea = ea || []; eb = eb || [];
    const ends = (cfg && cfg.ends) || DEFAULT_ENDS;
    const win = ends + 1;
    if (mode === "total") {
      const sum = (e) => e.reduce((t, v) => t + (isNum(v) ? v : 0), 0);
      let complete = true;
      for (let i = 0; i < ends; i++) if (!(isNum(ea[i]) && isNum(eb[i]))) complete = false;
      return { mode, sa: sum(ea.slice(0, ends)), sb: sum(eb.slice(0, ends)), setsA: [], setsB: [], complete };
    }
    const setsA = [], setsB = [];
    let ta = 0, tb = 0, invalid = null;
    for (let i = 0; i < ends; i++) {
      if (ta >= win || tb >= win) break;
      if (!(isNum(ea[i]) && isNum(eb[i]))) break;
      if (ea[i] + eb[i] !== 2) { invalid = i; break; }      // 2+0, 1+1 o 0+2: otra cosa no es posible
      setsA.push(ea[i]); setsB.push(eb[i]); ta += ea[i]; tb += eb[i];
    }
    return { mode, sa: ta, sb: tb, setsA, setsB, invalid, complete: ta >= win || tb >= win || setsA.length === ends };
  }

  /* ---------- Construcción del cuadro ---------- */

  const archerSlot = (seed, archer) => ({ kind: "archer", seed, archer });

  /* entrants: clasificados en orden de cabeza de serie (el primero es el 1). results: { idPartido: {pa, pb, sa, sb, tba, tbb, closer} }. */
  function build(entrants, results) {
    const count = entrants.length;
    if (count < 2) return { error: "Hacen falta al menos 2 arqueros para un cuadro.", count };
    const size = sizeFor(count);
    const rounds = [];
    const order = seedOrder(size);
    const dropped = [];

    const matchesOf = (r) => size / 2 ** (r + 1);
    for (let r = 0; r < Math.log2(size); r++) {
      const matches = [];
      for (let i = 0; i < matchesOf(r); i++) {
        const match = { id: `R${r}M${i}`, round: r, index: i, a: null, b: null, bye: false, winner: null, state: "pendiente", res: null };
        if (r === 0) {
          const sa = order[2 * i], sb = order[2 * i + 1];
          match.a = sa <= count ? archerSlot(sa, entrants[sa - 1]) : { kind: "bye" };
          match.b = sb <= count ? archerSlot(sb, entrants[sb - 1]) : { kind: "bye" };
          match.bye = match.a.kind === "bye" || match.b.kind === "bye";
        } else {
          const feed = (j) => {
            const prev = rounds[r - 1].matches[j];
            if (prev.winner) return prev[prev.winner];
            return { kind: "tbd", from: prev.id };
          };
          match.a = feed(2 * i);
          match.b = feed(2 * i + 1);
        }
        resolve(match, results, dropped);
        matches.push(match);
      }
      rounds.push({ name: roundName(matches.length), matches });
    }

    const bronze = buildBronze(rounds, results, dropped);
    const final = rounds[rounds.length - 1].matches[0];
    const podium = {
      gold: final.winner ? final[final.winner].archer : null,
      silver: final.winner ? final[final.winner === "a" ? "b" : "a"].archer : null,
      bronze: bronze && bronze.winner ? bronze[bronze.winner].archer : null,
    };
    return { size, count, rounds, bronze, podium, dropped };
  }

  /* Un partido se resuelve solo si hay dos arqueros; un bye avanza al otro sin jugar. */
  function resolve(match, results, dropped) {
    const aIs = match.a.kind === "archer", bIs = match.b.kind === "archer";
    if (match.bye) {
      if (results && results[match.id]) dropped.push(match.id);     // un marcador viejo en un partido que ahora es bye
      match.winner = aIs ? "a" : "b";
      match.state = "bye";
      return;
    }
    if (!(aIs && bIs)) return;
    const saved = results && results[match.id];
    if (!saved) return;
    if (saved.pa !== match.a.archer.id || saved.pb !== match.b.archer.id) {
      dropped.push(match.id);                       // los rivales cambiaron: el marcador ya no vale
      return;
    }
    match.res = saved;
    const outcome = decide(saved);
    match.winner = outcome.winner;
    match.state = outcome.state;
  }

  /* Bronce: perdedores de las semifinales. Con un bye en la semifinal solo hay un perdedor y no hay partido. */
  function buildBronze(rounds, results, dropped) {
    if (rounds.length < 2) return null;
    const semis = rounds[rounds.length - 2].matches;
    const bronze = { id: "BRONCE", round: rounds.length - 1, index: 1, a: null, b: null, bye: false, winner: null, state: "pendiente", res: null };
    const loser = (m) => {
      if (!m.winner) return { kind: "tbd", from: m.id };
      if (m.bye) return { kind: "none" };
      return m[m.winner === "a" ? "b" : "a"];
    };
    bronze.a = loser(semis[0]);
    bronze.b = loser(semis[1]);
    const noA = bronze.a.kind === "none", noB = bronze.b.kind === "none";
    if (noA || noB) {
      bronze.state = "sin-partido";
      const other = noA ? bronze.b : bronze.a;
      if (other.kind === "archer") bronze.winner = noA ? "b" : "a";
      return bronze;
    }
    resolve(bronze, results, dropped);
    return bronze;
  }

  /* ---------- Edición de marcadores ---------- */

  /* Devuelve unos resultados nuevos con el marcador del partido (guarda los rivales para detectar cambios). */
  function setResult(results, match, data) {
    const next = Object.assign({}, results);
    next[match.id] = Object.assign({ pa: match.a.archer.id, pb: match.b.archer.id }, data);
    return next;
  }

  function clearResult(results, matchId) {
    const next = Object.assign({}, results);
    delete next[matchId];
    return next;
  }

  return { rankEntrants, seedOrder, sizeFor, roundName, decide, matchScore, build, setResult, clearResult };
}));
