/* Archery Performance Analytics - prototipo del frontal.
 * Datos ficticios y sin servidor: todo vive en memoria y "Reiniciar demo" vuelve al punto de partida.
 * Secciones: utilidades, estado, ficha, acceso, registrar tirada, mis tiradas, juez, administración, arranque. */
"use strict";

/* ====================================================================
 * Utilidades
 * ==================================================================== */
const $ = (selector, root = document) => root.querySelector(selector);
const pad = (n) => String(n).padStart(2, "0");
const clone = (value) => JSON.parse(JSON.stringify(value));
const mean = (values) => values.reduce((a, b) => a + b, 0) / values.length;

const ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
const esc = (value) => String(value).replace(/[&<>"']/g, (c) => ESC[c]);

/* Números con coma decimal; signo explícito si se pide. */
function num(value, decimals = 0, signed = false) {
  const text = Number(value).toLocaleString("es-ES", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
  return signed && value > 0 ? `+${text}` : text;
}

function todayIso() {
  const d = new Date();
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function nowLabel() {
  const d = new Date();
  return `${todayIso()} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

const dmy = (iso) => (iso ? iso.split("-").reverse().join("-") : "sin fecha");
const shortDate = (iso) => iso.slice(5).split("-").reverse().join("-");

function addMonths(iso, months) {
  const d = new Date(`${iso}T12:00:00`);
  d.setMonth(d.getMonth() + months);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function addDays(iso, n) {
  const d = new Date(`${iso}T12:00:00`);
  d.setDate(d.getDate() + n);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function daysUntil(iso) {
  return Math.round((new Date(`${iso}T12:00:00`) - new Date(`${todayIso()}T12:00:00`)) / 86400000);
}

const ordinal = (n) => `${n}º`;

function announce(text) {
  const live = $("#live");
  live.textContent = "";
  setTimeout(() => { live.textContent = text; }, 30);
}

function tag(text, kind) { return `<span class="tag tag-${kind}">${esc(text)}</span>`; }
function msg(text, kind = "info") { return `<p class="msg msg-${kind}">${text}</p>`; }

/* Cuerpo de las opciones de un <select>. */
/* Todos los desplegables van en orden alfabético (los números, en su orden natural); la opción vacía, si la hay, va primero. */
const COLLATOR = new Intl.Collator("es", { numeric: true, sensitivity: "base" });
function sortedOptions(list) {
  const blank = list.filter(([value]) => value === "" || value === null);
  const rest = list.filter(([value]) => !(value === "" || value === null));
  return blank.concat(rest.sort((a, b) => COLLATOR.compare(String(a[1]), String(b[1]))));
}

function options(list, selected) {
  return sortedOptions(list).map(([value, label]) => `<option value="${esc(value)}"${String(value) === String(selected) ? " selected" : ""}>${esc(label)}</option>`).join("");
}

/* ====================================================================
 * Estado
 * ==================================================================== */
const MENUS = {
  archer: [["sheet", "Mi ficha"], ["register", "Registrar tirada"], ["sessions", "Mis tiradas"], ["calendar", "Calendario"], ["upload", "Subir competición"], ["timer", "Cronómetro"], ["notes", "Avisos"], ["access", "Mi acceso"], ["rules", "Asistente del reglamento"]],
  coach: [["coach", "Mis arqueros"], ["rules", "Asistente del reglamento"]],
  judge: [["classification", "Clasificación"], ["bracket", "Eliminatorias"], ["log", "Registro de la competición"], ["acta", "Acta"], ["rules", "Asistente del reglamento"]],
  admin: [["duplicates", "Duplicados"], ["pdf", "Carga de PDF"], ["caladmin", "Calendario"], ["uploads", "Archivos subidos"], ["clubs", "Alias de club"], ["audit", "Registro de cambios"]],
};

let state = freshState();

function buildSessions() {
  return DATA.SESSIONS.map((spec) => {
    const format = Target.FORMATS[spec.format];
    let ends = Target.simulateEnds(spec.format, {
      face: spec.face, perEnd: spec.perEnd, arrows: spec.arrows, sigmaCm: spec.sigma, seed: spec.seed, extraArrows: spec.extraArrows,
    });
    const perEnd = format.perEnd || spec.perEnd;
    if (spec.limit) {                       // tirada incompleta: se corta en el número de flechas indicado
      const arrows = ends.flatMap((e) => e.arrows).slice(0, spec.limit);
      ends = [];
      for (let i = 0; i < arrows.length; i += perEnd) ends.push({ extra: false, arrows: arrows.slice(i, i + perEnd) });
    }
    return { id: spec.id, archer: spec.archer, date: spec.date, distance: spec.distance, format: spec.format, face: format.face || spec.face, perEnd, ends };
  });
}

const defaultDistance = (format) => (format === "wa70" ? 70 : 18);
const distanceText = (m) => (m ? ` · ${m} m` : "");

/* Selector de distancia: tiradas por un lado; entrenamiento y especiales por otro. */
function distanceSelect(id, current, disabled) {
  const opt = (m) => `<option value="${m}"${Number(current) === m ? " selected" : ""}>${m} m</option>`;
  return `<select id="${id}" data-change="reg-distance"${disabled ? " disabled" : ""}><optgroup label="Entrenamiento y especiales">${DATA.DISTANCES.special.slice().sort((a, b) => a - b).map(opt).join("")}</optgroup><optgroup label="Tiradas">${DATA.DISTANCES.rounds.slice().sort((a, b) => a - b).map(opt).join("")}</optgroup></select>`;
}

function newRegister(prev) {
  return {
    distance: prev ? prev.distance : 18,
    format: prev ? prev.format : "wa18", face: prev ? Target.FORMATS[prev.format].face || "wa18" : "wa18", perEnd: 3, date: todayIso(), mode: prev ? prev.mode : "keypad",
    ends: [], current: [], extraMode: false, last: null,
  };
}

function freshState(keep) {
  return {
    user: keep ? keep.user : null, profile: keep ? keep.profile : null, view: keep ? keep.view : null,
    consents: clone(DATA.CONSENTS), nextConsentId: 100,
    sessions: buildSessions(), nextSessionId: 100, notes: [], nextNoteId: 1, nextUploadId: 1,
    timer: newTimer(),
    sheetSel: {},
    reg: newRegister(), regError: null,
    mine: { order: "date-desc", filter: "all", viewing: null },
    notice: {},
    coachTab: "requests", coachForm: "",
    judge: { group: "RH", encounter: "individual", team: "RH", mixed: "R", sort: "place", dns: {}, results: { RH: {}, RM: {}, CH: {}, CM: {} },
             log: { starts: {}, training: [], entries: [], suspension: null, hasBracket: true }, actaTab: "data", acta: newActa() },
    admin: { duplicates: clone(DATA.DUPLICATES), aliases: clone(DATA.CLUB_ALIASES), uploads: clone(DATA.UPLOADS), pdfFiles: [], pdfLog: [], preview: null,
             events: DATA.EVENTS_FUTURE.map((e) => Object.assign({}, e, { date: addDays(todayIso(), e.days) })), pending: [], nextEventId: 1 },
    rulesQuestion: DATA.RULES_EXAMPLES[0], rulesAsked: false,
    audit: clone(DATA.AUDIT_START),
  };
}

function audit(text) {
  state.audit.unshift({ at: nowLabel(), who: state.user || "sistema", text });
}

const profiles = () => DATA.USERS[state.user].profiles;
const myArcherId = () => DATA.USERS[state.user].archerId;

function setNotice(key, text, kind = "info") { state.notice[key] = { text, kind }; }
let lastShown = {};      // avisos ya mostrados: si otra pestaña fuerza un redibujado, se vuelven a mostrar
function takeNotice(key) {
  const n = state.notice[key];
  if (n) lastShown[key] = n;
  delete state.notice[key];
  return n ? msg(esc(n.text), n.kind) : "";
}

/* ====================================================================
 * Ficha del arquero
 * ==================================================================== */
const TYPE_NAMES = { outdoor: "aire libre", indoor: "sala", field: "campo", "3d": "3D" };
const compById = (id) => DATA.COMPETITIONS.find((c) => c.id === id);

/* Resultados del arquero, de más antiguo a más reciente. */
function archerResults(archerId) {
  const archer = DATA.ARCHERS[archerId];
  return archer.results.map(([comp, scores, position, groupSize, gap]) => {
    const c = compById(comp);
    const rounds = scores.length, total = scores.reduce((a, b) => a + b, 0);
    // perRound es la media de las rondas (para la gráfica y la previsión); scores guarda cada ronda
    return { comp: c, scores, perRound: Math.round((total / rounds) * 10) / 10, rounds, total, position, groupSize, gap, partial: rounds < c.planned };
  }).sort((a, b) => a.comp.date.localeCompare(b.comp.date));
}

function sheetSelection(archerId) {
  const results = archerResults(archerId);
  if (!state.sheetSel[archerId]) {
    const last = results[results.length - 1];
    state.sheetSel[archerId] = { comp: last.comp.id, rounds: last.comp.planned, order: "number" };
  }
  return state.sheetSel[archerId];
}

/* Entrenamientos comparables con una modalidad: aire libre con el formato de 70 m (ronda de 36 flechas) y sala con el de 18 m (ronda de 30); también los libres a esa distancia. */
const ROUND_ARROWS = { outdoor: { format: "wa70", arrows: 36, label: "aire libre (70 m)" }, indoor: { format: "wa18", arrows: 30, label: "sala (18 m)" } };
const PERIODS = [["all", "Todas las temporadas"], ["season", "Última temporada (año natural)"], ["6m", "Últimos 6 meses"], ["3m", "Últimos 3 meses"]];

function periodCutoff(period, lastDate) {
  if (period === "all" || !lastDate) return "";
  if (period === "season") return `${lastDate.slice(0, 4)}-01-01`;
  const d = new Date(`${lastDate}T00:00:00Z`);
  d.setUTCMonth(d.getUTCMonth() - (period === "6m" ? 6 : 3));
  return d.toISOString().slice(0, 10);
}

/* Parte oficial de una tirada propia: flechas y puntos (las tandas extra no cuentan). */
function officialPoints(session) {
  const labels = Target.officialEnds(session).flatMap((e) => e.arrows.map((a) => a.label));
  return { arrows: labels.length, points: Target.stats(labels, 10).total };
}

function trainingPoints(archerId, type) {
  const spec = ROUND_ARROWS[type];
  // Formato oficial, o entrenamiento libre a la distancia de esa modalidad (70 m aire libre, 18 m sala)
  const dist = spec.format === "wa70" ? 70 : 18;
  return state.sessions.filter((s) => s.archer === archerId && (s.format === spec.format || (s.format === "free" && Number(s.distance) === dist))).map((s) => {
    const o = officialPoints(s);
    return o.arrows ? { id: s.id, date: s.date, perRound: Math.round((o.points / o.arrows) * spec.arrows) } : null;
  }).filter(Boolean).sort((a, b) => a.date.localeCompare(b.date));
}

/* Puntuación esperada: media de las tiradas anteriores de aire libre con todas sus rondas. */
function forecast(results, selected, rounds) {
  if (selected.comp.type !== "outdoor") return { kind: "not-outdoor" };
  const previous = results.filter((r) => r.comp.type === "outdoor" && r.comp.date < selected.comp.date);
  const complete = previous.filter((r) => !r.partial);
  if (!complete.length) return { kind: "none", previous, complete };
  const perRound = mean(complete.map((r) => r.perRound));
  const range = DATA.PER_ROUND_RANGE;
  return {
    kind: "ok", previous, complete, perRound, range, reliable: complete.length > DATA.LOW_HISTORY,
    expected: Math.round(perRound * rounds),
    low: Math.round(Math.max(0, rounds * (perRound - range))),
    high: Math.round(rounds * (perRound + range)),
  };
}

function rotate(list, shift) { return list.map((_, i) => list[(i + shift) % list.length]); }

function renderSheet(archerId) {
  const archer = DATA.ARCHERS[archerId];
  const results = archerResults(archerId);
  const sel = sheetSelection(archerId);
  const selected = results.find((r) => r.comp.id === sel.comp) || results[results.length - 1];
  const fc = forecast(results, selected, Number(sel.rounds));
  const sameTypeAll = results.filter((r) => r.comp.type === selected.comp.type);   // evolución de la misma modalidad
  const own = archerId === myArcherId() && state.profile === "archer";
  const canTrain = own && Boolean(ROUND_ARROWS[selected.comp.type]);
  const cutoff = periodCutoff(sel.period || "all", sameTypeAll.length ? sameTypeAll[sameTypeAll.length - 1].comp.date : "");
  const sameType = sameTypeAll.filter((r) => r.comp.date >= cutoff);
  const trains = canTrain && (sel.withTraining || "yes") === "yes" ? trainingPoints(archerId, selected.comp.type).filter((t) => t.date >= cutoff) : [];
  const typeName = TYPE_NAMES[selected.comp.type] || selected.comp.type;
  // La gráfica muestra la suma de las rondas elegidas en el desplegable (media por ronda × rondas)
  const k = Number(sel.rounds) || 1;
  const sc = (v) => Math.round(v * k * 10) / 10;
  const unit = k === 1 ? "por ronda" : `en ${k} rondas`;
  const fcK = fc.kind === "ok" ? Object.assign({}, fc, { perRound: sc(fc.perRound), range: sc(fc.range) }) : fc;
  const pointsK = sameType.map((p) => Object.assign({}, p, { perRound: sc(p.perRound) }));
  const trainsK = trains.map((t) => Object.assign({}, t, { perRound: sc(t.perRound) }));

  const compOptions = results.map((r) => [r.comp.id, `${r.comp.name} (${dmy(r.comp.date)})`]);
  let html = `
    <div class="card">
      <div class="controls">
        <div><label for="sel-comp-${archerId}">Competición</label>
          <select id="sel-comp-${archerId}" data-change="sheet-comp" data-archer="${archerId}">${options(compOptions, selected.comp.id)}</select></div>
        <div><label for="sel-rounds-${archerId}">Rondas previstas</label>
          <select id="sel-rounds-${archerId}" data-change="sheet-rounds" data-archer="${archerId}">${options([[1, "1 ronda"], [2, "2 rondas"]], sel.rounds)}</select></div>
      </div>
      <p class="muted small-text">${esc(archer.group)} · ${esc(archer.club)} · ${esc(archerId)}</p>
    </div>`;

  /* Avisos */
  let warnings = "";
  if (selected.partial) {
    warnings += msg(`<strong>⚠ Posible ronda a medias.</strong> Este resultado tiene ${selected.rounds} de las ${selected.comp.planned} rondas previstas en la competición. La puntuación sigue contando, pero no entra en el cálculo del rango. El listado no dice si fue una retirada o un resultado bajo.`, "warn");
  }
  if (fc.kind === "ok" && !fc.reliable) {
    warnings += msg(`<strong>⚠ Pocos resultados previos (${fc.complete.length}).</strong> El rango es poco fiable.`, "warn");
  }
  if (fc.kind === "none") {
    warnings += msg("<strong>ⓘ Sin resultados previos de aire libre con todas sus rondas:</strong> todavía no hay puntuación esperada.", "info");
  }
  if (fc.kind === "ok" && fc.previous.length > fc.complete.length) {
    warnings += msg(`ⓘ ${fc.previous.length - fc.complete.length} resultado(s) previo(s) a medias no se han usado para calcular la media.`, "info");
  }
  html += warnings;

  /* Cuatro cifras */
  const posNote = selected.gap === 0 ? "Primero de su grupo" : `A ${num(selected.gap)} puntos del primero`;
  let diffKpi = `<div class="kpi"><div class="label">Diferencia con su media</div><div class="value">—</div><div class="note">Se calcula con aire libre</div></div>`;
  let expKpi = `<div class="kpi"><div class="label">Puntuación esperada</div><div class="value">—</div><div class="note">${fc.kind === "not-outdoor" ? "Solo se calcula con aire libre" : "Sin datos previos"}</div></div>`;
  if (fc.kind === "ok") {
    const diff = selected.perRound - fc.perRound;
    const sign = diff > 0.05 ? "▲" : diff < -0.05 ? "▼" : "=";
    diffKpi = `<div class="kpi"><div class="label">Diferencia con su media</div><div class="value">${sign} ${num(diff, 1, true)}</div><div class="note">por ronda; su media previa es ${num(fc.perRound, 1)}</div></div>`;
    expKpi = `<div class="kpi"><div class="label">Puntuación esperada</div><div class="value">${num(fc.expected)}</div><div class="note">rango ${num(fc.low)}–${num(fc.high)} (${sel.rounds} ${Number(sel.rounds) === 1 ? "ronda" : "rondas"})${fc.reliable ? "" : " · poco fiable"}</div></div>`;
  }
  html += `
    <div class="grid cols-4">
      <div class="kpi"><div class="label">Posición</div><div class="value">${ordinal(selected.position)} de ${selected.groupSize}</div><div class="note">${posNote}</div></div>
      <div class="kpi"><div class="label">Puntuación</div><div class="value">${num(selected.total)}</div><div class="note">${selected.rounds} ${selected.rounds === 1 ? "ronda" : "rondas"}: ${selected.scores.join(" + ")} · media ${num(selected.perRound, 1)} por ronda</div></div>
      ${expKpi}
      ${diffKpi}
    </div>`;

  /* Evolución y esperada */
  html += `<div class="grid cols-2" style="margin-top:14px">`;
  const chartControls = `<div class="controls"><div><label for="sel-period-${archerId}">Periodo</label><select id="sel-period-${archerId}" data-change="sheet-period" data-archer="${archerId}">${options(PERIODS, sel.period || "all")}</select></div>`
    + (canTrain ? `<div><label for="sel-train-${archerId}">Mis entrenamientos</label><select id="sel-train-${archerId}" data-change="sheet-train" data-archer="${archerId}">${options([["no", "No mostrarlos"], ["yes", "Mostrarlos junto con las tiradas"]], sel.withTraining || "yes")}</select></div>` : "") + `</div>`;
  const trainNote = trains.length ? `<p class="muted small-text">■ Entrenamientos de ${ROUND_ARROWS[selected.comp.type].label}: media por flecha de la parte oficial × ${ROUND_ARROWS[selected.comp.type].arrows} flechas, para compararla con las rondas elegidas. Solo tú ves tus entrenamientos.</p>` : (canTrain && (sel.withTraining || "yes") === "yes" ? msg("No hay entrenamientos de este formato en el periodo elegido.", "info") : "");
  html += `<div class="card chart"><h2>Evolución de la liga de ${typeName}</h2><p class="muted small-text">Puntuación ${unit} de las competiciones de ${typeName} (se cambia con «Rondas previstas»; una competición a medias se estima con su media por ronda). ◆ marca una ronda a medias. Toca un punto para ver esa competición.${fc.kind === "ok" ? " La banda es el rango esperado para la tirada elegida." : ""}</p>${chartControls}${evolutionChart(pointsK, selected, fcK, typeName, archerId, trainsK, unit)}${trainNote}${evolutionTable(pointsK, trainsK, unit)}</div>`;
  html += `<div class="card chart"><h2>Puntuación esperada</h2>${expectedBar(selected, fc, Number(sel.rounds))}</div>`;
  html += `</div>`;

  /* Dianas */
  html += renderTargets(archerId, selected, sel);
  return html;
}

function evolutionChart(points, selected, fc, typeName, archerId, trains = [], unit = "por ronda") {
  if (!points.length && !trains.length) return msg(`Sin resultados de ${typeName} en este periodo.`, "info");
  const [W, H, L, R, T, B] = [640, 250, 46, 20, 18, 42];
  const values = points.map((p) => p.perRound).concat(trains.map((t) => t.perRound));
  if (fc.kind === "ok") values.push(fc.perRound - fc.range, fc.perRound + fc.range);
  const lo = Math.floor((Math.min(...values) - 10) / 10) * 10;
  const hi = Math.ceil((Math.max(...values) + 10) / 10) * 10;
  const dayNum = (iso) => Date.parse(`${iso}T00:00:00Z`) / 86400000;      // con entrenamientos el eje es el tiempo; sin ellos, una posición por competición
  const dates = points.map((p) => dayNum(p.comp.date)).concat(trains.map((t) => dayNum(t.date)));
  const d0 = Math.min(...dates), d1 = Math.max(...dates);
  const x = (i) => (trains.length ? L + 18 + ((dayNum(points[i].comp.date) - d0) * (W - L - R - 36)) / Math.max(d1 - d0, 1) : L + 18 + (i * (W - L - R - 36)) / Math.max(points.length - 1, 1));
  const xt = (t) => L + 18 + ((dayNum(t.date) - d0) * (W - L - R - 36)) / Math.max(d1 - d0, 1);
  const y = (v) => T + ((hi - v) * (H - T - B)) / (hi - lo);
  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Evolución de la puntuación ${unit} en ${typeName}">`;
  for (let g = lo; g <= hi; g += 20) svg += `<line x1="${L}" x2="${W - R}" y1="${y(g)}" y2="${y(g)}" stroke="#dfe4ea"/><text x="${L - 6}" y="${y(g) + 4}" font-size="13" text-anchor="end">${g}</text>`;
  if (fc.kind === "ok") {
    svg += `<rect x="${L}" y="${y(fc.perRound + fc.range)}" width="${W - L - R}" height="${y(fc.perRound - fc.range) - y(fc.perRound + fc.range)}" fill="#dbe7f7" stroke="#264f8c" stroke-dasharray="5 4"/>`;
    svg += `<line x1="${L}" x2="${W - R}" y1="${y(fc.perRound)}" y2="${y(fc.perRound)}" stroke="#264f8c" stroke-width="1.5"/>`;
    svg += `<text x="${L + 6}" y="${y(fc.perRound + fc.range) - 5}" font-size="13" fill="#264f8c">rango esperado</text>`;
  }
  if (trains.length > 1) svg += `<polyline fill="none" stroke="#7a4fb3" stroke-width="1.5" stroke-dasharray="4 3" points="${trains.map((t) => `${xt(t)},${y(t.perRound)}`).join(" ")}"/>`;
  trains.forEach((t) => {
    svg += `<g><title>Entrenamiento ${dmy(t.date)}: ${t.perRound} ${unit}</title><rect x="${xt(t) - 5}" y="${y(t.perRound) - 5}" width="10" height="10" fill="#fff" stroke="#7a4fb3" stroke-width="2.5"/></g>`;
  });
  svg += `<polyline fill="none" stroke="#1f5f4a" stroke-width="2" points="${points.map((p, i) => `${x(i)},${y(p.perRound)}`).join(" ")}"/>`;
  let lastLabelX = -99;
  points.forEach((p, i) => {
    const cx = x(i), cy = y(p.perRound), isSel = p.comp.id === selected.comp.id;
    const mark = p.partial
      ? `<path d="M${cx},${cy - 7} L${cx + 7},${cy} L${cx},${cy + 7} L${cx - 7},${cy} Z" fill="#fff" stroke="#8a5a00" stroke-width="2.5"/>`
      : `<circle cx="${cx}" cy="${cy}" r="5" fill="#1f5f4a"/>`;
    svg += `<g class="pt" data-act="sheet-pick" data-archer="${archerId}" data-comp="${p.comp.id}" tabindex="0" role="button" aria-label="Ver ${esc(p.comp.name)}" style="cursor:pointer"><circle cx="${cx}" cy="${cy}" r="18" fill="transparent"/>${mark}</g>`;
    if (isSel) svg += `<circle cx="${cx}" cy="${cy}" r="11" fill="none" stroke="#17202b" stroke-width="2.5"/>`;
    svg += `<text x="${cx}" y="${cy - 14}" font-size="13" text-anchor="middle" font-weight="${isSel ? 700 : 400}">${p.perRound}</text>`;
    if (!trains.length || cx - lastLabelX >= 46 || isSel) { svg += `<text x="${cx}" y="${H - 22}" font-size="13" text-anchor="middle">${shortDate(p.comp.date)}</text>`; lastLabelX = cx; }
    svg += `<text x="${cx}" y="${H - 8}" font-size="12" text-anchor="middle" fill="#566475">${isSel ? "▲ elegida" : ""}</text>`;
  });
  return svg + `</svg>`;
}

function evolutionTable(points, trains = [], unit = "por ronda") {
  const all = points.map((p) => ({ date: p.comp.date, name: p.comp.name, perRound: p.perRound, state: p.partial ? "◆ a medias" : "completa" }))
    .concat(trains.map((t) => ({ date: t.date, name: "Entrenamiento", perRound: t.perRound, state: "normalizado a las rondas elegidas" }))).sort((a, b) => a.date.localeCompare(b.date));
  const rows = all.map((p) => `<tr><td>${dmy(p.date)}</td><td>${esc(p.name)}</td><td class="num">${p.perRound}</td><td>${p.state}</td></tr>`).join("");
  return `<details><summary>Ver como tabla</summary><div class="table-wrap"><table><thead><tr><th>Fecha</th><th>Competición</th><th class="num">Puntos ${unit}</th><th>Estado</th></tr></thead><tbody>${rows}</tbody></table></div></details>`;
}

function expectedBar(selected, fc, rounds) {
  if (fc.kind === "not-outdoor") return msg("La puntuación esperada se calcula solo con aire libre. En esta competición se muestran posición y puntuación.", "info");
  if (fc.kind === "none") return msg("Sin resultados previos de aire libre completos: no hay media para estimar.", "info");
  /* Un resultado a medias no se compara con el rango de las rondas previstas: se muestra aparte. */
  const actual = selected.partial ? null : selected.total;
  const lo = Math.min(fc.low, actual ?? fc.low) - 40, hi = Math.max(fc.high, actual ?? fc.high) + 40;
  const [W, H, L, R] = [640, 130, 20, 20];
  const x = (v) => L + ((v - lo) * (W - L - R)) / (hi - lo);
  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Puntuación esperada ${fc.expected}, rango ${fc.low} a ${fc.high}${actual != null ? `, real ${actual}` : ""}">`;
  svg += `<rect x="${x(fc.low)}" y="40" width="${x(fc.high) - x(fc.low)}" height="30" fill="#dbe7f7" stroke="#264f8c" stroke-width="2"/>`;
  svg += `<line x1="${x(fc.expected)}" x2="${x(fc.expected)}" y1="34" y2="76" stroke="#264f8c" stroke-width="3"/>`;
  svg += `<text x="${x(fc.low)}" y="94" font-size="14" text-anchor="middle">${fc.low}</text>`;
  svg += `<text x="${x(fc.high)}" y="94" font-size="14" text-anchor="middle">${fc.high}</text>`;
  svg += `<text x="${x(fc.expected)}" y="112" font-size="14" font-weight="700" text-anchor="middle">esperada ${fc.expected}</text>`;
  if (actual != null) svg += `<path d="M${x(actual)},38 l-8,-14 h16 z" fill="#17202b"/><text x="${x(actual)}" y="14" font-size="14" font-weight="700" text-anchor="middle">real ${actual}</text>`;
  svg += `</svg>`;
  const basis = `Media previa de ${num(fc.perRound, 1)} por ronda × ${rounds} ${rounds === 1 ? "ronda" : "rondas"}, ±${num(fc.range, 1)} por ronda.`;
  if (actual == null) {
    return `${svg}<p>${tag("◆ Resultado a medias", "warn")} <span class="muted small-text">${selected.rounds} ronda de ${selected.comp.planned} previstas: no se compara con el rango de ${rounds} rondas. Por ronda hizo ${num(selected.perRound)} frente a una media de ${num(fc.perRound, 1)}. ${basis}</span></p>`;
  }
  const inside = actual >= fc.low && actual <= fc.high;
  const verdict = inside ? tag("✔ Dentro del rango", "good") : tag(actual > fc.high ? "▲ Por encima del rango" : "▼ Por debajo del rango", "warn");
  return `${svg}<p>${verdict} <span class="muted small-text">${basis}</span></p>`;
}

function renderTargets(archerId, selected, sel) {
  if (selected.comp.type !== "3d") {
    return `<div class="card"><h2>Dianas</h2>${msg("Sin datos por diana: en aire libre y sala solo hay totales por ronda. Las dianas se muestran en campo y 3D.", "info")}</div>`;
  }
  const archer = DATA.ARCHERS[archerId];
  if (!archer.results.some((r) => r[0] === selected.comp.id)) return "";
  const diffs = rotate(DATA.TARGET_DIFFS, archer.shift).map((diff, i) => ({ n: i + 1, diff }));
  const byDiff = diffs.slice().sort((a, b) => b.diff - a.diff);
  const best = new Set(byDiff.slice(0, 3).map((d) => d.n));
  const worst = new Set(byDiff.slice(-3).map((d) => d.n));
  const shown = sel.order === "best" ? byDiff : sel.order === "worst" ? byDiff.slice().reverse() : diffs;
  const maxAbs = 2;
  const rows = shown.map((d) => {
    const w = Math.min(Math.abs(d.diff) / maxAbs, 1) * 50;
    const up = d.diff >= 0;
    const fill = `<span class="fill ${up ? "up" : "down"}" style="${up ? `left:50%;width:${w}%` : `right:50%;width:${w}%`}"></span>`;
    const mark = best.has(d.n) ? " · mejor" : worst.has(d.n) ? " · peor" : "";
    return `<div class="bar-row ${best.has(d.n) ? "top3" : ""} ${worst.has(d.n) ? "low3" : ""}"><span class="name">Diana ${d.n}</span><span class="track" style="border-left:0;background:linear-gradient(90deg,#f1f3f6 49.6%,#2d3846 49.6%,#2d3846 50.4%,#f1f3f6 50.4%)">${fill}</span><span class="num">${d.diff >= 0 ? "▲" : "▼"} ${num(d.diff, 1, true)}${mark}</span></div>`;
  }).join("");
  return `<div class="card"><h2>Dianas frente al grupo</h2>
    <p class="muted small-text">▲ por encima del grupo; ▼ rayado, por debajo. Las tres mejores y las tres peores llevan texto.</p>
    <div class="controls"><div><label for="sel-order-${archerId}">Orden de dianas</label>
      <select id="sel-order-${archerId}" data-change="sheet-order" data-archer="${archerId}">${options([["number", "Por número de diana"], ["best", "Mejores primero"], ["worst", "Peores primero"]], sel.order)}</select></div></div>
    <div class="bar-list" style="margin-top:10px">${rows}</div></div>`;
}

/* ====================================================================
 * Acceso y consentimiento (arquero y entrenador)
 * ==================================================================== */
const isExpired = (c) => c.status === "granted" && c.expires < todayIso();
const isActive = (c) => c.status === "granted" && !isExpired(c);
const coachLabel = (coach) => DATA.COACH_LABELS[coach] || coach;

/* Cómo ve el entrenador a cada arquero: su alias, o el nombre si el arquero lo ha compartido, o el código. */
function coachArcherLabel(archerId, coach = state.user) {
  const c = state.consents.find((x) => x.archer === archerId && x.coach === coach && (x.status === "granted" || x.status === "pending"));
  if (c && c.alias) return c.alias;
  if (c && c.shareName && DATA.ARCHERS[archerId].name) return DATA.ARCHERS[archerId].name;
  return archerId;
}

/* Cupo del entrenador: solicitudes pendientes y accesos vigentes. */
const coachSlots = (coach) => state.consents.filter((c) => c.coach === coach && (c.status === "pending" || isActive(c))).length;

function consentTag(c) {
  if (c.status === "pending") return tag("⏳ Pendiente", "warn");
  if (isActive(c)) return tag("✔ Concedido", "good");
  if (isExpired(c)) return tag("⌛ Caducado", "bad");
  if (c.status === "denied") return tag("✖ Denegado", "bad");
  return tag("⊘ Retirado", "neutral");
}

function renderAccess() {
  const id = myArcherId();
  const mine = state.consents.filter((c) => c.archer === id);
  const pending = mine.filter((c) => c.status === "pending");
  const granted = mine.filter((c) => c.status === "granted");
  const history = mine.filter((c) => c.status === "denied" || c.status === "revoked");
  let html = `<div class="page-head"><h1>Mi acceso</h1><p class="muted">Aquí decides quién ve tu ficha. Un entrenador solo la ve con tu consentimiento, que caduca a los ${DATA.CONSENT_MONTHS} meses y puedes retirar cuando quieras.</p></div>`;
  html += takeNotice("access");
  html += `<div class="card"><h2>Tu código privado</h2><p class="muted small-text">Compártelo solo con el entrenador que quieras. Con el código puede pedir acceso, pero no ve nada hasta que aceptes.</p>
    <span class="code-box" aria-label="Código privado">${esc(DATA.ARCHERS[id].code)}</span></div>`;

  html += `<div class="card"><h2>Solicitudes pendientes (${pending.length})</h2>`;
  html += pending.length ? `<ul class="list">${pending.map((c) => {
    const guard = c.guardian ? `<br><span class="muted small-text">Eres menor: hace falta tu aceptación y la de tu padre, madre o tutor. Tutor: ${c.guardian === "granted" ? "✔ aceptada" : "⏳ pendiente"}. Tú: ${c.archerOk ? "✔ aceptada" : "⏳ pendiente"}.</span>` : "";
    const demoGuard = c.guardian === "pending" ? `<button class="btn small" data-act="guardian-accept" data-id="${c.id}">Simular aceptación del tutor (solo demo)</button>` : "";
    const mineBtns = c.archerOk ? "" : `<button class="btn primary small" data-act="consent-accept" data-id="${c.id}">Aceptar</button>
      <button class="btn small" data-act="consent-accept-name" data-id="${c.id}">Aceptar y compartir mi nombre</button>
      <button class="btn danger small" data-act="consent-deny" data-id="${c.id}">Denegar</button>`;
    return `<li><span><strong>${esc(coachLabel(c.coach))}</strong> ${consentTag(c)}<br><span class="muted small-text">Pedida el ${dmy(c.requested)}</span>${guard}</span>
      <span class="btn-row" style="margin:0">${mineBtns}${demoGuard}</span></li>`;
  }).join("")}</ul>` : `<p class="muted">No hay solicitudes pendientes.</p>`;
  html += `</div>`;

  html += `<div class="card"><h2>Con acceso (${granted.length})</h2>`;
  html += granted.length ? `<ul class="list">${granted.map((c) => {
    const left = daysUntil(c.expires);
    const note = isExpired(c) ? `Caducó el ${dmy(c.expires)}: no ve tu ficha hasta que lo renueves.` : left <= 30 ? `⚠ Caduca el ${dmy(c.expires)} (en ${left} días).` : `Vigente hasta el ${dmy(c.expires)}.`;
    return `<li><span><strong>${esc(coachLabel(c.coach))}</strong> ${consentTag(c)}<br><span class="muted small-text">${note}</span></span>
      <span class="btn-row" style="margin:0"><button class="btn small" data-act="consent-renew" data-id="${c.id}">Renovar</button>
      <button class="btn danger small" data-act="consent-revoke" data-id="${c.id}">Retirar</button></span></li>`;
  }).join("")}</ul>` : `<p class="muted">Ningún entrenador tiene acceso.</p>`;
  html += `</div>`;

  html += `<div class="card"><h2>Historial</h2>`;
  html += history.length ? `<ul class="list">${history.map((c) => `<li><span><strong>${esc(coachLabel(c.coach))}</strong> ${consentTag(c)}</span><span class="muted small-text">${dmy(c.decided)}</span></li>`).join("")}</ul>` : `<p class="muted">Sin movimientos.</p>`;
  return html + `</div>`;
}

function findConsent(id) { return state.consents.find((c) => c.id === Number(id)); }

function guardianAccept(id) {
  const c = findConsent(id);
  if (!c || c.status !== "pending" || c.guardian !== "pending") return;
  c.guardian = "granted";
  audit(`Aceptación del tutor registrada: ${c.archer} → ${coachLabel(c.coach)}`);
  if (c.archerOk) decideConsent(id, true, c.shareName); else setNotice("access", "Aceptación del tutor registrada. Falta tu respuesta.", "info");
}

function decideConsent(id, grant, shareName) {
  const c = findConsent(id);
  if (!c || c.status !== "pending") return;
  if (grant && c.guardian) {
    c.archerOk = true; c.shareName = !!shareName;
    if (c.guardian !== "granted") { audit(`Aceptada por el arquero (falta el tutor): ${c.archer} → ${coachLabel(c.coach)}`); setNotice("access", "Has aceptado. Falta la aceptación de tu padre, madre o tutor para que el entrenador vea tu ficha.", "info"); return; }
  }
  if (grant) c.shareName = !!shareName;
  c.status = grant ? "granted" : "denied";
  c.decided = todayIso();
  c.expires = grant ? addMonths(todayIso(), DATA.CONSENT_MONTHS) : null;
  audit(`Consentimiento ${grant ? "concedido" : "denegado"}: ${c.archer} → ${coachLabel(c.coach)}`);
  setNotice("access", grant ? `Acceso concedido a ${coachLabel(c.coach)} hasta el ${dmy(c.expires)}.` : `Solicitud de ${coachLabel(c.coach)} denegada.`, grant ? "good" : "info");
}

function revokeConsent(id) {
  const c = findConsent(id);
  if (!c || c.status !== "granted") return;
  c.status = "revoked";
  c.decided = todayIso();
  audit(`Consentimiento retirado: ${c.archer} → ${coachLabel(c.coach)}`);
  setNotice("access", `Acceso retirado a ${coachLabel(c.coach)}: ya no ve tu ficha.`, "info");
}

function renewConsent(id) {
  const c = findConsent(id);
  if (!c || c.status !== "granted") return;
  c.expires = addMonths(todayIso(), DATA.CONSENT_MONTHS);
  audit(`Consentimiento renovado: ${c.archer} → ${coachLabel(c.coach)}`);
  setNotice("access", `Acceso de ${coachLabel(c.coach)} renovado hasta el ${dmy(c.expires)}.`, "good");
}

/* ---------- Vista del entrenador ---------- */
function renderCoach() {
  const coach = state.user;
  const mine = state.consents.filter((c) => c.coach === coach);
  const active = mine.filter(isActive);
  if (state.coachTab !== "requests" && !active.some((c) => c.archer === state.coachTab)) state.coachTab = "requests";

  let html = `<div class="page-head"><h1>Mis arqueros</h1><p class="muted">Cada arquero tiene su pestaña y solo aparece con su consentimiento. Cupo: ${coachSlots(coach)} de ${DATA.MAX_ARCHERS_PER_COACH} (cuentan accesos vigentes y solicitudes pendientes).</p></div>`;
  html += `<div class="tabs" role="tablist" aria-label="Arqueros">
    <button role="tab" aria-selected="${state.coachTab === "requests"}" data-act="coach-tab" data-tab="requests">Solicitudes</button>
    ${active.map((c) => `<button role="tab" aria-selected="${state.coachTab === c.archer}" data-act="coach-tab" data-tab="${c.archer}">${esc(coachArcherLabel(c.archer))}</button>`).join("")}</div>`;

  if (state.coachTab === "requests") {
    html += takeNotice("coach");
    html += `<form class="card" data-submit="coach-request" novalidate><h2>Pedir acceso</h2>
      <p class="muted small-text">Escribe el código privado que te ha dado el arquero. La solicitud queda pendiente hasta que la acepte.</p>
      <div class="controls"><div><label for="coach-code">Código privado</label><input id="coach-code" name="code" autocomplete="off" placeholder="XXXX-XXXX" value="${esc(state.coachForm)}"></div>
      <div style="flex:0 0 auto"><button class="btn primary" type="submit">Pedir acceso</button></div></div></form>`;
    html += `<div class="card"><h2>Estado de mis solicitudes</h2>`;
    html += mine.length ? `<div class="table-wrap"><table><thead><tr><th>Arquero</th><th>Estado</th><th>Detalle</th></tr></thead><tbody>${mine.map((c) => {
      let detail = `Pedida el ${dmy(c.requested)}`;
      if (c.status === "pending") detail = c.guardian ? `Esperando al arquero${c.archerOk ? "" : ""} y a su padre, madre o tutor${c.archerOk ? " (el arquero ya ha aceptado)" : ""}. No se muestra ningún dato.` : "Esperando a que el arquero responda. No se muestra ningún dato.";
      if (isActive(c)) detail = `Vigente hasta el ${dmy(c.expires)}`;
      if (isExpired(c)) detail = `Caducó el ${dmy(c.expires)}: el arquero puede renovarlo.`;
      if (c.status === "denied") detail = `Denegado el ${dmy(c.decided)}`;
      if (c.status === "revoked") detail = `Retirado el ${dmy(c.decided)}`;
      return `<tr><td>${esc(coachArcherLabel(c.archer))}</td><td>${consentTag(c)}</td><td>${detail}</td></tr>`;
    }).join("")}</tbody></table></div>` : `<p class="muted">Todavía no has pedido acceso a ningún arquero.</p>`;
    return html + `</div>`;
  }

  const consent = active.find((c) => c.archer === state.coachTab);
  const left = daysUntil(consent.expires);
  html += `<div class="page-head"><h2>${esc(coachArcherLabel(consent.archer))}</h2><p class="muted small-text">Código: ${esc(consent.archer)}</p></div>`;
  html += `<form class="card" data-submit="coach-alias" data-archer="${consent.archer}" novalidate><h2>Alias</h2><p class="muted small-text">Solo lo ves tú. Sirve para reconocer al alumno sin recordar su código.${consent.shareName ? " El arquero ha compartido su nombre y se usa mientras no pongas un alias." : ""}</p>
    <div class="controls"><div><label for="coach-alias">Alias</label><input id="coach-alias" name="alias" maxlength="30" autocomplete="off" value="${esc(consent.alias || "")}"></div>
    <div style="flex:0 0 auto"><button class="btn" type="submit">Guardar alias</button></div></div></form>`;
  html += takeNotice("coach");
  html += msg(`Acceso concedido por el arquero hasta el ${dmy(consent.expires)}${left <= 30 ? ` · ⚠ caduca en ${left} días; puede renovarlo` : ""}. Solo lectura.`, left <= 30 ? "warn" : "info");
  return html + renderCoachNotes(consent.archer) + renderSheet(consent.archer);
}

function requestAccess(form) {
  const coach = state.user;
  const code = form.elements.code ? form.elements.code.value : "";
  state.coachForm = code;
  const clean = code.trim().toUpperCase();
  const fail = (text) => { setNotice("coach", text, "bad"); };
  if (!clean) return fail("Escribe el código privado del arquero.");
  const archerId = Object.keys(DATA.ARCHERS).find((id) => DATA.ARCHERS[id].code === clean);
  if (!archerId) { audit(`Solicitud de acceso rechazada (${coach}): código no válido`); return fail("Código no válido. Comprueba que está bien escrito."); }
  if (DATA.USERS[coach] && DATA.USERS[coach].archerId === archerId && !DATA.USERS[coach].demoSelf) return fail("Ese es tu propio código: tu ficha ya la ves en la vista de arquero.");
  const existing = state.consents.find((c) => c.coach === coach && c.archer === archerId && (c.status === "pending" || c.status === "granted"));
  if (existing) {
    if (existing.status === "pending") return fail(`Ya hay una solicitud pendiente con ${archerId}.`);
    if (isExpired(existing)) return fail(`El acceso a ${archerId} caducó: el arquero puede renovarlo desde «Mi acceso».`);
    return fail(`Ya tienes acceso a ${archerId}.`);
  }
  if (coachSlots(coach) >= DATA.MAX_ARCHERS_PER_COACH) return fail(`Límite de ${DATA.MAX_ARCHERS_PER_COACH} arqueros por entrenador alcanzado.`);
  state.consents.push({ id: state.nextConsentId++, archer: archerId, coach, status: "pending", requested: todayIso(), decided: null, expires: null, archerOk: false, guardian: DATA.ARCHERS[archerId].minor ? "pending" : undefined });
  audit(`Acceso solicitado: ${coach} → ${archerId}`);
  state.coachForm = "";
  setNotice("coach", `Solicitud enviada a ${archerId}. Queda pendiente: no verás nada hasta que el arquero la acepte.`, "good");
}

/* ====================================================================
 * Registrar tirada
 * ==================================================================== */
function regConfig() {
  const r = state.reg;
  const format = Target.FORMATS[r.format];
  return {
    format, faceId: format.faces.includes(r.face) ? r.face : (format.face || r.face),
    perEnd: format.perEnd || (format.id === "d3" ? ([1, 2].includes(Number(r.perEnd)) ? Number(r.perEnd) : 1) : Number(r.perEnd)),
    official: format.arrows,       // null en entrenamiento libre
  };
}

const regCommitted = () => state.reg.ends.reduce((n, e) => n + e.arrows.length, 0);
const regCount = () => regCommitted() + state.reg.current.length;
const regHasData = () => regCount() > 0;

/* Con la parte oficial completa solo se escribe en una tanda extra pedida a propósito. */
function regLocked() {
  const cfg = regConfig();
  return cfg.official != null && regCount() >= cfg.official && !state.reg.extraMode;
}

/* En sala no se anota la X aparte: la flecha del aro interior vale 10. */
const NO_X_FORMATS = ["wa18"];

function addArrow(label, point) {
  if (regLocked()) return;
  const r = state.reg, cfg = regConfig();
  if (label === "X" && NO_X_FORMATS.includes(cfg.format.id)) label = "10";
  r.current.push(point ? { label, x: Math.round(point.x * 10) / 10, y: Math.round(point.y * 10) / 10, spot: point.spot || 0 } : { label });
  r.last = label;
  r.current = Target.resolveSpots(cfg.faceId, r.current);      // dos flechas en una diana del triple: la mayor pasa a M
  if (r.current.length === cfg.perEnd) {
    const extra = cfg.official != null && regCommitted() >= cfg.official;
    r.ends.push({ extra, arrows: r.current });
    r.current = [];
    if (extra) r.extraMode = false;
  }
}

function undoArrow() {
  const r = state.reg;
  if (!r.current.length && r.ends.length) {
    const end = r.ends.pop();
    r.current = end.arrows.slice();
    r.extraMode = Boolean(end.extra);
  }
  r.current.pop();
  r.current = Target.resolveSpots(Target.FACES[regConfig().faceId] ? regConfig().faceId : "wa18", r.current);
  r.last = null;
}

function regSessionDraft() {
  const r = state.reg, cfg = regConfig();
  const ends = r.ends.map((e) => ({ extra: e.extra, arrows: e.arrows.slice() }));
  if (r.current.length) ends.push({ extra: cfg.official != null && regCommitted() >= cfg.official, arrows: r.current.slice() });
  return { id: "nuevo", archer: myArcherId(), date: r.date, format: r.format, face: cfg.faceId, perEnd: cfg.perEnd, ends };
}

function renderRegister() {
  const r = state.reg, cfg = regConfig();
  const draft = regSessionDraft();
  const locked = regLocked();
  const count = regCount();
  const face = Target.FACES[cfg.faceId];
  const mode = face.noGeometry ? "keypad" : r.mode;
  let html = `<div class="page-head"><h1>Registrar tirada</h1><p class="muted">Anota flechas con el teclado de puntuaciones o tocando la diana. X vale 10 y M (fallo) vale 0.</p></div>`;
  if (state.regError) html += msg(esc(state.regError), "bad");

  html += `<div class="card"><div class="controls">
    <div><label for="reg-format">Tipo de competición</label><select id="reg-format" data-change="reg-format"${regHasData() ? " disabled" : ""}>${options(Object.values(Target.FORMATS).map((f) => [f.id, f.label]), r.format)}</select></div>
    <div><label for="reg-distance">Distancia</label>${distanceSelect("reg-distance", r.distance, regHasData())}</div>
    <div><label for="reg-date">Fecha</label><input id="reg-date" type="date" data-change="reg-date" value="${esc(r.date)}"></div>`;
  html += `<div><label for="reg-face">Diana</label><select id="reg-face" data-change="reg-face"${regHasData() ? " disabled" : ""}>${options(cfg.format.faces.map((id) => [id, Target.FACES[id].label]), cfg.faceId)}</select></div>`;
  if (cfg.format.arrows == null && !cfg.format.perEnd) {
    const perEndOptions = cfg.format.id === "d3" ? [[1, "1"], [2, "2"]] : [[3, "3"], [6, "6"]];
    html += `<div><label for="reg-perend">Flechas por tanda</label><select id="reg-perend" data-change="reg-perend"${regHasData() ? " disabled" : ""}>${options(perEndOptions, cfg.perEnd)}</select></div>`;
  }
  html += `</div>`;
  const desc = cfg.official != null ? `${cfg.format.label}: ${cfg.official} flechas, tandas de ${cfg.perEnd}, ${face.label.toLowerCase()}.` : `${cfg.format.label}: las tandas que quieras. No cuenta para el P.B.`;
  html += `<p class="muted small-text">${desc}${regHasData() ? " Para cambiar el formato, descarta la tirada y empieza de nuevo." : ""}</p>`;
  if (face.d3) html += `<p class="muted small-text">Grupo ${face.d3.roman} (${face.d3.name}): zona vital ${face.d3.vital}. Ejemplos: ${face.d3.examples}. Se puntúa por zona: 11 centro exacto, 10 círculo interior de la zona vital, 8 zona vital y 5 cuerpo. El animal no se dibuja: solo hay teclado.</p>`;
  if (face.palette === "nfaa") html += `<p class="muted small-text">12 tandas de 5 flechas (60, máximo 300). Orden libre: se puede tirar a las cinco manchas en el orden que se quiera y poner varias flechas en la misma, con un máximo de 5 por tanda. Blanco 5, azul 4 (las dos franjas valen igual) y fuera 0 (M). 5X es el aro interior: vale 5 y se cuenta aparte para desempatar. Si la flecha toca una línea, vale la zona mayor.</p>`;
  html += `</div>`;

  /* Modo de anotación */
  html += `<div class="card"><div class="controls"><div style="flex:0 0 auto"><span class="seg" role="group" aria-label="Forma de anotar">
    <button type="button" data-act="reg-mode" data-mode="keypad" aria-pressed="${mode === "keypad"}">Teclado</button>
    <button type="button" data-act="reg-mode" data-mode="target" aria-pressed="${mode === "target"}"${face.noGeometry ? " disabled" : ""}>Diana</button></span></div>
    <div><p style="margin:0">${locked ? "<strong>Parte oficial completa</strong>" : `<strong>Tanda ${r.ends.length + 1}</strong> · flecha ${r.current.length + 1} de ${cfg.perEnd}`}${r.extraMode ? " " + tag("tanda extra", "info") : ""}</p></div></div>`;

  const slots = [];
  // La tanda en curso se muestra de mayor a menor; se guarda en el orden en que se anotó (deshacer quita la última pulsada)
  const shown = r.current.map((a, i) => [a, i]).sort((x, y) => Target.labelRank(y[0].label) - Target.labelRank(x[0].label) || x[1] - y[1]).map((p) => p[0]);
  for (let i = 0; i < cfg.perEnd; i++) {
    const a = shown[i];
    if (a) { const st = Target.styleOf(a.label, cfg.faceId); slots.push(`<span class="slot" style="background:${st.bg};color:${st.fg}" aria-label="Flecha ${i + 1}: ${a.label}${a.dup ? " (otra flecha en la misma diana)" : ""}">${a.label}</span>`); }
    else slots.push(`<span class="slot empty" aria-label="Flecha ${i + 1}: vacía">·</span>`);
  }
  html += `<div class="arrow-slots" aria-label="Tanda en curso">${slots.join("")}</div>`;
  const dups = draft.ends.reduce((n, e) => n + e.arrows.filter((x) => x.dup).length, 0);
  if (dups) html += msg(`${dups} flecha${dups > 1 ? "s" : ""} cuenta${dups > 1 ? "n" : ""} como M: hay más de una flecha en la misma diana del triple y puntúa la de menor valor.`, "info");
  if (face.spots.length > 1 && mode === "keypad") html += `<p class="muted small-text">Con el teclado no se sabe en qué diana cayó cada flecha. Para que se aplique la regla de dos flechas en la misma diana, anota tocando la diana.</p>`;
  if (locked) html += msg("Parte oficial completa. Puedes guardar o añadir una tanda extra (no cuenta para el P.B.).", "good");

  if (mode === "keypad") {
    html += `<div class="keypad" role="group" aria-label="Teclado de puntuaciones">${Target.labelsFor(cfg.faceId).filter((l) => !(l === "X" && NO_X_FORMATS.includes(cfg.format.id))).map((label) => {
      const st = Target.styleOf(label, cfg.faceId);
      const zone = label === "M" ? "fallo, 0 puntos" : label === "X" ? "X, vale 10" : label === "5X" ? "5X, aro interior, vale 5" : `${label} puntos, zona ${st.name}`;
      return `<button type="button" class="key" style="background:${st.bg};color:${st.fg}" data-act="key" data-label="${label}" aria-label="${zone}"${locked ? " disabled" : ""}>${label}</button>`;
    }).join("")}</div>`;
  } else {
    html += renderTargetInput(cfg, draft);
  }
  html += `<div class="btn-row">
    <button type="button" class="btn" data-act="reg-undo"${regHasData() ? "" : " disabled"}>↶ Borrar última flecha</button>
    ${cfg.official != null && locked ? `<button type="button" class="btn" data-act="reg-extra">+ Añadir tanda extra</button>` : ""}
    <button type="button" class="btn" data-act="reg-demo">Rellenar con datos de ejemplo (solo demo)</button>
  </div>`;
  if (r.last) html += `<p class="muted small-text" aria-live="polite">Última flecha: ${r.last === "M" ? "fallo (0)" : r.last === "X" ? "X (10)" : r.last === "5X" ? "5X (5)" : r.last}.</p>`;
  html += `</div>`;

  /* Resumen de tandas */
  html += `<div class="card"><h2>Resumen</h2>${renderDraftTable(draft, cfg)}`;
  if (cfg.official != null && count < cfg.official) html += msg(`Parte oficial incompleta: ${count} de ${cfg.official} flechas. Se puede guardar, pero no cuenta para el P.B.`, "warn");
  html += `<div class="btn-row"><button type="button" class="btn primary" data-act="reg-save"${count ? "" : " disabled"}>Guardar tirada</button>
    <button type="button" class="btn danger" data-act="reg-discard"${count ? "" : " disabled"}>Descartar</button></div></div>`;

  /* Dispersión descriptiva */
  const pts = draft.ends.flatMap((e) => e.arrows).filter((a) => a.x != null);
  if (pts.length) {
    html += `<div class="card"><h2>Dispersión</h2><p class="muted small-text">Solo describe dónde caen las flechas; no da consejos.</p>${scatterText(pts, count)}</div>`;
  }
  return html;
}

function scatterText(points, total) {
  const lines = Target.describeScatter(points);
  const extra = points.length < total ? `<li>Hay ${total - points.length} flecha(s) anotadas sin posición (teclado).</li>` : "";
  return `<ul>${lines.map((l) => `<li>${esc(l)}</li>`).join("")}${extra}</ul>`;
}

function renderDraftTable(session, cfg) {
  if (!session.ends.length) return `<p class="muted">Todavía no hay flechas.</p>`;
  let running = 0;
  const rows = session.ends.map((end, i) => {
    const labels = end.arrows.map((a) => a.label);
    const total = Target.stats(labels, cfg.format.goldMin).total;
    if (!end.extra) running += total;
    const chips = Target.sortLabels(labels).map((l) => { const st = Target.styleOf(l, session.face); return `<span class="chip" style="background:${st.bg};color:${st.fg}">${l}</span>`; }).join(" ");   // de mayor a menor
    return `<tr><td>${i + 1}${end.extra ? " " + tag("extra", "info") : ""}</td><td>${chips}</td><td class="num">${total}</td><td class="num">${end.extra ? "—" : running}</td></tr>`;
  }).join("");
  const max = cfg.official != null ? ` de ${cfg.official * (Target.FACES[session.face] ? Target.FACES[session.face].top : 10)}` : "";
  const official = Target.officialTotal(session);
  const extraTotal = Target.stats(Target.extraEnds(session).flatMap((e) => e.arrows.map((a) => a.label)), 10).total;
  return `<div class="table-wrap"><table><thead><tr><th>Tanda</th><th>Flechas</th><th class="num">ET</th><th class="num">Acumulado oficial</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p><strong>Total ${cfg.official != null ? "oficial" : ""}: ${official}${max}</strong>${extraTotal ? ` · extra (no cuenta): ${extraTotal}` : ""}</p>`;
}

/* Dibujo de una diana (o de las tres de un triple). Unidades en cm, centro de cada diana en su spot, y hacia abajo en pantalla. */
function faceSvgBody(faceId) {
  const face = Target.FACES[faceId];
  const { rings, xRadius, spots } = Target.faceRings(faceId);
  const line = face.radiusCm * 0.004;
  let body = "";
  spots.forEach((spot) => {
    body += `<g transform="translate(${spot.x} ${-spot.y})">`;
    rings.forEach((ring) => { body += `<circle cx="0" cy="0" r="${ring.r}" fill="${ring.bg}" stroke="#111" stroke-width="${line}"/>`; });
    if (xRadius > 0) body += `<circle cx="0" cy="0" r="${xRadius}" fill="none" stroke="#111" stroke-width="${line}"/>`;
    rings.forEach((ring) => {
      if (ring.ring === face.top && face.hasX) return;
      const yy = ring.ring === face.top ? face.ringCm * 0.25 : -(ring.r - face.ringCm / 2) + face.ringCm * 0.25;
      body += `<text x="0" y="${yy}" font-size="${face.ringCm * 0.7}" text-anchor="middle" fill="${ring.fg}" pointer-events="none" font-weight="700">${ring.ring}</text>`;
    });
    body += `</g>`;
  });
  return body;
}

/* Puntos de impacto: x e y son relativos al centro de su diana (spot). */
function dotsSvg(faceId, arrows, currentFrom) {
  const face = Target.FACES[faceId];
  const dot = Math.max(face.radiusCm * 0.022, 0.5);
  return arrows.map((a, i) => {
    if (a.x == null) return "";
    const spot = face.spots[a.spot || 0] || face.spots[0];
    const cur = currentFrom != null && i >= currentFrom;
    return `<circle cx="${spot.x + a.x}" cy="${-(spot.y + a.y)}" r="${dot}" fill="${cur ? "#fff" : "#17202b"}" stroke="${cur ? "#17202b" : "#fff"}" stroke-width="${dot * 0.45}" pointer-events="none"/>`;
  }).join("");
}

function renderTargetInput(cfg, draft) {
  const face = Target.FACES[cfg.faceId];
  const view = Target.viewOf(cfg.faceId);
  const arrows = draft.ends.flatMap((e) => e.arrows);
  const currentFrom = state.reg.current.length ? arrows.length - state.reg.current.length : null;
  const svg = `<svg class="target" data-view='${JSON.stringify(view)}' data-face="${cfg.faceId}" viewBox="${view.x} ${view.y} ${view.w} ${view.h}" role="img" aria-label="Diana: toca para anotar una flecha"${regLocked() ? ' style="opacity:.5;cursor:not-allowed"' : ""}>${faceSvgBody(cfg.faceId)}${dotsSvg(cfg.faceId, arrows, currentFrom)}</svg>`;
  const wide = face.spots.length > 1 ? " style=\"max-width:260px\"" : "";
  return `<div class="target-box"${wide}>${svg}</div><p class="muted small-text" style="text-align:center">${esc(face.label)}. Se guarda dónde cae cada flecha. Punto blanco: tanda en curso.</p>`;
}

function saveRegister() {
  const r = state.reg;
  if (!regCount()) return;
  const draft = regSessionDraft();
  const id = `s${state.nextSessionId++}`;
  state.sessions.push({ id, own: true, archer: myArcherId(), date: r.date || todayIso(), distance: r.distance, format: draft.format, face: draft.face, perEnd: draft.perEnd, ends: draft.ends });
  saveOwn();
  const mineList = state.sessions.filter((s) => s.archer === myArcherId());
  const pb = Target.personalBests(mineList);
  const session = state.sessions[state.sessions.length - 1];
  const total = Target.officialTotal(session);
  let text = `Tirada guardada: ${Target.FORMATS[session.format].label}, ${total} puntos.`;
  let kind = "good";
  if (Target.FORMATS[session.format].arrows != null && !Target.isComplete(session)) { text += " Parte oficial incompleta: no cuenta para el P.B."; kind = "warn"; }
  else if (pb[session.format] && pb[session.format].id === id) text += ` ★ Nuevo P.B. en ${Target.FORMATS[session.format].label}.`;
  audit(`Tirada registrada (${myArcherId()}): ${Target.FORMATS[session.format].label} ${total}`);
  setNotice("sessions", text, kind);
  state.reg = newRegister(r);
  state.regError = null;
  state.mine.viewing = null;
  state.view = "sessions";
}

/* Relleno solo para la demo: completa la parte oficial (o 3 tandas libres) con una tirada simulada. */
function demoFill() {
  const r = state.reg, cfg = regConfig();
  if (regLocked()) return;
  const start = regCount();
  const target = cfg.official != null ? cfg.official : start + cfg.perEnd * 3;
  if (Target.FACES[cfg.faceId].noGeometry) {      // 3D: sin geometría, se rellena con zonas de ejemplo
    const sample = ["10", "8", "8", "11", "5", "10", "M", "8", "5", "10"];
    for (let i = 0; i < (target - start); i++) addArrow(sample[(start + i) % sample.length], null);
    return;
  }
  const sigma = cfg.faceId === "wa18" ? 3.2 : 14;
  const generated = Target.simulateEnds(r.format, { face: cfg.faceId, perEnd: cfg.perEnd, arrows: target - start, sigmaCm: sigma, seed: 7 + start })
    .flatMap((e) => e.arrows);
  const offset = cfg.official != null ? start : 0;      // el formato oficial genera siempre la tirada entera
  for (let i = 0; i < target - start; i++) {
    const a = generated[offset + i];
    if (r.mode !== "target") { addArrow(a.label, null); continue; }
    const face = Target.FACES[cfg.faceId];
    if (face.spots.length > 1) {      // triple: una flecha por diana, la posición es relativa a su diana
      const spot = (start + i) % face.spots.length;
      addArrow(Target.labelAtDistance(Math.hypot(a.x, a.y), cfg.faceId), { x: a.x, y: a.y, spot });
    } else addArrow(a.label, { x: a.x, y: a.y });
  }
}

/* ====================================================================
 * Mis tiradas y hoja de puntuación
 * ==================================================================== */
const SORTS = {
  "date-desc": ["Fecha: más reciente primero", (a, b) => b.date.localeCompare(a.date) || b.id.localeCompare(a.id)],
  "date-asc": ["Fecha: más antigua primero", (a, b) => a.date.localeCompare(b.date) || a.id.localeCompare(b.id)],
  "score-desc": ["Puntuación: de mayor a menor", (a, b) => Target.officialTotal(b) - Target.officialTotal(a)],
  format: ["Tipo de competición", (a, b) => Target.FORMATS[a.format].label.localeCompare(Target.FORMATS[b.format].label) || b.date.localeCompare(a.date)],
};

/* Comparación de entrenamientos por periodos de 15 o 30 días hacia atrás desde la última tirada del formato elegido.
 * Solo se comparan tiradas del mismo formato (media por flecha de la parte oficial). */
function renderTrainingComparison(mine) {
  const withArrows = mine.filter((s) => Target.FORMATS[s.format].arrows != null);
  const formats = [...new Set(withArrows.map((s) => s.format))];
  if (!formats.length) return "";
  const count = (f) => withArrows.filter((s) => s.format === f).length;
  const fmt = formats.includes(state.mine.cmpFormat) ? state.mine.cmpFormat : formats.slice().sort((a, b) => count(b) - count(a) || a.localeCompare(b))[0];
  const days = state.mine.cmpDays || 30;
  const data = withArrows.filter((s) => s.format === fmt).map((s) => Object.assign({ date: s.date }, officialPoints(s))).filter((o) => o.arrows);
  const anchor = data.map((o) => o.date).sort().pop();
  const windows = [];
  for (let k = 3; k >= 0; k--) {
    const end = addDays(anchor, -k * days), start = addDays(anchor, -(k + 1) * days);
    const inside = data.filter((o) => o.date > start && o.date <= end);
    const arrows = inside.reduce((n, o) => n + o.arrows, 0), points = inside.reduce((n, o) => n + o.points, 0);
    windows.push({ from: addDays(start, 1), to: end, n: inside.length, arrows, mean: arrows ? points / arrows : null });
  }
  const rows = windows.map((w, i) => {
    const prev = i > 0 ? windows[i - 1] : null;
    let change = `<span class="muted">—</span>`;
    if (w.mean != null && prev && prev.mean != null) {
      const diff = w.mean - prev.mean;
      change = diff >= 0.05 ? tag(`▲ ${num(diff, 2, true)} mejora`, "good") : diff <= -0.05 ? tag(`▼ ${num(diff, 2, true)} baja`, "warn") : tag("= igual", "neutral");
      if (w.n < 2 || prev.n < 2) change += ` <span class="muted small-text">pocas tiradas: orientativo</span>`;
    }
    return `<tr><td>${dmy(w.from)} a ${dmy(w.to)}</td><td class="num">${w.n}</td><td class="num">${w.arrows}</td><td class="num">${w.mean == null ? "—" : num(w.mean, 2)}</td><td>${change}</td></tr>`;
  }).join("");
  return `<div class="card"><h2>Comparación por periodos</h2>
    <p class="muted small-text">Media de puntos por flecha de la parte oficial, agrupada en periodos hacia atrás desde tu última tirada de ese formato. Solo se comparan tiradas del mismo formato.</p>
    <div class="controls"><div><label for="cmp-format">Formato</label><select id="cmp-format" data-change="cmp-format">${options(formats.map((f) => [f, Target.FORMATS[f].label]), fmt)}</select></div>
    <div><label for="cmp-days">Periodo</label><select id="cmp-days" data-change="cmp-days">${options([[15, "Cada 15 días"], [30, "Cada 30 días"]], days)}</select></div></div>
    <div class="table-wrap"><table id="cmp-table"><thead><tr><th>Periodo</th><th class="num">Tiradas</th><th class="num">Flechas</th><th class="num">Media por flecha</th><th>Cambio frente al anterior</th></tr></thead><tbody>${rows}</tbody></table></div></div>`;
}

function renderSessions() {
  const mineAll = state.sessions.filter((s) => s.archer === myArcherId());
  if (state.mine.viewing) {
    const session = mineAll.find((s) => s.id === state.mine.viewing);
    if (session) return renderSessionDetail(session);
    state.mine.viewing = null;
  }
  const pb = Target.personalBests(mineAll);
  const list = mineAll.filter((s) => state.mine.filter === "all" || s.format === state.mine.filter).sort(SORTS[state.mine.order][1]);
  let html = `<div class="page-head"><h1>Mis tiradas</h1><p class="muted">★ P.B. marca la mejor tirada de cada formato: solo parte oficial completa y sin tandas extra.</p></div>`;
  html += takeNotice("sessions");
  html += `<div class="card"><p class="muted small-text">Las tiradas que anotes aquí quedan guardadas en este dispositivo, también sin cobertura, y no caducan. Para llevarlas a la aplicación completa, expórtalas y súbelas en «Importar tiradas del móvil».</p>
    <button class="btn small" data-act="own-export">Exportar mis tiradas (JSON)</button></div>
  <div class="card"><div class="controls">
    <div><label for="mine-order">Ordenar por</label><select id="mine-order" data-change="mine-order">${options(Object.entries(SORTS).map(([k, v]) => [k, v[0]]), state.mine.order)}</select></div>
    <div><label for="mine-filter">Tipo de competición</label><select id="mine-filter" data-change="mine-filter">${options([["all", "Todos"]].concat(Object.values(Target.FORMATS).map((f) => [f.id, f.label])), state.mine.filter)}</select></div></div></div>`;
  html += renderTrainingComparison(mineAll);
  if (!list.length) return html + `<div class="card">${msg("No hay tiradas con este filtro.", "info")}</div>`;
  const rows = list.map((s) => {
    const fmt = Target.FORMATS[s.format];
    const official = Target.officialEnds(s).reduce((n, e) => n + e.arrows.length, 0);
    const extra = Target.extraEnds(s).reduce((n, e) => n + e.arrows.length, 0);
    const complete = fmt.arrows == null ? null : Target.isComplete(s);
    const status = fmt.arrows == null ? tag("Libre", "neutral") : complete ? tag("✔ Completa", "good") : tag(`⚠ Incompleta ${official}/${fmt.arrows}`, "warn");
    const isPb = pb[s.format] && pb[s.format].id === s.id;
    const max = fmt.arrows != null ? ` / ${fmt.arrows * (Target.FACES[s.face] ? Target.FACES[s.face].top : 10)}` : "";
    return `<tr><td>${dmy(s.date)}</td><td>${esc(fmt.label)}${distanceText(s.distance || defaultDistance(s.format))}</td><td class="num"><strong>${Target.officialTotal(s)}</strong>${max}</td>
      <td>${status}${extra ? ` <span class="muted small-text">+${extra} flechas extra (no cuentan)</span>` : ""}</td>
      <td>${isPb ? tag("★ P.B.", "good") : ""}</td>
      <td><button class="btn small" data-act="session-open" data-id="${s.id}">Ver hoja</button></td></tr>`;
  }).join("");
  return html + `<div class="card table-wrap"><table><thead><tr><th>Fecha</th><th>Tipo</th><th class="num">Puntos</th><th>Estado</th><th>P.B.</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderSessionDetail(session) {
  const fmt = Target.FORMATS[session.format];
  const mineAll = state.sessions.filter((s) => s.archer === myArcherId());
  const isPb = (Target.personalBests(mineAll)[session.format] || {}).id === session.id;
  const pts = session.ends.flatMap((e) => e.arrows).filter((a) => a.x != null);
  let html = `<div class="page-head no-print"><button class="btn small" data-act="session-back">← Volver al listado</button></div>`;
  html += `<div class="card"><div class="no-print btn-row" style="margin:0 0 10px"><button class="btn primary" data-act="print">Imprimir hoja de puntuación</button></div>${scorecardHtml(session)}</div>`;
  if (pts.length) {
    const flatCount = session.ends.reduce((n, e) => n + e.arrows.length, 0);
    html += `<div class="card no-print"><h2>Dónde cayeron las flechas</h2><p class="muted small-text">Descripción de los impactos; no da consejos.</p>
      <div class="grid cols-2"><div>${impactsSvg(session)}</div><div>${scatterText(pts, flatCount)}</div></div></div>`;
  }
  return html + (isPb ? "" : "");
}

function impactsSvg(session) {
  const view = Target.viewOf(session.face);
  const arrows = session.ends.flatMap((e) => e.arrows);
  const s = Target.scatter(arrows.filter((a) => a.x != null));
  const face = Target.FACES[session.face];
  let cross = "";
  if (s && face.spots.length === 1) {
    const d = Math.max(face.radiusCm * 0.022, 0.5);
    cross = `<path d="M${s.cx - d * 2},${-s.cy} h${d * 4} M${s.cx},${-s.cy - d * 2} v${d * 4}" stroke="#d6006e" stroke-width="${d * 0.6}"/>`;
  }
  const wide = face.spots.length > 1 ? " style=\"max-width:260px\"" : "";
  return `<div class="target-box"${wide}><svg viewBox="${view.x} ${view.y} ${view.w} ${view.h}" role="img" aria-label="Impactos sobre la diana">${faceSvgBody(session.face)}${dotsSvg(session.face, arrows, null).replace(/fill="#17202b" stroke="#fff"/g, 'fill="#fff" stroke="#17202b"')}${cross}</svg></div>${cross ? '<p class="muted small-text" style="text-align:center">Cruz: centro del grupo.</p>' : ""}`;
}

/* Hoja por series, como la de la competición: una fila por tanda, con serie 1 a la izquierda y serie 2 a la derecha.
   Cada serie suma por separado; el acumulado de una no incluye a la otra. */
function scorecardHtml(session) {
  const fmt = Target.FORMATS[session.format];
  const card = Target.seriesCard(session);
  const cell = (label) => {
    if (label === "") return `<td class="cell"></td>`;
    const st = Target.styleOf(label, session.face);
    return `<td class="cell" style="background:${st.bg};color:${st.fg}">${label}</td>`;
  };
  const faceLabel = Target.FACES[session.face].label;
  const w = card.width, many = card.series.length > 1;
  const noX = NO_X_FORMATS.includes(session.format), span = w + (noX ? 3 : 4);
  const xHead = noX ? "" : "<th>X</th>", xCell = (v) => (noX ? "" : `<td>${v}</td>`);
  const head1 = card.series.map((_, i) => `<th colspan="${span}">Serie ${i + 1}</th>`).join("");
  const head2 = card.series.map(() => `<th colspan="${w}">Flechas</th><th>Tanda</th><th>Acum.</th>${xHead}<th>10</th>`).join("");
  let body = "";
  for (let i = 0; i < card.size; i++) {
    body += `<tr><td>${i + 1}</td>${card.series.map((s) => {
      const r = s.rows[i];
      return r ? `${r.arrows.map(cell).join("")}<td><strong>${r.et}</strong></td><td>${r.acc}</td>${xCell(r.xs)}<td>${r.tens}</td>` : `<td colspan="${span}"></td>`;
    }).join("")}</tr>`;
  }
  const foot = `<tr><th>Total</th>${card.series.map((s) => `<th colspan="${w}" style="text-align:right">Serie</th><th>${s.total}</th><th></th>${noX ? "" : `<th>${s.xs}</th>`}<th>${s.tens}</th>`).join("")}</tr>`;
  const palette = Target.FACES[session.face].palette;
  const zoneChips = (labels) => labels.map((l) => { const st = Target.styleOf(l, session.face); return `<span class="chip" style="background:${st.bg};color:${st.fg}">${l} ${st.name}</span>`; }).join(" ");
  const legend = (palette === "nfaa" || palette === "3d")
    ? `${zoneChips(Target.labelsFor(session.face).filter((l) => l !== "M"))} <span class="chip" style="background:#d9dde2">M fallo = 0</span>`
    : Target.ZONES.map((z) => `<span class="chip" style="background:${z.bg};color:${z.fg}">${z.from}-${z.to} ${z.name}</span>`).join(" ")
      + ` <span class="chip" style="background:#d9dde2">M fallo = 0</span>${noX ? "" : ' <span class="chip" style="background:#f2c230">X = 10</span>'}`;
  const goldText = palette === "nfaa" ? "5 (blanco)" : palette === "3d" ? "10 y 11" : card.goldMin === 10 ? (noX ? "10" : "10 y X") : "9 y 10 (oro)";
  const t = card.totals;
  let html = `<div class="sheet">
    <div class="sheet-head"><div><h2>Hoja de puntuación</h2><div>${esc(fmt.label)}${distanceText(session.distance || defaultDistance(session.format))} · ${esc(faceLabel)}</div></div>
      <div>Arquero: <strong>${esc(session.archer)}</strong><br>Fecha: ${dmy(session.date)}</div></div>
    <div class="legend">${legend}</div>
    <div class="table-wrap"><table><thead><tr><th rowspan="2">Tanda</th>${head1}</tr><tr>${head2}</tr></thead>
    <tbody>${body}</tbody><tfoot>${foot}</tfoot></table></div>
    <p><strong>Total oficial: ${t.total}</strong>${many ? ` (${card.series.map((s) => s.total).join(" + ")})` : ""}${noX ? "" : ` · X: ${t.xs}`} · 10: ${t.tens} · Flechas en la diana: ${t.hits} · Fallos (M): ${t.ms} · Media por flecha: ${num(t.mean, 2)}</p>
    <p class="small-text">Tanda: total de la tanda · Acum.: acumulado de la serie · X y 10: flechas de esa tanda · Golds: flechas de ${goldText}: ${t.golds}. M cuenta como 0 en la media.</p>`;
  if (card.extra.length) {
    html += `<p><strong>Tandas extra (no cuentan para el total ni para el P.B.):</strong> ${card.extra.map((e) => `${e.labels.join(" ")} = ${e.et}`).join(" · ")}</p>`;
  }
  html += `<div class="sign"><span>Firma del arquero</span><span>Firma del anotador</span></div></div>`;
  return html;
}

/* ====================================================================
 * Juez: clasificación, eliminatorias y registro de la competición
 * ==================================================================== */
/* Clave del cuadro: "RH" (individual), "T:RH" (equipo de recurvo, hombres) o "X:R" (equipo mixto de recurvo). */
const keyParts = (key) => (key.startsWith("T:") ? { enc: "team", division: key[2], sex: key[3] } : key.startsWith("X:") ? { enc: "mixed", division: key[2] } : { enc: "individual", division: key[0] });
const bracketKey = (j) => (j.encounter === "team" ? `T:${j.team}` : j.encounter === "mixed" ? `X:${j.mixed}` : j.group);
const better = (a, b) => b.score - a.score || b.tens - a.tens || b.xs - a.xs;

/* Equipos de la clasificación: tres mejores del club (equipo) o mejor hombre y mejor mujer del club (mixto). */
function teamRows(key) {
  const p = keyParts(key), dns = state.judge.dns;
  let teams = [];
  if (p.enc === "team") {
    teams = (DATA.JUDGE_TEAMS[p.division + p.sex] || []).map((t) => ({ id: t.club, club: t.members.map((m) => m[0]).join(" + "),
      score: t.members.reduce((n, m) => n + m[1], 0), tens: t.members.reduce((n, m) => n + m[2], 0), xs: t.members.reduce((n, m) => n + m[3], 0) }));
  } else {
    const best = (g) => { const by = {}; DATA.JUDGE_GROUPS[g].rows.map(([id, club, score, tens, xs]) => ({ id, club, score, tens, xs })).sort(better).forEach((r) => { if (!by[r.club]) by[r.club] = r; }); return by; };
    const men = best(p.division + "H"), women = best(p.division + "M");
    teams = Object.keys(men).filter((c) => women[c]).map((c) => ({ id: c, club: `${men[c].id} + ${women[c].id}`,
      score: men[c].score + women[c].score, tens: men[c].tens + women[c].tens, xs: men[c].xs + women[c].xs }));
  }
  return teams.map((t) => Object.assign(t, { dns: Boolean(dns[`${key}|${t.id}`]) }));
}
const judgeRows = (group) => (/^[TX]:/.test(group) ? teamRows(group)
  : DATA.JUDGE_GROUPS[group].rows.map(([id, club, score, tens, xs]) => ({ id, club, score, tens, xs, dns: Boolean(state.judge.dns[id]) })));
const judgeRanked = (group) => Bracket.rankEntrants(judgeRows(group));
const groupOptions = () => Object.entries(DATA.JUDGE_GROUPS).map(([k, g]) => [k, g.label]);

function judgeHeader(title, text) {
  const susp = state.judge.log.suspension;
  const status = susp && susp.active ? tag("⏸ Suspendida", "bad") : tag("▶ En curso", "good");
  return `<div class="page-head"><h1>${esc(title)}</h1><p class="muted">${esc(DATA.JUDGE_COMPETITION.name)} · ${dmy(DATA.JUDGE_COMPETITION.date)} ${status}</p>${text ? `<p class="muted">${text}</p>` : ""}</div>`;
}

function renderClassification() {
  const j = state.judge;
  const ranked = judgeRanked(j.group);
  const dnsRows = judgeRows(j.group).filter((r) => r.dns);
  const sorters = {
    place: ["Puesto", null],
    score: ["Puntuación", (a, b) => b.score - a.score || b.tens - a.tens || b.xs - a.xs],
    club: ["Club", (a, b) => a.club.localeCompare(b.club) || a.place - b.place],
    id: ["Identificador", (a, b) => a.id.localeCompare(b.id)],
  };
  let rows = ranked.slice();
  if (sorters[j.sort][1]) rows.sort(sorters[j.sort][1]);
  const hasTie = ranked.some((r) => r.tie);
  const line = (r) => `<tr><td>${ordinal(r.place)}${r.tie ? " =" : ""}</td><td>${esc(r.id)}</td><td>${esc(r.club)}</td>
    <td class="num"><strong>${r.score}</strong></td><td class="num">${r.tens}</td><td class="num">${r.xs}</td>
    <td>${r.tie ? tag("⚠ Empate exacto", "warn") : ""}</td>
    <td><button class="btn small" data-act="dns" data-id="${r.id}">No presentado</button></td></tr>`;
  const dnsLine = (r) => `<tr class="is-dns"><td>NP</td><td>${esc(r.id)}</td><td>${esc(r.club)}</td><td class="num">${r.score}</td><td class="num">${r.tens}</td><td class="num">${r.xs}</td>
    <td>${tag("NP · no presentado", "neutral")}</td><td><button class="btn small" data-act="dns" data-id="${r.id}">Deshacer</button></td></tr>`;
  let html = judgeHeader("Clasificación", "Puntuaciones de la ronda de clasificación. Los empates comparten puesto.");
  html += takeNotice("judge");
  html += `<div class="card"><div class="controls">
    <div><label for="j-group">Grupo</label><select id="j-group" data-change="judge-group">${options(groupOptions(), j.group)}</select></div>
    <div><label for="j-sort">Ordenar por</label><select id="j-sort" data-change="judge-sort">${options(Object.entries(sorters).map(([k, v]) => [k, v[0]]), j.sort)}</select></div></div>
    <div class="table-wrap" style="margin-top:10px"><table><thead><tr><th>Puesto</th><th>Arquero</th><th>Club</th><th class="num">Puntos</th><th class="num">10</th><th class="num">X</th><th>Aviso</th><th></th></tr></thead>
    <tbody>${rows.map(line).join("")}${dnsRows.map(dnsLine).join("")}</tbody></table></div>`;
  if (hasTie) html += msg("Hay empates exactos en puntos, dieces y X. La WA los resuelve con una flecha de desempate; el cuadro respeta el orden de la tabla hasta que se resuelva.", "warn");
  return html + `</div>`;
}

function toggleDns(id) {
  const j = state.judge;
  j.dns[id] = !j.dns[id];
  audit(`${j.dns[id] ? "No presentado" : "Presentado de nuevo"}: ${id} (${DATA.JUDGE_COMPETITION.name})`);
  const dropped = cleanBracket(j.group);
  setNotice("judge", j.dns[id] ? `${id} marcado como no presentado: sale del cuadro y los demás se recolocan.${dropped ? ` Se borraron ${dropped} marcador(es) de partidos con rivales distintos.` : ""}` : `${id} vuelve a la clasificación.${dropped ? ` Se borraron ${dropped} marcador(es) de partidos con rivales distintos.` : ""}`, "info");
}

/* ---------- Cuadro ---------- */
const bracketMode = (group) => (keyParts(group).division === "C" ? "total" : "sets");

/* Formato del partido según la tabla de la RFETA: tandas, flechas por tanda, flechas de desempate y cara de la diana. */
function bracketCfg(key) {
  const p = keyParts(key);
  const env = DATA.JUDGE_COMPETITION.install === "sala" ? "sala" : "aire";
  const f = DATA.BRACKET_FORMATS[env][p.division === "C" ? "C" : "R"][p.enc];
  return Object.assign({ env, max: f.arrows * 10, unit: p.division === "C" ? "tandas" : "sets" }, f);
}
const bracketLabel = (key) => (key.startsWith("T:") ? teamOptions().find((o) => o[0] === key.slice(2))[1] : key.startsWith("X:") ? mixedOptions().find((o) => o[0] === key.slice(2))[1] : DATA.JUDGE_GROUPS[key].label);
const encounterName = (enc) => ({ individual: "Individual", mixed: "Equipo mixto", team: "Equipo" })[enc];
const teamOptions = () => [["RH", "Recurvo · Equipo masculino"], ["RM", "Recurvo · Equipo femenino"], ["CH", "Compuesto · Equipo masculino"], ["CM", "Compuesto · Equipo femenino"]];
const mixedOptions = () => [["R", "Recurvo · Equipo mixto"], ["C", "Compuesto · Equipo mixto"]];
function currentBracket(group) { return Bracket.build(judgeRanked(group), state.judge.results[group]); }

/* Quita los marcadores que ya no corresponden a sus rivales. Devuelve cuántos quitó. */
function cleanBracket(group) {
  let removed = 0;
  for (let i = 0; i < 6; i++) {
    const b = currentBracket(group);
    if (b.error || !b.dropped.length) break;
    b.dropped.forEach((id) => { state.judge.results[group] = Bracket.clearResult(state.judge.results[group], id); removed += 1; });
  }
  return removed;
}

function fromLabel(id, bracket) {
  if (id === "BRONCE") return "";
  const m = /^R(\d+)M(\d+)$/.exec(id);
  return m ? `${bracket.rounds[Number(m[1])].name} · partido ${Number(m[2]) + 1}` : "";
}

function slotHtml(match, side, bracket, canPlay) {
  const slot = match[side];
  if (slot.kind === "bye") return `<div class="slot-row bye"><span class="seed">—</span><span class="nm">BYE (pasa directo)</span><span></span></div>`;
  if (slot.kind === "none") return `<div class="slot-row bye"><span class="seed">—</span><span class="nm">Sin rival (bye en la semifinal)</span><span></span></div>`;
  if (slot.kind === "tbd") {
    const what = match.id === "BRONCE" ? "Perdedor de" : "Ganador de";
    return `<div class="slot-row tbd"><span class="seed">?</span><span class="nm">Por determinar · ${what} ${esc(fromLabel(slot.from, bracket))}</span><span></span></div>`;
  }
  const won = match.winner === side;
  const res = match.res || {};
  const key = bracketKey(state.judge), cfg = bracketCfg(key), mode = bracketMode(key);
  const sc = Bracket.matchScore(mode, res.ea, res.eb, cfg);
  const mine = side === "a" ? "ea" : "eb", points = side === "a" ? sc.sa : sc.sb, sets = side === "a" ? sc.setsA : sc.setsB;
  const ends = canPlay ? `<div class="ends" role="group" aria-label="Tandas de ${esc(slot.archer.id)}">${Array.from({ length: cfg.ends }, (_, i) => {
      const v = (res[mine] || [])[i];
      if (mode === "sets") return `<select id="${match.id}-${mine}${i}" data-change="bracket-score" data-field="${mine}${i}" aria-label="Puntos de la tanda ${i + 1} de ${esc(slot.archer.id)}">${options([["", "–"], ["0", "0"], ["1", "1"], ["2", "2"]], v === undefined ? "" : String(v))}</select>`;
      return `<input type="number" min="0" max="${cfg.max}" inputmode="numeric" id="${match.id}-${mine}${i}" data-change="bracket-score" data-field="${mine}${i}" aria-label="Tanda ${i + 1} de ${esc(slot.archer.id)}" value="${v ?? ""}">`;
    }).join("")}</div>
    <div class="sets small-text">${mode === "sets" ? (sc.invalid !== null ? `<span class="err">⚠ En la tanda ${sc.invalid + 1} los dos arqueros deben sumar 2 puntos.</span> ` : "") + (sets.length ? `Sets: ${sets.join(" ")} = <strong>${points}</strong>` : "Sets: —") : `Acumulado: <strong>${points}</strong> <span class="muted">(máx. ${cfg.max * cfg.ends}: ${cfg.ends} tandas de ${cfg.arrows} flechas)</span>`}</div>` : "";
  const total = canPlay ? `<span class="tot" aria-label="${mode === "sets" ? "Puntos de set" : "Total"}">${points}</span>` : `<span></span>`;
  return `<div class="slot-row${won ? " win" : ""}"><span class="seed">${slot.seed}</span><span class="nm">${esc(slot.archer.id)}<br><span class="muted small-text">${esc(slot.archer.club)}</span>${won ? " <strong>✔ Pasa</strong>" : ""}</span>${total}</div>${ends}`;
}

function matchHtml(match, bracket, extraClass) {
  const canPlay = match.a.kind === "archer" && match.b.kind === "archer" && !match.bye;
  const res = match.res || {};
  const tie = canPlay && typeof res.sa === "number" && res.sa === res.sb;
  let tiebreak = "";
  if (tie) {
    const tieArrow = typeof res.tba === "number" && res.tba === res.tbb;
    const tc = bracketCfg(bracketKey(state.judge));
    tiebreak = `<div class="tiebreak"><div><strong>Desempate</strong> (${tc.tieArrows === 1 ? "flecha" : `${tc.tieArrows} flechas, una por componente`})</div><div></div>
      <label>A <input type="number" min="0" max="${tc.tieArrows * 10}" id="${match.id}-tba" data-change="bracket-score" data-field="tba" aria-label="Flecha de desempate de ${esc(match.a.archer.id)}" value="${res.tba ?? ""}"></label>
      <label>B <input type="number" min="0" max="${tc.tieArrows * 10}" id="${match.id}-tbb" data-change="bracket-score" data-field="tbb" aria-label="Flecha de desempate de ${esc(match.b.archer.id)}" value="${res.tbb ?? ""}"></label>
      ${tieArrow ? `<div style="grid-column:1/3"><strong>Misma puntuación: más cerca del centro</strong><br>
        <label class="inline-label"><input type="radio" style="width:auto;min-height:0" name="closer-${match.id}" data-change="bracket-score" data-field="closer" value="a"${res.closer === "a" ? " checked" : ""}> ${esc(match.a.archer.id)}</label>
        <label class="inline-label"><input type="radio" style="width:auto;min-height:0" name="closer-${match.id}" data-change="bracket-score" data-field="closer" value="b"${res.closer === "b" ? " checked" : ""}> ${esc(match.b.archer.id)}</label></div>` : ""}</div>`;
  }
  const foot = {
    bye: "Pasa directo (bye)", pendiente: canPlay ? "Pendiente de jugar" : "Rival aún desconocido",
    jugado: `Ganador: ${match.winner ? match[match.winner].archer.id : ""}`,
    desempate: `Ganador por desempate: ${match.winner ? match[match.winner].archer.id : ""}`,
    empate: "Empate: indicar la flecha de desempate", "empate-mas-cercana": "Empate en la flecha: indicar la más cercana al centro",
    "sin-partido": "Sin partido: el tercer puesto es para el único perdedor",
  }[match.state] || "";
  return `<div class="match ${extraClass || ""}" data-match="${match.id}">${slotHtml(match, "a", bracket, canPlay)}${slotHtml(match, "b", bracket, canPlay)}${tiebreak}<div class="match-foot">${foot}</div></div>`;
}

function renderBracket() {
  const j = state.judge;
  const key = bracketKey(j), cfg = bracketCfg(key);
  const b = currentBracket(key);
  const nps = judgeRows(key).filter((r) => r.dns).length;
  const unitName = j.encounter === "individual" ? "arqueros" : "equipos";
  let html = judgeHeader("Eliminatorias", "Cuadro a partir de la clasificación, con la colocación de cabezas de serie de la WA.");
  html += takeNotice("judge");
  const groupSelect = j.encounter === "individual" ? `<div><label for="j-group">Grupo</label><select id="j-group" data-change="judge-group">${options(groupOptions(), j.group)}</select></div>`
    : `<div><label for="j-tgroup">Equipos</label><select id="j-tgroup" data-change="judge-tgroup">${options(j.encounter === "team" ? teamOptions() : mixedOptions(), j.encounter === "team" ? j.team : j.mixed)}</select></div>`;
  html += `<div class="card"><div class="controls"><div><label for="j-enc">Encuentro</label><select id="j-enc" data-change="judge-enc">${options(["individual", "mixed", "team"].map((e) => [e, encounterName(e)]), j.encounter)}</select></div>${groupSelect}</div>
    <p class="muted small-text">Formato (${esc(DATA.BRACKET_FORMATS[cfg.env].distance)}): ${cfg.ends} ${cfg.unit} de ${cfg.arrows} flechas · desempate: ${cfg.tieArrows === 1 ? "1 flecha" : `${cfg.tieArrows} flechas (una por componente)`} · diana: ${esc(cfg.face)}.</p>`;
  if (j.encounter === "team") html += `<p class="muted small-text">Cada equipo suma a sus tres mejores arqueros del club en la misma división y sexo.</p>`;
  if (j.encounter === "mixed") html += `<p class="muted small-text">Cada equipo mixto suma al mejor hombre y a la mejor mujer del club en la misma división.</p>`;
  if (b.error) return html + msg(esc(b.error), "warn") + `</div>`;
  const byes = b.rounds[0].matches.filter((m) => m.bye).length;
  html += `<p class="muted small-text">${b.count} ${unitName} en el cuadro${nps ? ` (${nps} no presentado${nps > 1 ? "s" : ""})` : ""} · cuadro de ${b.size}${byes ? ` · ${byes} bye${byes > 1 ? "s" : ""} (solo en la primera ronda)` : ""}. Introduce el marcador de cada partido: el ganador avanza solo.</p>`;
  if (judgeRanked(key).some((r) => r.tie)) html += msg("Hay empates exactos en la clasificación: se resuelven con una flecha de desempate antes de fijar el cuadro.", "warn");
  html += `<div class="bracket">`;
  b.rounds.forEach((round, i) => {
    const last = i === b.rounds.length - 1;
    html += `<div class="round"><h3>${esc(round.name)}</h3><div class="matches">${round.matches.map((m) => matchHtml(m, b, last ? "final" : "")).join("")}</div>`;
    if (last && b.bronze) html += `<h3 style="margin-top:12px">Bronce</h3>${matchHtml(b.bronze, b, "")}`;
    html += `</div>`;
  });
  html += `</div>`;
  const p = b.podium;
  html += `<div class="podium" style="margin-top:12px"><div>🥇 Oro: <strong>${p.gold ? esc(p.gold.id) : "por decidir"}</strong></div><div>🥈 Plata: <strong>${p.silver ? esc(p.silver.id) : "por decidir"}</strong></div><div>🥉 Bronce: <strong>${p.bronze ? esc(p.bronze.id) : "por decidir"}</strong></div></div>`;
  return html + `</div>`;
}

function bracketScoreChange(el) {
  const card = el.closest(".match");
  const group = bracketKey(state.judge), cfg = bracketCfg(group);
  const b = currentBracket(group);
  const match = b.rounds.flatMap((r) => r.matches).concat(b.bronze ? [b.bronze] : []).find((m) => m.id === card.dataset.match);
  if (!match) return;
  let clamped = false;
  const read = (f) => {
    const i = card.querySelector(`[data-field="${f}"]`);
    if (!i || i.value === "") return undefined;
    let v = Math.max(0, Math.round(Number(i.value)));
    if (/^e[ab]\d$/.test(f) && v > cfg.max) { v = cfg.max; clamped = true; }       // compuesto: tope por flechas
    if (/^tb[ab]$/.test(f) && v > cfg.tieArrows * 10) { v = cfg.tieArrows * 10; clamped = true; }
    return v;
  };
  const ends = (k) => Array.from({ length: cfg.ends }, (_, i) => read(`${k}${i}`));
  const closer = card.querySelector('[data-field="closer"]:checked');
  const ea = ends("ea"), eb = ends("eb");
  const mode = bracketMode(group);
  if (mode === "sets") {      // al elegir los puntos de uno, el otro se completa solo (2-0, 1-1, 0-2) si aún está vacío
    const m = /^(ea|eb)(\d)$/.exec(el.dataset.field || "");
    if (m) { const i = Number(m[2]), mine = m[1] === "ea" ? ea : eb, other = m[1] === "ea" ? eb : ea; if (mine[i] !== undefined && other[i] === undefined) other[i] = 2 - mine[i]; }
  }
  const score = Bracket.matchScore(bracketMode(group), ea, eb, cfg);
  // el marcador final solo existe cuando el partido ha terminado; mientras tanto se ve el parcial
  const data = { ea, eb, sa: score.complete ? score.sa : undefined, sb: score.complete ? score.sb : undefined,
                 tba: read("tba"), tbb: read("tbb"), closer: closer ? closer.value : undefined };
  if (data.sa !== data.sb) { delete data.tba; delete data.tbb; delete data.closer; }
  if (data.tba !== data.tbb) delete data.closer;
  const empty = [...ea, ...eb, data.tba, data.tbb, data.closer].every((v) => v === undefined);
  state.judge.results[group] = empty ? Bracket.clearResult(state.judge.results[group], match.id) : Bracket.setResult(state.judge.results[group], match, data);
  const removed = cleanBracket(group);
  if (removed) setNotice("judge", `Cambió el rival de ${removed} partido(s) posteriores: se borraron sus marcadores.`, "warn");
  if (clamped) setNotice("judge", `Puntuación limitada: una tanda de ${cfg.arrows} flechas suma como máximo ${cfg.max} y el desempate, ${cfg.tieArrows * 10}.`, "warn");
  audit(`Marcador ${match.id} (${bracketLabel(group)})`);
}

/* ---------- Registro de la competición ---------- */
function renderJudgeLog() {
  const log = state.judge.log;
  const susp = log.suspension;
  const stages = DATA.JUDGE_COMPETITION.rounds.concat(state.judge.log.hasBracket ? ["Eliminatorias"] : []);
  let html = judgeHeader("Registro de la competición", "");
  html += takeNotice("judge");
  html += `<form class="card" data-submit="judge-starts"><h2>Inicio de rondas</h2><div class="controls">${stages.map((s, i) => `<div><label for="start-${i}">${esc(s)}</label><input id="start-${i}" name="start-${i}" type="time" value="${esc(log.starts[s] || "")}"></div>`).join("")}</div>
    <div class="btn-row"><button class="btn primary" type="submit">Guardar horas</button></div></form>`;

  html += `<div class="card"><h2>Rondas de entrenamiento oficial</h2>`;
  html += log.training.length ? `<ul class="list">${log.training.map((t, i) => `<li><span>${esc(t.time)} · ${esc(t.note || "Entrenamiento oficial")}</span><button class="btn danger small" data-act="training-del" data-index="${i}">Quitar</button></li>`).join("")}</ul>` : `<p class="muted">Sin rondas de entrenamiento registradas.</p>`;
  html += `<form data-submit="judge-training"><div class="controls"><div><label for="tr-time">Hora</label><input id="tr-time" name="time" type="time"></div>
    <div><label for="tr-note">Nota (opcional)</label><input id="tr-note" name="note" placeholder="Ronda de entrenamiento 1"></div>
    <div style="flex:0 0 auto"><button class="btn" type="submit">Añadir</button></div></div></form></div>`;

  html += renderEntries(log);

  html += `<div class="card"><h2>Suspensión</h2>`;
  if (susp && susp.active) {
    html += msg(`<strong>⏸ Competición suspendida</strong> desde las ${esc(susp.time)}. Motivo: ${esc(susp.reason)}${susp.detail ? ` (${esc(susp.detail)})` : ""}.`, "bad");
    html += `<div class="btn-row"><button class="btn primary" data-act="resume">Reanudar competición</button></div>`;
  } else {
    html += `<form data-submit="judge-suspend"><div class="controls"><div><label for="su-reason">Motivo</label><select id="su-reason" name="reason">${options(DATA.SUSPENSION_REASONS.map((r) => [r, r]), "")}</select></div>
      <div><label for="su-detail">Detalle</label><input id="su-detail" name="detail" placeholder="Obligatorio si es «Otro»"></div>
      <div><label for="su-time">Hora</label><input id="su-time" name="time" type="time"></div></div>
      <div class="btn-row"><button class="btn danger" type="submit">Suspender competición</button></div></form>`;
    if (susp && !susp.active) html += `<p class="muted small-text">Última suspensión: ${esc(susp.reason)}, de las ${esc(susp.time)} a las ${esc(susp.resumed)}.</p>`;
  }
  html += `</div>`;
  html += `<div class="card"><h2>Acta</h2><p class="muted">El acta tiene su propia pestaña y recoge estos horarios.</p></div>`;
  return html;
}

/* Entradas a tanda: serie, nº de tanda, turno y hora. No van al acta; sirven de registro. */
const TURNS = [["AB", "AB"], ["CD", "CD"], ["-", "Sin letra"]];
const turnName = (t) => (t === "-" ? "Sin letra" : t);
/* La serie 1 empieza por AB y luego CD; la serie 2, por CD y luego AB. */
function turnOrder(series) { return series % 2 === 1 ? ["AB", "CD"] : ["CD", "AB"]; }

/* Siguiente entrada prevista: mismo número de tanda con el otro turno, o la tanda siguiente; al acabar la serie 1 se pasa a la 2. */
function nextEntry(last, perSeries) {
  if (!last) return { series: 1, end: 1, turn: turnOrder(1)[0] };
  const order = turnOrder(last.series);
  if (last.turn === "-") {
    return last.end >= perSeries ? { series: last.series + 1, end: 1, turn: "-" } : { series: last.series, end: last.end + 1, turn: "-" };
  }
  if (last.turn === order[0]) return { series: last.series, end: last.end, turn: order[1] };
  if (last.end >= perSeries) { const sr = last.series + 1; return { series: sr, end: 1, turn: turnOrder(sr)[0] }; }
  return { series: last.series, end: last.end + 1, turn: order[0] };
}

function renderEntries(log) {
  const e = log.entries || [];
  const per = log.perSeries || 10;
  const next = nextEntry(e[e.length - 1], per);
  const order = turnOrder(next.series);
  let html = `<form class="card" data-submit="judge-entry"><h2>Entradas a tanda</h2>
    <p class="muted small-text">Apunta la hora a la que entra cada turno. Con letras (AB y CD) el cronómetro se activa dos veces por tanda; sin letra, una. La serie 1 empieza por AB y luego CD; la serie 2, por CD y luego AB. Al acabar las tandas de la serie 1 se pasa a la serie 2. No se copia al acta.</p>
    <div class="controls"><div><label for="en-per">Tandas por serie</label><select id="en-per" data-change="log-per-series">${options([[6, "6 tandas (aire libre)"], [10, "10 tandas (sala)"]], per)}</select></div>
    <div><label for="en-series">Serie</label><select id="en-series" name="series">${options([[1, "Serie 1"], [2, "Serie 2"]], Math.min(next.series, 2))}</select></div>
    <div><label for="en-end">Tanda</label><input id="en-end" name="end" type="number" min="1" max="${per}" value="${next.end}"></div>
    <div><label for="en-turn">Turno</label><select id="en-turn" name="turn">${options(TURNS, next.turn)}</select></div>
    <div><label for="en-time">Hora</label><input id="en-time" name="time" type="time" value="${timeNow()}"></div>
    <div style="flex:0 0 auto"><button class="btn primary" type="submit">Registrar entrada</button></div></div>
    <p class="muted small-text">Orden previsto en la serie ${Math.min(next.series, 2)}: ${order.join(" → ")}. La hora se rellena con la actual; se puede cambiar.</p>`;
  html += e.length ? `<div class="table-wrap"><table class="agrid"><thead><tr><th>Serie</th><th>Tanda</th><th>Turno</th><th>Hora</th><th></th></tr></thead><tbody>${e.map((x, i) => `<tr><td>${x.series}</td><td>${x.end}</td><td>${esc(turnName(x.turn))}</td><td>${esc(x.time)}</td><td><button type="button" class="btn danger small" data-act="entry-del" data-index="${i}">Quitar</button></td></tr>`).join("")}</tbody></table></div>` : `<p class="muted">Sin entradas registradas.</p>`;
  return html + `</form>`;
}

const timeNow = () => { const d = new Date(); return `${pad(d.getHours())}:${pad(d.getMinutes())}`; };

function judgeFormSubmit(kind, form) {
  const log = state.judge.log;
  const val = (n) => (form.elements[n] ? form.elements[n].value.trim() : "");
  if (kind === "judge-starts") {
    DATA.JUDGE_COMPETITION.rounds.concat(log.hasBracket ? ["Eliminatorias"] : []).forEach((s, i) => { log.starts[s] = val(`start-${i}`); });
    audit("Horas de inicio de rondas actualizadas");
    setNotice("judge", "Horas de inicio guardadas.", "good");
  } else if (kind === "judge-entry") {
    if (!val("time")) { setNotice("judge", "Indica la hora de entrada.", "bad"); return; }
    const end = Number(val("end")), series = Number(val("series")), per = log.perSeries || 10;
    if (!(end >= 1 && end <= per)) { setNotice("judge", `El número de tanda va de 1 a ${per}.`, "bad"); return; }
    if (!log.entries) log.entries = [];
    if (log.entries.some((x) => x.series === series && x.end === end && x.turn === val("turn"))) { setNotice("judge", "Esa entrada ya está registrada.", "bad"); return; }
    log.entries.push({ series, end, turn: val("turn"), time: val("time") });
    audit(`Entrada a tanda registrada: serie ${series}, tanda ${end}, turno ${turnName(val("turn"))}, ${val("time")}`);
    setNotice("judge", "Entrada registrada.", "good");
  } else if (kind === "judge-training") {
    if (!val("time")) { setNotice("judge", "Indica la hora de la ronda de entrenamiento.", "bad"); return; }
    log.training.push({ time: val("time"), note: val("note") });
    audit(`Ronda de entrenamiento oficial añadida (${val("time")})`);
    setNotice("judge", "Ronda de entrenamiento añadida.", "good");
  } else if (kind === "judge-suspend") {
    const reason = val("reason"), detail = val("detail");
    if (reason.startsWith("Otro") && !detail) { setNotice("judge", "Con el motivo «Otro» hay que escribir el detalle.", "bad"); return; }
    log.suspension = { active: true, reason, detail, time: val("time") || timeNow() };
    audit(`Competición suspendida: ${reason}${detail ? ` (${detail})` : ""}`);
    setNotice("judge", "Competición suspendida.", "warn");
  }
}


/* ====================================================================
 * Acta de la competición (modelo: docs/referencias/)
 * ==================================================================== */
function newActa() {
  return { info: { name: null, place: "", install: DATA.JUDGE_COMPETITION.install || "", terrain: "", start: null, end: null, president: "" },
    rating: {}, checks: {}, text: {}, adapted: "", field3d: "", other: "", schedule: null, appeal: "",
    warnings: [], judges: [{ role: DATA.ACTA.JUDGE_ROLES[0] }, { role: DATA.ACTA.JUDGE_ROLES[1] }], sign: { name: "", date: "" } };
}

const aid = (path) => `acta-${path.replace(/\./g, "-")}`;

function actaGet(path) {
  return path.split(".").reduce((o, k) => (o == null ? o : o[k]), state.judge.acta);
}

function actaSet(path, value) {
  const keys = path.split(".");
  let o = state.judge.acta;
  keys.slice(0, -1).forEach((k) => { if (o[k] == null) o[k] = {}; o = o[k]; });
  o[keys[keys.length - 1]] = value;
}

const aInput = (path, label, fallback, type = "text") => `<div><label for="${aid(path)}">${esc(label)}</label><input id="${aid(path)}" type="${type}" data-change="acta-field" data-path="${path}" value="${esc(actaGet(path) ?? fallback ?? "")}"></div>`;
const aText = (path, label, fallback, rows = 3) => `<div><label for="${aid(path)}">${esc(label)}</label><textarea id="${aid(path)}" rows="${rows}" data-change="acta-field" data-path="${path}">${esc(actaGet(path) ?? fallback ?? "")}</textarea></div>`;
const aSelect = (path, label, list, defer) => `<div><label for="${aid(path)}">${esc(label)}</label><select id="${aid(path)}" data-change="acta-field" data-path="${path}"${defer ? ' data-defer="1"' : ""}>${options(list, actaGet(path) ?? "")}</select></div>`;

/* Datos que la app ya conoce. */
function actaScheduleText() {
  const log = state.judge.log;
  const retired = Object.values(state.judge.dns).filter(Boolean).length;
  const lines = ["HORARIOS DE LA COMPETICIÓN:"];
  log.training.forEach((t) => lines.push(`  ${t.note || "Práctica oficial"}: ${t.time}`));
  DATA.JUDGE_COMPETITION.rounds.concat(log.hasBracket ? ["Eliminatorias"] : []).forEach((r) => lines.push(`  ${r}: ${log.starts[r] || "hh:mm (sin registrar)"}`));
  if (log.suspension) {
    const sp = log.suspension;
    lines.push(`  Suspensión: ${sp.reason}${sp.detail ? ` (${sp.detail})` : ""} desde las ${sp.time}${sp.resumed ? ` hasta las ${sp.resumed}` : sp.active ? " (sin reanudar)" : ""}.`);
  }
  lines.push(`Se retiran ${retired} arqueros.`);
  return lines.join("\n");
}

/* Participación por categoría y sexo: arqueros presentados de cada grupo de la clasificación. */
function actaParticipation() {
  const table = DATA.ACTA.CATEGORIES.map((c) => ({ category: c, men: 0, women: 0 }));
  Object.entries(DATA.JUDGE_GROUPS).forEach(([key, group]) => {
    const [, cls, sex] = group.label.split(" · ");
    const present = group.rows.filter((r) => !state.judge.dns[r[0]]).length;
    const row = table.find((t) => t.category.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "") === cls.toLowerCase());
    if (row) { if (sex === "Hombre") row.men += present; else row.women += present; }
  });
  const ov = state.judge.acta.part || {};
  table.forEach((r, i) => { r.auto = { men: r.men, women: r.women }; if (ov[i] && ov[i].men !== "" && ov[i].men != null) r.men = Number(ov[i].men); if (ov[i] && ov[i].women !== "" && ov[i].women != null) r.women = Number(ov[i].women); });
  const total = { category: "Total", men: table.reduce((a, r) => a + r.men, 0), women: table.reduce((a, r) => a + r.women, 0) };
  return table.concat([total]);
}

function actaAverage() {
  const scores = DATA.ACTA.EVALUATION.map((_, i) => Number(actaGet(`rating.${i}.score`))).filter((n) => n > 0);
  return scores.length ? mean(scores) : null;
}

function renderActa() {
  const a = state.judge.acta, tab = state.judge.actaTab, T = DATA.ACTA;
  const rated = T.EVALUATION.filter((_, i) => Number(actaGet(`rating.${i}.score`)) > 0).length;
  const checked = T.CHECKS.filter((_, i) => actaGet(`checks.${i}.state`)).length;
  let html = `<div class="no-print">${judgeHeader("Acta de la competición", "Sigue el modelo de acta de la liga. Lo que la app ya sabe viene rellenado y se puede corregir; el resto lo escribe el juez.")}${takeNotice("judge")}</div>`;
  html += `<div class="tabs no-print" role="tablist" aria-label="Apartados del acta">${T.TABS.map(([id, label]) => `<button role="tab" aria-selected="${tab === id}" data-act="acta-tab" data-tab="${id}">${esc(label)}</button>`).join("")}</div>`;
  html += `<p class="muted small-text no-print">Evaluación: ${rated} de ${T.EVALUATION.length} · Comprobaciones revisadas: ${checked} de ${T.CHECKS.length} · Borrador: no se envía ni se guarda fuera del navegador.</p>`;

  if (!a.templated && a.info.install === "sala") { fillTemplate(false); a.templated = true; setNotice("judge", "Instalación: sala. Se han rellenado las frases habituales de sala en los campos vacíos; puedes cambiarlas.", "info"); }
  if (tab === "data" || tab === "checks" || tab === "notes") html += templateCard();
  if (tab === "data") {
    const part = actaParticipation();
    html += `<div class="card"><h2>Datos de la competición</h2><div class="controls">${aInput("info.name", "Nombre de la competición", DATA.JUDGE_COMPETITION.name)}${aInput("info.place", "Lugar de celebración", "")}</div>
      <div class="controls"><fieldset class="radios"><legend>Tipo de competición (instalación)</legend>${T.INSTALLATIONS.filter((x) => x[0]).map(([k, label]) => `<label class="radio"><input type="radio" name="install" id="${aid("info.install")}-${k}" data-change="acta-field" data-path="info.install" data-defer="1" value="${k}"${a.info.install === k ? " checked" : ""}> ${esc(label)}</label>`).join("")}</fieldset>${a.info.install === "aire" ? aSelect("info.terrain", "Terreno", T.TERRAINS) : ""}</div>
      <div class="controls">${aInput("info.start", "Día de inicio", DATA.JUDGE_COMPETITION.date, "date")}${aInput("info.end", "Día de finalización", DATA.JUDGE_COMPETITION.date, "date")}</div>
      <div class="controls">${aInput("info.president", "Presidente de la comisión de jueces", "")}</div></div>`;
    html += `<div class="card"><h2>Horarios</h2><p class="muted small-text">Se rellenan desde el registro de la competición (inicio de rondas, entrenamientos, suspensión y no presentados).</p>
      ${aText("schedule", "Horarios de la competición", actaScheduleText(), 8)}<div class="btn-row"><button class="btn small" data-act="acta-schedule-reset">Volver a generar desde el registro</button></div></div>`;
    html += `<div class="card"><h2>Participación</h2><p class="muted small-text">Viene calculada con los arqueros presentados de la clasificación, pero se puede corregir (por ejemplo, si alguien no se ha presentado).</p>
      <div class="table-wrap"><table><thead><tr><th>Categoría</th><th class="num">Hombres</th><th class="num">Mujeres</th><th class="num">Total</th></tr></thead><tbody>${part.map((r, i) => r.category === "Total" ? `<tr><td><strong>Total</strong></td><td class="num">${r.men}</td><td class="num">${r.women}</td><td class="num"><strong>${r.men + r.women}</strong></td></tr>`
        : `<tr><td>${esc(r.category)}</td><td class="num"><input type="number" min="0" id="${aid(`part.${i}.men`)}" aria-label="Hombres, ${esc(r.category)}" data-change="acta-field" data-defer="1" data-path="part.${i}.men" value="${r.men}" style="width:80px"></td><td class="num"><input type="number" min="0" id="${aid(`part.${i}.women`)}" aria-label="Mujeres, ${esc(r.category)}" data-change="acta-field" data-defer="1" data-path="part.${i}.women" value="${r.women}" style="width:80px"></td><td class="num"><strong>${r.men + r.women}</strong></td></tr>`).join("")}</tbody></table></div>
      <div class="btn-row"><button class="btn small" data-act="acta-part-reset">Volver a calcular desde la clasificación</button></div></div>`;
    html += `<div class="card"><h2>Eliminatorias</h2><label class="inline-label"><input type="checkbox" style="width:auto;min-height:0" data-change="log-bracket"${state.judge.log.hasBracket ? " checked" : ""}> Ha habido eliminatorias</label><p class="muted small-text">Si no las ha habido, la línea desaparece de los horarios y del acta impresa.</p></div>`;
  }

  if (tab === "eval") {
    const avg = actaAverage();
    html += `<div class="card"><h2>Evaluación</h2><p class="muted small-text">De 1 (escaso) a 5 (excelente), con un comentario por apartado.</p>${T.EVALUATION.map((label, i) => `<div class="controls"><div style="flex:0 0 240px">${aSelect(`rating.${i}.score`, label, [["", "Sin valorar"]].concat(T.RATINGS), true)}</div>${aInput(`rating.${i}.comment`, "Comentarios", "")}</div>`).join("")}
      <p style="margin-top:12px"><strong>Calificación general</strong> (promedio de las valoraciones): ${avg == null ? "—" : `${num(avg, 1)} de 5`}</p></div>`;
  }

  if (tab === "checks") {
    html += `<div class="card"><h2>Lista de comprobaciones</h2><p class="muted small-text">Marca cada punto y, si hace falta, una observación. El estado va siempre con texto y símbolo.</p>
      <div class="table-wrap"><table><thead><tr><th>Punto</th><th>Estado</th><th>Observación</th></tr></thead><tbody>${T.CHECKS.map((label, i) => `<tr><td>${esc(label)}</td>
      <td><select id="${aid(`checks.${i}.state`)}" aria-label="Estado de ${esc(label)}" data-change="acta-field" data-path="checks.${i}.state">${options(T.CHECK_STATES, actaGet(`checks.${i}.state`) ?? "")}</select></td>
      <td><input id="${aid(`checks.${i}.note`)}" aria-label="Observación de ${esc(label)}" data-change="acta-field" data-path="checks.${i}.note" value="${esc(actaGet(`checks.${i}.note`) ?? "")}"></td></tr>`).join("")}</tbody></table></div></div>`;
  }

  if (tab === "notes") {
    html += `<div class="card"><h2>Impresiones personales</h2>${T.NOTES.map(([key, label]) => aText(`text.${key}`, label, "", 3)).join("")}</div>`;
    html += `<div class="card"><h2>Jurado de apelación y sensaciones</h2>${aSelect("appeal", "¿Se ha recurrido al jurado de apelación?", [["", "—"], ["si", "Sí"], ["no", "No"]])}
      ${aText("adapted", "Competiciones de arco adaptado (por ejemplo, descalificaciones y cuándo las observaron los clasificadores)", "", 3)}
      ${aText("field3d", "Competiciones de campo y 3D", "", 3)}${aText("other", "Otros comentarios y observaciones adicionales", "", 3)}</div>`;
  }

  if (tab === "warn") {
    html += `<div class="card"><h2>Amonestaciones emitidas en el evento</h2>`;
    html += a.warnings.length ? `<div class="table-wrap"><table><thead><tr><th>Amonestación</th><th>Nombre</th><th>Cargo</th><th>Territorial</th><th>Comentarios</th><th></th></tr></thead><tbody>${a.warnings.map((w, i) => `<tr>
      <td><select id="${aid(`warnings.${i}.type`)}" aria-label="Tipo de amonestación" data-change="acta-field" data-path="warnings.${i}.type">${options(T.WARNINGS.map((x) => [x, x]), w.type || T.WARNINGS[0])}</select></td>
      <td><input id="${aid(`warnings.${i}.name`)}" aria-label="Nombre" data-change="acta-field" data-path="warnings.${i}.name" value="${esc(w.name || "")}"></td>
      <td><input id="${aid(`warnings.${i}.role`)}" aria-label="Cargo" data-change="acta-field" data-path="warnings.${i}.role" value="${esc(w.role || "")}"></td>
      <td><input id="${aid(`warnings.${i}.territory`)}" aria-label="Territorial" data-change="acta-field" data-path="warnings.${i}.territory" value="${esc(w.territory || "")}"></td>
      <td><input id="${aid(`warnings.${i}.comment`)}" aria-label="Comentarios" data-change="acta-field" data-path="warnings.${i}.comment" value="${esc(w.comment || "")}"></td>
      <td><button class="btn danger small" data-act="acta-del" data-list="warnings" data-index="${i}">Quitar</button></td></tr>`).join("")}</tbody></table></div>` : `<p class="muted">Sin amonestaciones registradas.</p>`;
    html += `<div class="btn-row"><button class="btn" data-act="acta-add" data-list="warnings">+ Añadir amonestación</button></div></div>`;
  }

  if (tab === "people") {
    html += `<div class="card"><h2>Relación de jueces de la competición</h2><div class="table-wrap"><table><thead><tr><th>Nombre y apellidos</th><th>Cargo</th><th>Número de licencia</th><th>Categoría de juez</th><th></th></tr></thead><tbody>${a.judges.map((j, i) => `<tr>
      <td><input id="${aid(`judges.${i}.name`)}" aria-label="Nombre y apellidos" data-change="acta-field" data-path="judges.${i}.name" value="${esc(j.name || "")}"></td>
      <td><select id="${aid(`judges.${i}.role`)}" aria-label="Cargo" data-change="acta-field" data-path="judges.${i}.role">${options(T.JUDGE_ROLES.map((x) => [x, x]), j.role || T.JUDGE_ROLES[2])}</select></td>
      <td><input id="${aid(`judges.${i}.license`)}" aria-label="Número de licencia" data-change="acta-field" data-path="judges.${i}.license" value="${esc(j.license || "")}"></td>
      <td><select id="${aid(`judges.${i}.category`)}" aria-label="Categoría de juez" data-change="acta-field" data-path="judges.${i}.category">${options([["", "—"]].concat(T.JUDGE_CATEGORIES.map((x) => [x, x])), j.category || "")}</select></td>
      <td><button class="btn danger small" data-act="acta-del" data-list="judges" data-index="${i}">Quitar</button></td></tr>`).join("")}</tbody></table></div>
      <div class="btn-row"><button class="btn" data-act="acta-add" data-list="judges">+ Añadir juez</button></div></div>`;
    html += `<div class="card"><h2>Escudo de la cabecera</h2><div><label for="logo-image">Imagen del escudo (PNG o JPG, máximo 500 KB)</label><input id="logo-image" type="file" accept="image/png,image/jpeg" data-change="acta-logo-image">
      ${a.logo ? `<p><img src="${a.logo}" alt="Escudo cargado" style="max-height:70px"> <button class="btn small" data-act="acta-logo-clear">Quitar escudo</button></p>` : `<p class="muted small-text">Sin imagen: el acta se imprime sin escudo. El escudo no viene con la aplicación; se inserta aquí y solo queda en este navegador.</p>`}</div></div>
    <div class="card"><h2>Firma</h2><div class="controls">${aInput("sign.name", "Firma del presidente de la comisión de jueces (Fdo.)", "")}${aInput("sign.date", "Fecha", todayIso(), "date")}</div>
      <div style="margin-top:10px"><label for="sign-image">Imagen de la firma (PNG o JPG, máximo 500 KB)</label><input id="sign-image" type="file" accept="image/png,image/jpeg" data-change="acta-sign-image">
      ${a.sign.image ? `<p><img src="${a.sign.image}" alt="Firma cargada" style="max-height:90px;border:1px solid #cbd5e1;background:#fff"> <button class="btn small" data-act="acta-sign-clear">Quitar firma</button></p>` : `<p class="muted small-text">Sin imagen: se imprime solo el nombre. Es la imagen de la firma, no una firma electrónica con certificado.</p>`}</div></div>`;
  }

  if (tab === "final") html += renderActaFinal();
  return html;
}


/* ---------- Frases habituales del acta ---------- */
function templateSrc() {
  return state.judge.templateSource === "mine" && state.judge.template ? state.judge.template : DATA.ACTA.TEMPLATES.sala;
}

/* Rellena con las frases habituales; por defecto solo los campos vacíos, para no pisar lo escrito. */
function fillTemplate(overwrite) {
  const src = templateSrc(), T = DATA.ACTA;
  T.CHECKS.forEach((label, i) => {
    const v = (src.checks || {})[label];
    if (!v) return;
    if (overwrite || !actaGet(`checks.${i}.note`)) actaSet(`checks.${i}.note`, v);
    if (!actaGet(`checks.${i}.state`)) actaSet(`checks.${i}.state`, "ok");
  });
  Object.entries(src.notes || {}).forEach(([k, v]) => { if (overwrite || !state.judge.acta.text[k]) state.judge.acta.text[k] = v; });
}

function saveTemplate() {
  const a = state.judge.acta, t = { checks: {}, notes: {} };
  DATA.ACTA.CHECKS.forEach((label, i) => { const v = actaGet(`checks.${i}.note`); if (v) t.checks[label] = v; });
  Object.entries(a.text).forEach(([k, v]) => { if (v) t.notes[k] = v; });
  state.judge.template = t;
  state.judge.templateSource = "mine";
}

function templateCard() {
  const mine = !!state.judge.template, src = state.judge.templateSource === "mine" && mine ? "mine" : "sala";
  const seg = (val, text, off) => `<button type="button" data-act="acta-template-source" data-value="${val}" aria-pressed="${src === val}"${off ? " disabled" : ""}>${text}</button>`;
  return `<div class="card no-print"><h2>Frases habituales</h2><p class="muted small-text">Muchas respuestas se repiten de una competición a otra. Se rellenan con la frase y después se pueden cambiar. Al elegir «Sala» como instalación se rellenan solas los campos vacíos.</p>
    <div class="seg" role="group" aria-label="Origen de las frases">${seg("sala", "Sala (acta de ejemplo)")}${seg("mine", "Mis frases guardadas", !mine)}</div>
    <div class="btn-row"><button class="btn small" data-act="acta-fill" data-mode="empty">Rellenar los campos vacíos</button><button class="btn small" data-act="acta-fill" data-mode="all">Reemplazar todos</button><button class="btn small" data-act="acta-template-save">Guardar las respuestas actuales como mis frases</button></div>
    <p class="muted small-text">Solo hay frases de sala, sacadas del acta de ejemplo. Para aire libre, campo y 3D se guardan las de tu primera acta con «Guardar las respuestas actuales».</p></div>`;
}

/* Vista final imprimible, con el orden del modelo. */
function renderActaFinal() {
  const a = state.judge.acta, T = DATA.ACTA;
  const v = (path, fallback) => esc(actaGet(path) ?? fallback ?? "") || "";
  const nl = (t) => esc(t || "").replace(/\n/g, "<br>");
  const box = (on) => (on ? "☒" : "☐");
  const lab = (list, k) => (list.find((x) => x[0] === k) || [])[1];
  const inst = a.info.install;
  const terrain = inst === "aire" && a.info.terrain ? ` (${esc(lab(T.TERRAINS, a.info.terrain))})` : "";
  const avg = actaAverage(), part = actaParticipation();
  const head = `<div class="acta-head">${a.logo ? `<img src="${a.logo}" alt="Escudo">` : ""}<span>Informe/Acta de competición Aire Libre y Sala</span></div>`;
  const band = (t) => `<div class="band">${t}</div>`;
  const evalRows = T.EVALUATION.map((label, i) => { const sc = Number(actaGet(`rating.${i}.score`)) || 0;
    return `<tr><th class="l">${esc(label)}</th>${[1, 2, 3, 4, 5].map((n) => `<td class="c">${box(sc === n)}</td>`).join("")}</tr><tr><td class="l small"><em>Comentarios</em></td><td colspan="5" class="l">${nl(actaGet(`rating.${i}.comment`) || "")}</td></tr>`; }).join("");
  const checkRows = T.CHECKS.map((label, i) => { const st = actaGet(`checks.${i}.state`) || "", note = actaGet(`checks.${i}.note`) || "";
    return `<tr><th class="l">${esc(label)}</th><td class="l">${esc(note || (st ? (T.CHECK_STATES.find((x) => x[0] === st) || [])[1] : "") || "")}</td></tr>`; }).join("");
  const notesRows = T.NOTES.map(([key, label]) => `<p class="q">${esc(label.toUpperCase())}</p><p>${nl(a.text[key] || "") || "&nbsp;"}</p>`).join("");
  const warnRows = (a.warnings.length ? a.warnings : T.WARNINGS.map((x) => ({ type: x, empty: true }))).map((w) => `<tr><td class="l">${esc(w.type || T.WARNINGS[0])}</td><td>${esc(w.name || "")}</td><td>${esc(w.role || "")}</td><td>${esc(w.territory || "")}</td><td>${esc(w.comment || "")}</td></tr>`).join("");
  const sign = a.sign.image ? `<img class="sign-img" src="${a.sign.image}" alt="Firma">` : "";
  return `<div class="card"><div class="btn-row no-print" style="margin:0 0 10px"><button class="btn primary" data-act="print">Imprimir o guardar como PDF</button></div>
    <p class="muted small-text no-print">Al imprimir: papel A4 vertical, márgenes predeterminados y sin «Encabezados y pies de página» del navegador; la cabecera y la numeración las pone el acta.</p>
    <div class="sheet acta-sheet">
    <section class="acta-page">${head}${band("Datos de la competición")}
      <table class="agrid"><tbody><tr><th class="l w">Nombre de la competición</th><td class="l" colspan="2">${v("info.name", DATA.JUDGE_COMPETITION.name)}</td></tr>
      <tr><th class="l w">Lugar de celebración</th><td class="l">${v("info.place")}</td><td class="l inst">Sala ${box(inst === "sala")} · Aire libre ${box(inst === "aire")}${terrain}<br>Campo ${box(inst === "campo")} · 3D ${box(inst.startsWith("3d"))}${inst.startsWith("3d") ? ` (${esc(lab(T.INSTALLATIONS, inst).replace("3D ", ""))})` : ""}</td></tr>
      <tr><th class="l w">Fecha del evento</th><td class="l" colspan="2"><strong>Día de inicio:</strong> ${dmy(a.info.start || DATA.JUDGE_COMPETITION.date)} &nbsp; <strong>Día de finalización:</strong> ${dmy(a.info.end || DATA.JUDGE_COMPETITION.date)}</td></tr>
      <tr><th class="l w">Presidente de la comisión de jueces</th><td class="l" colspan="2">${v("info.president")}</td></tr></tbody></table>
      ${band("Evaluación")}<table class="agrid lbl"><thead><tr><th></th>${T.RATINGS.map((r) => `<th class="c small">${esc(r[1].replace(" · ", " = "))}</th>`).join("")}</tr></thead><tbody>${evalRows}
      <tr><th class="l">Calificación general <span class="small">(promedio de las valoraciones)</span></th><td colspan="5" class="l">${avg == null ? "" : num(avg, 1)}</td></tr></tbody></table></section>
    <section class="acta-page">${head}${band("Lista de comprobaciones")}<table class="agrid lbl dense"><tbody>${checkRows}</tbody></table></section>
    <section class="acta-page">${head}${band("Impresiones personales")}${notesRows}
      ${band("Amonestaciones emitidas en el evento")}<table class="agrid"><thead><tr><th>Amonestación</th><th>Nombre</th><th>Cargo</th><th>Territorial</th><th>Comentarios</th></tr></thead><tbody>${warnRows}</tbody></table>
      <p class="q">¿SE HA RECURRIDO AL JURADO DE APELACIÓN? &nbsp; SÍ ${box(a.appeal === "si")} &nbsp; NO ${box(a.appeal === "no")}</p></section>
    <section class="acta-page">${head}${band("Sensaciones personales")}
      <p class="q">COMPETICIONES ARCO ADAPTADO</p><p>${nl(a.adapted) || "&nbsp;"}</p><p class="q">COMPETICIONES DE CAMPO Y 3D</p><p>${nl(a.field3d) || "&nbsp;"}</p>
      <p class="q">OTROS COMENTARIOS / OBSERVACIONES ADICIONALES</p><p>${nl(a.other) || "&nbsp;"}</p>
      <p>${nl(a.schedule ?? actaScheduleText())}</p>
      ${band("Verificación de la revisión")}<table class="agrid"><tbody><tr><th class="l w">Firma del presidente de la comisión de jueces</th><td class="l">Fdo: ${v("sign.name")}${sign}</td><th class="l">Fecha</th><td>${dmy(a.sign.date || todayIso())}</td></tr></tbody></table>
      ${band("Datos de participación de competición")}<table class="agrid"><thead><tr><th>Categoría</th><th>Hombres</th><th>Mujeres</th><th>Total</th></tr></thead><tbody>${part.map((r) => `<tr><td class="l">${r.category === "Total" ? "<strong>TOTAL</strong>" : esc(r.category.toUpperCase())}</td><td>${r.men || ""}</td><td>${r.women || ""}</td><td>${r.men + r.women || ""}</td></tr>`).join("")}</tbody></table>
      ${band("Relación de los jueces de la competición")}<table class="agrid"><thead><tr><th>Nombre y apellidos</th><th>Cargo</th><th>Número de licencia</th><th>Categoría de juez</th></tr></thead><tbody>${a.judges.map((j) => `<tr><td>${esc(j.name || "")}</td><td>${esc(j.role || "")}</td><td>${esc(j.license || "")}</td><td>${esc(j.category || "")}</td></tr>`).join("")}</tbody></table></section>
    </div></div>`;
}

/* ====================================================================
 * Administración
 * ==================================================================== */
/* Controles automáticos de un archivo subido por un arquero. */
/* Controles por fila (suma de rondas y máximo posible) y del archivo (legible, sin duplicar). */
function rowIssues(u, r) {
  const sum = r[1].reduce((x, y) => x + y, 0), out = [];
  if (sum !== r[2]) out.push(`las rondas suman ${sum} y el total es ${r[2]}`);
  if (r[2] > u.max) out.push(`${r[2]} supera el máximo posible (${u.max})`);
  return out;
}
function checkUpload(u) {
  const bad = u.rows.filter((r) => rowIssues(u, r).length);
  return [
    { ok: /\.pdf$/i.test(u.file), text: "El archivo se puede leer" },
    { ok: !u.rows.some((r) => r[1].reduce((x, y) => x + y, 0) !== r[2]), text: "Las rondas suman el total en todas las filas" },
    { ok: !u.rows.some((r) => r[2] > u.max), text: `Ninguna fila supera el máximo posible (${u.max ?? "—"})` },
    { ok: !u.dup, text: "No está duplicado" },
  ].concat(bad.length ? [{ ok: false, text: `Filas con problema: ${bad.map((r) => r[0]).join(", ")}` }] : []);
}
const uploadPasses = (u) => checkUpload(u).every((c) => c.ok);

function renderDuplicates() {
  const list = state.admin.duplicates;
  let html = `<div class="page-head"><h1>Posibles duplicados</h1><p class="muted">Fichas que podrían ser la misma persona. Nada se fusiona sin tu confirmación.</p></div>${takeNotice("admin")}`;
  if (!list.length) return html + `<div class="card">${msg("✔ No quedan posibles duplicados.", "good")}</div>`;
  return html + `<div class="card"><ul class="list">${list.map((d) => `<li><span><strong>${esc(d.a)}</strong> y <strong>${esc(d.b)}</strong><br><span class="muted small-text">${esc(d.reason)}</span></span>
    <span class="btn-row" style="margin:0"><button class="btn primary small" data-act="dup-merge" data-id="${d.id}">Fusionar</button><button class="btn small" data-act="dup-distinct" data-id="${d.id}">Son distintos</button></span></li>`).join("")}</ul></div>`;
}

function renderPdf() {
  const a = state.admin;
  let html = `<div class="page-head"><h1>Carga de PDF</h1><p class="muted">Sube los PDF de la federación y ejecuta el proceso. El lector se elige solo según el formato.</p></div>${takeNotice("admin")}`;
  html += msg("Simulación del prototipo: no se sube nada. En la aplicación real el proceso es Raw → Silver → Gold (<code>python main.py</code>). Los PDF y los nombres no se publican.", "info");
  html += `<div class="card"><label for="pdf-input">Archivos PDF</label><input id="pdf-input" type="file" accept=".pdf,application/pdf" multiple data-change="pdf-pick">
    <p class="muted small-text">${a.pdfFiles.length ? `Seleccionados: ${a.pdfFiles.map(esc).join(", ")}` : "Ninguno seleccionado."}</p>
    <div class="btn-row"><button class="btn primary" data-act="pdf-run"${a.pdfFiles.length ? "" : " disabled"}>Ejecutar proceso</button></div>`;
  if (a.pdfLog.length) html += `<pre class="log" aria-label="Salida del proceso">${a.pdfLog.map(esc).join("\n")}</pre>`;
  return html + `</div>`;
}

function renderUploadPreview(u) {
  if (u.unread) return `<div class="card" id="upload-preview"><h2>Vista previa: ${esc(u.file)}</h2>
    <p class="muted">${esc(u.competition)} · ${esc(u.kind || "")} · <strong>${esc(u.region)}</strong> · subido por ${esc(u.by)}.</p>
    ${msg("Maqueta: aquí se mostrarían las filas que lee el proceso de carga (posición, licencia, atleta, club, series, total, 10 y 9) con los controles por fila. El prototipo no lee el PDF.", "info")}
    <div class="btn-row"><button class="btn" data-act="up-preview-close">Cerrar vista previa</button></div></div>`;
  const rows = u.rows.map((r) => { const iss = rowIssues(u, r); return `<tr><td>${esc(r[0])}</td><td>${r[1].join(" + ")}</td><td class="num">${r[2]}</td><td>${iss.length ? tag("✖ " + iss.join("; "), "bad") : tag("✔ Correcta", "good")}</td></tr>`; }).join("");
  return `<div class="card" id="upload-preview"><h2>Vista previa: ${esc(u.file)}</h2>
    <p class="muted">${esc(u.competition)} · <strong>${esc(u.region)}</strong> · subido por ${esc(u.by)} · máximo posible ${u.max}. Una misma liga puede existir en varias comunidades: la comunidad evita mezclarlas.</p>
    <div class="table-wrap"><table><thead><tr><th>Arquero</th><th>Rondas</th><th class="num">Total</th><th>Control</th></tr></thead><tbody>${rows}</tbody></table></div>
    <div class="btn-row"><button class="btn" data-act="up-preview-close">Cerrar vista previa</button></div></div>`;
}

function renderUploads() {
  const ups = state.admin.uploads;
  const pending = ups.filter((u) => !u.status);
  const fail = pending.filter((u) => !uploadPasses(u));
  const pass = pending.filter(uploadPasses);
  const done = ups.filter((u) => u.status);
  const pv = ups.find((u) => u.id === state.admin.preview);
  let html = pv ? renderUploadPreview(pv) : "";
  html += `<div class="page-head"><h1>Archivos subidos por arqueros</h1><p class="muted">Revisión por excepción: los que pasan los controles quedan provisionales y se aprueban de una vez; solo se miran los que fallan.</p></div>${takeNotice("admin")}`;
  html += `<div class="card"><h2>Requieren revisión (${fail.length})</h2>`;
  html += fail.length ? `<ul class="list">${fail.map((u) => `<li><span><strong>${esc(u.file)}</strong> · ${esc(u.by)} · ${esc(u.competition)} · <strong>${esc(u.region)}</strong><ul>${checkUpload(u).map((c) => `<li style="display:block;border:0;padding:0">${c.ok ? "✔" : "✖"} ${esc(c.text)}</li>`).join("")}</ul></span>
    <span class="btn-row" style="margin:0"><button class="btn small" data-act="up-preview" data-id="${u.id}">Vista previa</button><button class="btn small" data-act="up-approve" data-id="${u.id}">Aprobar igualmente</button><button class="btn danger small" data-act="up-reject" data-id="${u.id}">Rechazar</button></span></li>`).join("")}</ul>` : `<p class="muted">Ninguno falla los controles.</p>`;
  html += `</div><div class="card"><h2>Pasan los controles: provisionales (${pass.length})</h2>
    <p class="muted small-text">Mientras no se aprueben, solo afectan al promedio de quien los subió.</p>`;
  if (pass.length) {
    html += `<div class="table-wrap"><table><thead><tr><th>Archivo</th><th>Arquero</th><th>Competición</th><th>Comunidad</th><th class="num">Filas</th><th></th><th>Estado</th></tr></thead><tbody>${pass.map((u) => `<tr><td>${esc(u.file)}</td><td>${esc(u.by)}</td><td>${esc(u.competition)}</td><td>${esc(u.region)}</td><td class="num">${u.unread ? "—" : u.rows.length}</td><td><button class="btn small" data-act="up-preview" data-id="${u.id}">Vista previa</button></td><td>${tag("◔ Provisional", "info")}</td></tr>`).join("")}</tbody></table></div>
    <div class="btn-row"><button class="btn primary" data-act="up-approve-all">Aprobar los ${pass.length} provisionales</button></div>`;
  } else html += `<p class="muted">No hay archivos provisionales.</p>`;
  html += `</div>`;
  if (done.length) html += `<div class="card"><h2>Resueltos</h2><ul class="list">${done.map((u) => `<li><span>${esc(u.file)} · ${esc(u.by)}</span>${u.status === "approved" ? tag("✔ Aprobado", "good") : tag("✖ Rechazado", "bad")}</li>`).join("")}</ul></div>`;
  return html;
}

function renderClubs() {
  const aliases = state.admin.aliases;
  let html = `<div class="page-head"><h1>Alias de club</h1><p class="muted">Nombres distintos que son el mismo club. Los resultados se agrupan con el nombre oficial.</p></div>${takeNotice("admin")}`;
  html += `<div class="card"><div class="table-wrap"><table><thead><tr><th>Alias</th><th>Club oficial</th><th></th></tr></thead><tbody>${aliases.map((a, i) => `<tr><td>${esc(a.alias)}</td><td>${esc(a.club)}</td><td><button class="btn danger small" data-act="alias-del" data-index="${i}">Quitar</button></td></tr>`).join("")}</tbody></table></div></div>`;
  html += `<form class="card" data-submit="alias-add"><h2>Añadir alias</h2><div class="controls"><div><label for="al-alias">Alias</label><input id="al-alias" name="alias"></div>
    <div><label for="al-club">Club oficial</label><input id="al-club" name="club"></div><div style="flex:0 0 auto"><button class="btn primary" type="submit">Añadir</button></div></div></form>`;
  return html;
}

function renderAudit() {
  return `<div class="page-head"><h1>Registro de cambios</h1><p class="muted">Quién hizo qué y cuándo. Se rellena con cada acción de la demostración.</p></div>
    <div class="card"><div class="table-wrap"><table><thead><tr><th>Cuándo</th><th>Quién</th><th>Qué</th></tr></thead><tbody>${state.audit.map((r) => `<tr><td>${esc(r.at)}</td><td>${esc(r.who)}</td><td>${esc(r.text)}</td></tr>`).join("")}</tbody></table></div></div>`;
}

function runPdfProcess() {
  const a = state.admin;
  const n = a.pdfFiles.length;
  a.pdfLog = [`Raw: ${n} archivo(s) copiados a data/raw (simulado)`, "Silver: lectura de PDF, calidad y seudónimos (simulado)", "Gold: tablas regeneradas (simulado)", "Fin. En la aplicación real: python main.py"];
  audit(`Proceso de carga ejecutado (simulado) con ${n} archivo(s)`);
  setNotice("admin", "Proceso ejecutado (simulación).", "good");
}



/* ====================================================================
 * Administración del calendario: las filas leídas del PDF quedan pendientes hasta que la administradora las confirma
 * ==================================================================== */
const CAL_DEMO_ROWS = [
  { name: "Liga de Sala 5ª tirada (ejemplo)", days: 62, type: "indoor", venue: "Pabellón ficticio de demostración", assumed: true, warning: "El calendario marca la semana, no el día: fecha supuesta (domingo); confirmar." },
  { name: "3D Indoor (ejemplo)", days: 75, type: "3d", venue: "", assumed: true, warning: "Aplazada en el calendario; sin sede ni fecha cierta." },
  { name: "Campeonato de ejemplo", days: 110, type: "outdoor", venue: "Campo de tiro ficticio «Las Pruebas»", assumed: false, warning: "" },
];

function renderCalendarAdmin() {
  const a = state.admin, today = todayIso();
  let html = `<div class="page-head"><h1>Calendario</h1><p class="muted">Carga el calendario de la federación, revisa las filas leídas y publícalas. Desde aquí también se anula una competición o se cambia su sede; los arqueros ven el aviso.</p></div>${takeNotice("admin")}`;
  html += `<div class="card"><h2>Cargar calendario</h2>${msg("Simulación del prototipo: no lee el PDF. En la aplicación real lo hace <code>tools/read_calendar.py</code> (o la pestaña «Calendario» de Streamlit): reconoce el formato RFETA o Cantabria y deja las filas por revisar. El botón añade tres filas de ejemplo.", "info")}
    <label for="cal-input">Archivo PDF del calendario</label><input id="cal-input" type="file" accept=".pdf,application/pdf">
    <div class="btn-row"><button class="btn primary" data-act="cal-read">Leer calendario (simulación)</button></div></div>`;
  html += `<div class="card"><h2>Pendientes de revisión (${a.pending.length})</h2>`;
  html += a.pending.length ? `<div class="table-wrap"><table><thead><tr><th>Competición</th><th>Fecha</th><th>Sede</th><th>Aviso</th><th></th></tr></thead><tbody>${a.pending.map((p) => `<tr>
      <td>${esc(p.name)}</td>
      <td><input type="date" aria-label="Fecha de ${esc(p.name)}" value="${esc(p.date)}" data-change="cal-pend-date" data-id="${p.id}"></td>
      <td><input type="text" aria-label="Sede de ${esc(p.name)}" value="${esc(p.venue)}" data-change="cal-pend-venue" data-id="${p.id}"></td>
      <td>${p.warning ? tag(p.warning, "warn") : tag("✔ Sin avisos", "good")}</td>
      <td><button class="btn small primary" data-act="cal-publish" data-id="${p.id}">Publicar</button> <button class="btn small" data-act="cal-discard" data-id="${p.id}">Descartar</button></td></tr>`).join("")}</tbody></table></div>`
    : msg("No hay filas pendientes.", "info");
  html += `</div>`;
  const published = a.events.slice().sort((x, y) => x.date.localeCompare(y.date));
  html += `<div class="card"><h2>Próximas competiciones publicadas</h2>${published.length ? `<ul class="list">${published.map((e) => `<li><span><strong${e.status === "cancelled" ? ' class="cancelled"' : ""}>${esc(e.name)}</strong> ${tag(TYPE_NAMES[e.type] || e.type, "neutral")}<br>${dmy(e.date)}${e.date < today ? " (pasada)" : ""}
      <br><label class="small-text" for="ev-venue-${e.id}">Sede</label> <input id="ev-venue-${e.id}" type="text" value="${esc(e.venue)}" data-change="cal-venue" data-id="${e.id}">
      ${e.status === "venue_changed" ? `<br><span class="small-text">Antes: ${esc(e.previousVenue || "sin indicar")}</span>` : ""}</span>
      <span>${e.status === "cancelled" ? `${tag("Anulada", "bad")} <button class="btn small" data-act="cal-restore" data-id="${e.id}">Restaurar</button>` : `${e.status === "venue_changed" ? tag("Sede cambiada", "warn") + " " : ""}<button class="btn small" data-act="cal-cancel" data-id="${e.id}">Anular</button>`}</span></li>`).join("")}</ul>` : msg("No hay competiciones publicadas.", "info")}</div>`;
  html += `<div class="card"><h2>Añadir una competición a mano</h2><form data-submit="cal-add"><div class="controls">
    <div><label for="cal-name">Nombre</label><input id="cal-name" name="name" type="text" required maxlength="80"></div>
    <div><label for="cal-date">Fecha</label><input id="cal-date" name="date" type="date" required></div>
    <div><label for="cal-type">Modalidad</label><select id="cal-type" name="type"><option value="indoor">Sala</option><option value="outdoor">Aire libre</option><option value="3d">3D</option><option value="field">Campo</option></select></div>
    <div><label for="cal-venue">Sede</label><input id="cal-venue" name="venue" type="text" maxlength="80"></div>
    <div><label for="cal-place">Localidad</label><input id="cal-place" name="place" type="text" maxlength="80"></div>
    </div><div class="btn-row"><button class="btn primary" type="submit">Añadir</button></div></form></div>`;
  return html;
}

function calEvent(id) { return state.admin.events.find((e) => e.id === id); }

function calAdd(form) {
  const f = form.elements, name = f.name.value.trim();
  if (!name || !f.date.value) { setNotice("admin", "Indica el nombre y la fecha.", "bad"); return; }
  state.admin.events.push({ id: `fa${state.admin.nextEventId++}`, name, date: f.date.value, type: f.type.value, venue: f.venue.value.trim(), place: f.place.value.trim(), status: "ok" });
  audit(`Calendario: añadida «${name}»`);
  setNotice("admin", "Competición añadida al calendario.", "good");
}

/* ====================================================================
 * Subir una competición (arquero): llega a Administración para su revisión
 * ==================================================================== */
const UPLOAD_STATUS = { approved: ["✔ Aprobado", "good"], rejected: ["✖ Rechazado", "bad"] };
const UPLOAD_TYPES = [["sala", "Sala"], ["aire", "Aire libre"], ["campo", "Campo"], ["3d", "3D"]];

function renderUpload() {
  const id = myArcherId();
  const mine = state.admin.uploads.filter((u) => u.by === id).slice().reverse();
  let html = `<div class="page-head"><h1>Subir competición</h1><p class="muted">Sube el PDF con el listado de resultados de una competición que no esté en tu ficha. La administración lo revisa antes de darlo por bueno.</p></div>${takeNotice("upload")}`;
  html += `<form class="card" data-submit="upload-add" novalidate><h2>Nuevo archivo</h2>
    <div class="controls"><div><label for="up-type">Tipo de competición</label><select id="up-type" name="type">${options(UPLOAD_TYPES, "sala")}</select></div>
    <div><label for="up-region">Comunidad autónoma</label><select id="up-region" name="region">${options([["", "Elige una"]].concat(DATA.REGIONS.map((r) => [r, r])), "")}</select></div></div>
    <p class="muted small-text">Una misma liga puede existir en varias comunidades; la comunidad evita que se mezclen.</p>
    <div class="controls"><div><label for="up-file">Archivo PDF con el listado de resultados</label><input id="up-file" name="file" type="file" accept=".pdf,application/pdf"></div>
    <div><label for="up-comp">Nombre de la competición</label><input id="up-comp" name="competition" autocomplete="off"></div></div>
    <div class="btn-row"><button class="btn primary" type="submit">Enviar a revisión</button></div>
    ${msg("Maqueta: el PDF no se sube a ningún sitio y no cambia tu ficha. En la aplicación real lo lee el proceso de carga (posición, licencia, atleta, club, series y total) y los PDF no se publican.", "info")}</form>`;
  html += `<div class="card"><h2>Mis archivos enviados (${mine.length})</h2>`;
  html += mine.length ? `<ul class="list">${mine.map((u) => { const st = UPLOAD_STATUS[u.status]; return `<li><span><strong>${esc(u.competition)}</strong> · ${esc(u.region)}<br><span class="muted small-text">${esc(u.file)}</span></span>${st ? tag(st[0], st[1]) : tag("◔ En revisión", "info")}</li>`; }).join("")}</ul>` : `<p class="muted">Todavía no has enviado ninguno.</p>`;
  return html + `</div>`;
}

function addUpload(form) {
  const f = form.elements, file = f.file.files && f.file.files[0];
  const bad = (t) => setNotice("upload", t, "bad");
  if (!file || !/\.pdf$/i.test(file.name)) return bad("Elige un archivo PDF.");
  if (!f.competition.value.trim()) return bad("Escribe el nombre de la competición.");
  if (!f.region.value) return bad("Elige la comunidad autónoma.");
  const type = UPLOAD_TYPES.find((t) => t[0] === f.type.value);
  state.admin.uploads.push({ id: `ux${state.nextUploadId++}`, by: myArcherId(), file: file.name, region: f.region.value, kind: type[1], competition: f.competition.value.trim(), max: null, dup: false, unread: true, rows: [] });
  audit(`Archivo subido para revisión: ${file.name} (${f.region.value})`);
  setNotice("upload", "Archivo enviado a revisión. La administración lo verá en «Archivos subidos».", "good");
}

/* ====================================================================
 * Avisos del entrenador al arquero (notas cortas, en un solo sentido: sin chat porque hay menores)
 * ==================================================================== */
const NOTE_KINDS = [["Entrenamiento", "Entrenamiento"], ["Competición", "Competición"], ["Material", "Material"], ["General", "General"]];
const NOTE_MAX = 140;

/* Solo se ven los avisos de entrenadores con acceso vigente. */
function notesFor(archerId) {
  return state.notes.filter((n) => n.archer === archerId && state.consents.some((c) => c.archer === archerId && c.coach === n.coach && isActive(c)));
}
const unreadNotes = (archerId) => notesFor(archerId).filter((n) => !n.read).length;

function renderCoachNotes(archerId) {
  const sent = state.notes.filter((n) => n.archer === archerId && n.coach === state.user).slice().reverse();
  let html = `<form class="card" data-submit="coach-note" data-archer="${archerId}" novalidate><h2>Enviar un aviso a ${esc(coachArcherLabel(archerId))}</h2>
    <p class="muted small-text">Nota corta de un solo sentido: el arquero la lee y no responde aquí.</p>
    <div class="controls"><div style="flex:0 0 190px"><label for="note-kind">Tipo</label><select id="note-kind" name="kind">${options(NOTE_KINDS, "Entrenamiento")}</select></div>
    <div><label for="note-text">Aviso (máximo ${NOTE_MAX} caracteres)</label><input id="note-text" name="text" maxlength="${NOTE_MAX}" autocomplete="off"></div>
    <div style="flex:0 0 auto"><button class="btn primary" type="submit">Enviar aviso</button></div></div>`;
  if (sent.length) html += `<ul class="list" style="margin-top:8px">${sent.map((n) => `<li><span>${tag(n.kind, "info")} ${esc(n.text)}<br><span class="muted small-text">${dmy(n.date)}</span></span>${n.read ? tag("✔ Leído", "good") : tag("● Sin leer", "warn")}</li>`).join("")}</ul>`;
  return html + `</form>`;
}

function sendNote(form) {
  const archerId = form.dataset.archer;
  const text = form.elements.text.value.trim();
  if (!text) { setNotice("coach", "Escribe el aviso antes de enviarlo.", "bad"); return; }
  if (!state.consents.some((c) => c.archer === archerId && c.coach === state.user && isActive(c))) { setNotice("coach", "Ya no tienes acceso a este arquero: no se puede enviar el aviso.", "bad"); return; }
  state.notes.push({ id: state.nextNoteId++, archer: archerId, coach: state.user, kind: form.elements.kind.value, text: text.slice(0, NOTE_MAX), date: todayIso(), read: false });
  audit(`Aviso enviado: ${coachLabel(state.user)} → ${archerId}`);
  setNotice("coach", `Aviso enviado a ${archerId}.`, "good");
}

/* ---------- Calendario ---------- */
function calendarEvents() {
  const today = todayIso();
  const past = DATA.COMPETITIONS.filter((c) => c.date).map((c) => {
    const v = DATA.VENUES[c.id];
    return { id: c.id, name: c.name, date: c.date, type: c.type, venue: v ? v[0] : "", place: v ? v[1] : "", status: "ok" };
  });
  const future = state.admin.events;
  return past.concat(future).sort((a, b) => a.date.localeCompare(b.date));
}

const upcomingChanges = () => calendarEvents().filter((e) => e.date >= todayIso() && e.status !== "ok");
const calendarChanges = upcomingChanges;
const mapsUrl = (e) => `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`${e.venue}, ${e.place}`)}`;

function eventItem(e) {
  const gone = e.status === "cancelled";
  const weekday = new Date(`${e.date}T12:00:00`).toLocaleDateString("es-ES", { weekday: "long" });
  const when = e.date >= todayIso() ? (daysUntil(e.date) === 0 ? "hoy" : `dentro de ${daysUntil(e.date)} días`) : "pasada";
  const place = e.venue ? `<a href="${mapsUrl(e)}" target="_blank" rel="noopener noreferrer">${esc(e.venue)} · ${esc(e.place)} (ver en el mapa)</a>` : `<span class="muted">Sede sin indicar</span>`;
  const status = gone ? tag("Anulada", "bad") : e.status === "venue_changed" ? tag("Sede cambiada", "warn") : "";
  const extra = e.status === "venue_changed" ? `<br><span class="small-text">Antes: ${esc(e.previousVenue)}. ${esc(e.note || "")}</span>` : gone ? `<br><span class="small-text">${esc(e.note || "")}</span>` : "";
  return `<li><span><strong${gone ? ' class="cancelled"' : ""}>${esc(e.name)}</strong> ${tag(TYPE_NAMES[e.type] || e.type, "neutral")}<br>${weekday} ${dmy(e.date)} · ${when}<br>${gone ? `<span class="cancelled">${place}</span>` : place}${extra}</span><span>${status}</span></li>`;
}

/* Cuadrícula del mes: lunes a domingo, con las competiciones de cada día. Los festivos todavía no están cargados. */
const MONTH_NAMES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];

function monthGridHtml(events) {
  const today = todayIso();
  const [y, m] = (state.calMonth || today.slice(0, 7)).split("-").map(Number);
  const first = new Date(y, m - 1, 1), days = new Date(y, m, 0).getDate();
  const offset = (first.getDay() + 6) % 7;                // lunes = 0
  const prefix = `${y}-${pad(m)}`;
  const byDay = {};
  events.filter((e) => e.date.startsWith(prefix)).forEach((e) => { (byDay[Number(e.date.slice(8, 10))] = byDay[Number(e.date.slice(8, 10))] || []).push(e); });
  let cells = "";
  for (let i = 0; i < Math.ceil((offset + days) / 7) * 7; i++) {
    const d = i - offset + 1;
    if (d < 1 || d > days) { cells += `<td class="cal-empty"></td>`; continue; }
    const iso = `${prefix}-${pad(d)}`;
    const ev = (byDay[d] || []).map((e) => `<span class="cal-ev${e.status === "cancelled" ? " cancelled" : ""}">${esc(e.name)}</span>`).join("");
    cells += `<td class="${iso === today ? "cal-today" : ""}${ev ? " cal-has" : ""}"><span class="cal-day">${d}</span>${ev}</td>`;
  }
  const rows = (cells.match(/<td[\s\S]*?<\/td>/g) || []);
  const body = Array.from({ length: rows.length / 7 }, (_, r) => `<tr>${rows.slice(r * 7, r * 7 + 7).join("")}</tr>`).join("");
  return `<div class="card"><div class="cal-nav"><button class="btn small" data-act="cal-prev" aria-label="Mes anterior">‹</button>
    <h2 style="margin:0">${MONTH_NAMES[m - 1][0].toUpperCase() + MONTH_NAMES[m - 1].slice(1)} ${y}</h2>
    <button class="btn small" data-act="cal-next" aria-label="Mes siguiente">›</button> <button class="btn small" data-act="cal-today">Hoy</button></div>
    <div class="table-wrap"><table class="cal-grid"><thead><tr>${["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"].map((d) => `<th>${d}</th>`).join("")}</tr></thead><tbody>${body}</tbody></table></div>
    <p class="muted small-text">Los festivos nacionales y autonómicos todavía no están cargados.</p></div>`;
}

function shiftMonth(value, delta) {
  const [y, m] = (value || todayIso().slice(0, 7)).split("-").map(Number);
  const d = new Date(y, m - 1 + delta, 1);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;
}

function renderCalendar() {
  const today = todayIso(), events = calendarEvents();
  const up = events.filter((e) => e.date >= today), past = events.filter((e) => e.date < today).reverse();
  const changes = upcomingChanges();
  let html = `<div class="page-head"><h1>Calendario</h1><p class="muted">Competiciones pasadas y próximas, con su sede. Los cambios de sede y las anulaciones se avisan aquí y en el número del menú.</p></div>`;
  if (changes.length) html += msg(`<strong>⚠ ${changes.length} ${changes.length === 1 ? "cambio" : "cambios"} en las próximas competiciones:</strong> ${changes.map((e) => `${esc(e.name)} (${e.status === "cancelled" ? "anulada" : "sede cambiada"})`).join("; ")}.`, "warn");
  html += monthGridHtml(events);
  html += `<div class="card"><h2>Próximas</h2>${up.length ? `<ul class="list">${up.map(eventItem).join("")}</ul>` : msg("No hay competiciones próximas en el calendario.", "info")}</div>`;
  html += `<div class="card"><h2>Pasadas</h2>${past.length ? `<ul class="list">${past.map(eventItem).join("")}</ul>` : msg("Sin competiciones pasadas.", "info")}<p class="muted small-text">Sedes y fechas de ejemplo; el enlace abre una búsqueda en Google Maps con el nombre de la sede.</p></div>`;
  return html;
}

function renderNotes() {
  const id = myArcherId();
  const list = notesFor(id).slice().reverse();
  let html = `<div class="page-head"><h1>Avisos</h1><p class="muted">Notas cortas de los entrenadores que tienen acceso a tu ficha. Son de un solo sentido.</p></div>`;
  if (!list.length) return html + `<div class="card">${msg("No tienes avisos.", "info")}</div>`;
  html += `<div class="card"><ul class="list">${list.map((n) => `<li><span>${tag(n.kind, "info")} <strong>${esc(coachLabel(n.coach))}</strong><br>${esc(n.text)}<br><span class="muted small-text">${dmy(n.date)}</span></span>
    ${n.read ? tag("✔ Leído", "good") : `<button class="btn small" data-act="note-read" data-id="${n.id}">Marcar como leído</button>`}</li>`).join("")}</ul></div>`;
  return html;
}

/* ====================================================================
 * Asistente del reglamento (maqueta)
 * ==================================================================== */
function renderRules() {
  let html = `<div class="page-head"><h1>Asistente del reglamento</h1><p class="muted">Pregunta sobre los libros del reglamento. Responde solo con su texto: primero el texto literal con libro, capítulo y artículo, y después la explicación.</p></div>`;
  html += `<div class="card"><label for="rules-q">Pregunta</label><input id="rules-q" data-change="rules-q" value="${esc(state.rulesQuestion)}">
    <div class="btn-row">${DATA.RULES_EXAMPLES.map((q, i) => `<button class="btn small" data-act="rules-example" data-index="${i}">Ejemplo ${i + 1}</button>`).join("")}
    <button class="btn primary" data-act="rules-ask">Preguntar</button></div>`;
  if (state.rulesAsked) {
    html += `<div class="msg msg-info" style="margin-top:12px"><strong>Fuente:</strong> Libro N · Capítulo N · Artículo N.N<br><em>[Aquí va el texto literal del artículo, tal como aparece en el libro]</em></div>
      <p class="muted small-text">La explicación sale en el idioma de la pregunta. Si el reglamento no lo recoge, responde «no encontrado».</p>
      ${msg("Maqueta: esta respuesta es de ejemplo y no contiene ninguna norma. El asistente real está en <code>src/assistant/</code> (Streamlit, Gemini y ChromaDB) y responde con los libros indexados.", "warn")}`;
  }
  return html + `</div>`;
}

/* ====================================================================
 * Cronómetro de tanda y cronómetro libre
 * ==================================================================== */
const PREP_OPTIONS = [[0, "Ninguna"], [10, "10 s"], [20, "20 s"], [30, "30 s"]];
const SHOOT_OPTIONS = [[40, "40 s"], [90, "90 s"], [120, "2 min"], [180, "3 min"], [240, "4 min"]];

function newTimer() {
  return { prep: 10, shoot: 120, arrows: 3, sound: true, phase: "idle", running: false, endAt: 0, remaining: 0, warned: false, done: 0,
    free: { running: false, startAt: 0, elapsed: 0, laps: [] } };
}

let audioCtx = null;
/* Pitidos: dos para la preparación, uno para tirar y tres para cerrar la tanda. */
function beep(times) {
  if (!state.timer.sound) return;
  try {
    audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
    for (let i = 0; i < times; i++) {
      const osc = audioCtx.createOscillator(), gain = audioCtx.createGain();
      osc.frequency.value = 880; gain.gain.value = 0.2;
      osc.connect(gain); gain.connect(audioCtx.destination);
      const at = audioCtx.currentTime + i * 0.35;
      osc.start(at); osc.stop(at + 0.2);
    }
  } catch (e) { /* sin audio: el cronómetro sigue funcionando */ }
}

const mmss = (ms) => { const t = Math.max(0, Math.ceil(ms / 1000)); return `${pad(Math.floor(t / 60))}:${pad(t % 60)}`; };
const tenths = (ms) => { const t = Math.floor(ms / 100); return `${pad(Math.floor(t / 600))}:${pad(Math.floor(t / 10) % 60)}.${t % 10}`; };

/* Lo que se ve ahora: texto de la fase, tiempo y estilo. El color va siempre acompañado de texto. */
function timerView() {
  const t = state.timer;
  const rem = t.running ? t.endAt - Date.now() : t.remaining;
  if (t.phase === "idle") return { label: "LISTO", time: mmss((t.prep || t.shoot) * 1000), cls: "idle", sub: t.prep ? "Pulsa iniciar: empieza la preparación" : "Pulsa iniciar: empieza el tiempo de tiro" };
  if (t.phase === "prep") return { label: "PREPARACIÓN", time: mmss(rem), cls: "prep", sub: "No se puede tirar todavía" };
  if (t.phase === "shoot") {
    const last = t.shoot > 30 && rem <= 30000;
    return { label: last ? "¡TIRA! · ÚLTIMOS 30 s" : "¡TIRA!", time: mmss(rem), cls: last ? "last" : "shoot", sub: `Tanda ${t.done + 1}` };
  }
  return { label: "FIN DE LA TANDA", time: "00:00", cls: "over", sub: "Se han completado " + t.done + (t.done === 1 ? " tanda" : " tandas") };
}

function timerGo(phase, seconds) {
  const t = state.timer;
  t.phase = phase; t.remaining = seconds * 1000; t.endAt = Date.now() + t.remaining; t.running = true; t.warned = false;
}

function timerStart() {
  const t = state.timer;
  if (t.running) { t.remaining = t.endAt - Date.now(); t.running = false; return; }                // pausa
  if (t.phase === "prep" || t.phase === "shoot") { t.endAt = Date.now() + t.remaining; t.running = true; return; }   // reanuda
  if (t.prep > 0) { timerGo("prep", t.prep); beep(2); announce("Preparación"); }
  else { timerGo("shoot", t.shoot); beep(1); announce("Tira"); }
}

/* Repetir la tanda: vuelve a empezar desde el principio (preparación o tiro) sin pasar por «listo». */
function timerRepeat() {
  const t = state.timer;
  if (t.phase === "over") t.done = Math.max(0, t.done - 1);      // la tanda terminada se vuelve a hacer
  if (t.prep > 0) { timerGo("prep", t.prep); beep(2); announce("Preparación"); }
  else { timerGo("shoot", t.shoot); beep(1); announce("Tira"); }
}

function timerReset() { const t = state.timer; t.phase = "idle"; t.running = false; t.remaining = 0; }
function timerSkip() { const t = state.timer; if (t.phase === "prep") { timerGo("shoot", t.shoot); beep(1); announce("Tira"); } }

/* Se llama cada 100 ms: cambia de fase y actualiza solo el texto, sin redibujar la pantalla. */
function timerTick() {
  const t = state.timer;
  if (t.running) {
    const rem = t.endAt - Date.now();
    if (rem <= 0) {
      if (t.phase === "prep") { timerGo("shoot", t.shoot); beep(1); announce("Tira"); }
      else { t.phase = "over"; t.running = false; t.remaining = 0; t.done += 1; beep(3); announce("Fin de la tanda"); }
      render();
      return;
    }
    if (t.phase === "shoot" && t.shoot > 30 && rem <= 30000 && !t.warned) { t.warned = true; announce("Quedan 30 segundos"); render(); return; }
  }
  const view = timerView(), display = $("#timer-display");
  if (display) display.textContent = view.time;
  const free = state.timer.free, fd = $("#free-display");
  if (fd && free.running) fd.textContent = tenths(free.elapsed + Date.now() - free.startAt);
}

function renderTimer() {
  const t = state.timer, v = timerView();
  const group = (list, current, act, label) => `<div class="seg" role="group" aria-label="${label}">${list.map(([val, text]) => `<button type="button" data-act="${act}" data-value="${val}" aria-pressed="${Number(current) === val}">${text}</button>`).join("")}</div>`;
  const free = t.free, freeMs = free.elapsed + (free.running ? Date.now() - free.startAt : 0);
  let html = `<div class="page-head"><h1>Cronómetro</h1><p class="muted">Controla el tiempo de la tanda como en la línea de tiro: dos pitidos para la preparación, uno para tirar y tres para cerrar.</p></div>`;
  html += `<div class="card"><div class="timer-ring ${v.cls}" role="timer" aria-label="Cronómetro de tanda"><div class="timer-phase" id="timer-phase">${esc(v.label)}</div><div class="timer-time" id="timer-display">${v.time}</div><div class="timer-sub">${esc(v.sub)}</div></div>
    <div class="btn-row" style="justify-content:center">
      <button class="btn" data-act="timer-reset" aria-label="Reiniciar">↻ Reiniciar</button>
      <button class="btn" data-act="timer-repeat"${t.phase === "idle" ? " disabled" : ""}>⟲ Repetir tanda</button>
      <button class="btn primary" data-act="timer-start" id="timer-start">${t.running ? "⏸ Pausar" : t.phase === "prep" || t.phase === "shoot" ? "▶ Seguir" : "▶ Iniciar"}</button>
      <button class="btn" data-act="timer-skip"${t.phase === "prep" ? "" : " disabled"}>⏭ Saltar preparación</button></div>
    <p style="text-align:center;margin-top:10px">Tandas completadas: <strong>${t.done}</strong> <button class="btn small" data-act="timer-zero">Poner en 0</button></p></div>`;
  html += `<div class="card"><h2>Tiempos</h2><label>Preparación</label>${group(PREP_OPTIONS, t.prep, "timer-prep", "Tiempo de preparación")}
    <label>Tiempo de tiro</label>${group(SHOOT_OPTIONS, t.shoot, "timer-shoot", "Tiempo de tiro")}
    <div class="controls" style="margin-top:10px"><div style="flex:0 0 190px"><label for="timer-arrows">Flechas por tanda</label><select id="timer-arrows" data-change="timer-arrows">${options([[3, "3 flechas"], [6, "6 flechas"]], t.arrows)}</select></div>
    <div><label class="inline-label"><input type="checkbox" style="width:auto;min-height:0" data-change="timer-sound"${t.sound ? " checked" : ""}> Sonido</label></div></div>
    <p class="muted small-text">Tanda de ${t.arrows} flechas. Referencia de la WA: 40 segundos por flecha (${t.arrows === 3 ? "2 min" : "4 min"} para ${t.arrows}). En los últimos 30 segundos el estado cambia a «últimos 30 s».</p></div>`;
  html += `<div class="card"><h2>Cronómetro libre</h2><div class="timer-free" id="free-display" role="timer" aria-label="Cronómetro libre">${tenths(freeMs)}</div>
    <div class="btn-row"><button class="btn primary" data-act="free-start">${free.running ? "⏸ Parar" : "▶ Iniciar"}</button><button class="btn" data-act="free-lap"${free.running ? "" : " disabled"}>Vuelta</button><button class="btn" data-act="free-reset">Reiniciar</button></div>
    <p class="muted small-text">«Vuelta» anota un tiempo parcial sin parar el cronómetro (por ejemplo, para medir cuánto se tarda en cada flecha). Se ve el parcial de cada vuelta y el total acumulado.</p>
    ${free.laps.length ? `<table><thead><tr><th>Vuelta</th><th class="num">Parcial</th><th class="num">Total</th></tr></thead><tbody>${free.laps.map((l, i) => `<tr><td>${i + 1}</td><td class="num">${tenths(l - (free.laps[i - 1] || 0))}</td><td class="num">${tenths(l)}</td></tr>`).join("")}</tbody></table>` : ""}</div>`;
  return html;
}

function freeToggle() {
  const f = state.timer.free;
  if (f.running) { f.elapsed += Date.now() - f.startAt; f.running = false; }
  else { f.startAt = Date.now(); f.running = true; }
}
function freeLap() { const f = state.timer.free; if (f.running) f.laps.push(f.elapsed + Date.now() - f.startAt); }
function freeReset() { state.timer.free = { running: false, startAt: 0, elapsed: 0, laps: [] }; }

/* ====================================================================
 * Tiradas propias en el dispositivo: sin caducidad y sin conexión
 * ==================================================================== */
const OWN_KEY = "apa-mis-tiradas-v1";

function saveOwn() {
  try { localStorage.setItem(OWN_KEY, JSON.stringify(state.sessions.filter((x) => x.own))); } catch (e) { /* sin almacenamiento */ }
}

/* Recupera las tiradas guardadas en este dispositivo aunque la demostración haya caducado o se haya reiniciado. */
function loadOwn() {
  try {
    const saved = JSON.parse(localStorage.getItem(OWN_KEY) || "[]");
    const have = new Set(state.sessions.map((x) => x.id));
    saved.filter((x) => x && x.id && !have.has(x.id)).forEach((x) => state.sessions.push(x));
    const top = Math.max(0, ...state.sessions.map((x) => Number(String(x.id).replace(/\D/g, "")) || 0));
    if (top >= state.nextSessionId) state.nextSessionId = top + 1;
  } catch (e) { /* datos ilegibles: se ignoran */ }
}

/* Archivo que importa la aplicación de Streamlit («Importar tiradas del móvil»). */
function exportOwn() {
  const mine = state.sessions.filter((x) => x.own && x.archer === myArcherId());
  const data = { app: "archery-performance-analytics", version: 1, exported: new Date().toISOString(), sessions: mine.map((x) => ({
    date: x.date, distance: x.distance, format: x.format, face: x.face,
    ends: x.ends.map((e) => ({ extra: !!e.extra, arrows: e.arrows.map((a) => a.label), shots: e.arrows.filter((a) => a.x !== undefined).map((a) => ({ label: a.label, x: a.x, y: a.y, spot: a.spot || 0 })) })),
  })) };
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 1)], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url; link.download = `mis-tiradas-${todayIso()}.json`;
  document.body.appendChild(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  return mine.length;
}

/* ====================================================================
 * Sincronización entre pestañas del mismo navegador (para la demostración con dos pestañas)
 * ==================================================================== */
const STORE_KEY = "apa-demo-v3";
const STORE_MAX_AGE_MS = 30 * 60 * 1000;      // pasado este tiempo sin tocar nada, la demo empieza de cero

function sharedSnapshot() {
  const j = state.judge, a = state.admin;
  return {
    savedAt: Date.now(),
    consents: state.consents, nextConsentId: state.nextConsentId, sessions: state.sessions, nextSessionId: state.nextSessionId,
    notes: state.notes, nextNoteId: state.nextNoteId, nextUploadId: state.nextUploadId, audit: state.audit,
    judge: { dns: j.dns, results: j.results, log: j.log, acta: j.acta },
    admin: { duplicates: a.duplicates, aliases: a.aliases, uploads: a.uploads, events: a.events, pending: a.pending, nextEventId: a.nextEventId },
  };
}

let skipSave = false;      // true mientras se redibuja por un cambio de otra pestaña: guardar de nuevo haría rebotar los cambios entre pestañas
let lastSync = 0;      // marca de la última versión compartida que esta pestaña ha leído o escrito

/* Antes de aplicar una acción se lee lo que otra pestaña haya guardado después, para no pisar sus cambios. */
function syncIn() {
  lastShown = {};
  try {
    const raw = localStorage.getItem(STORE_KEY);
    if (raw && JSON.parse(raw).savedAt > lastSync) loadShared(null);
  } catch (e) { /* sin almacenamiento */ }
}

function saveShared() {
  try {
    const snap = sharedSnapshot();
    lastSync = snap.savedAt;
    localStorage.setItem(STORE_KEY, JSON.stringify(snap));
  } catch (e) { /* sin almacenamiento: cada pestaña va por su cuenta */ }
}

function loadShared(maxAge) {
  try {
    const raw = localStorage.getItem(STORE_KEY);
    if (!raw) return false;
    const o = JSON.parse(raw);
    if (maxAge != null && Date.now() - o.savedAt > maxAge) return false;
    lastSync = o.savedAt;
    ["consents", "nextConsentId", "sessions", "nextSessionId", "notes", "nextNoteId", "nextUploadId", "audit"].forEach((k) => { if (o[k] !== undefined) state[k] = o[k]; });
    Object.assign(state.judge, o.judge || {});
    Object.assign(state.admin, o.admin || {});
    return true;
  } catch (e) { return false; }
}

/* ====================================================================
 * Pantallas, eventos y arranque
 * ==================================================================== */
const VIEWS = {
  archer: {
    sheet: () => `<div class="page-head"><h1>Mi ficha</h1><p class="muted">Tu posición, tu evolución y la puntuación esperada de la próxima tirada.</p></div>${renderSheet(myArcherId())}`,
    register: renderRegister, sessions: renderSessions, calendar: renderCalendar, timer: renderTimer, upload: renderUpload, notes: renderNotes, access: renderAccess, rules: renderRules,
  },
  coach: { coach: renderCoach, rules: renderRules },
  judge: { classification: renderClassification, bracket: renderBracket, log: renderJudgeLog, acta: renderActa, rules: renderRules },
  admin: { duplicates: renderDuplicates, pdf: renderPdf, caladmin: renderCalendarAdmin, uploads: renderUploads, clubs: renderClubs, audit: renderAudit },
};

/* Clave para devolver el foco al mismo control tras redibujar. */
function focusKey(el) {
  if (!el || el === document.body) return "";
  if (el.id) return `id:${el.id}`;
  if (el.dataset && el.dataset.act) return `act:${JSON.stringify(el.dataset)}`;
  return "";
}

function render() {
  const login = $("#login"), app = $("#app");
  if (!state.user) { login.hidden = false; app.hidden = true; return; }
  login.hidden = true; app.hidden = false;

  const profs = profiles();
  if (!profs.includes(state.profile)) state.profile = profs[0];
  const menu = MENUS[state.profile];
  if (!menu.some(([id]) => id === state.view)) state.view = menu[0][0];

  const key = focusKey(document.activeElement);
  $("#who-name").textContent = `${DATA.USERS[state.user].name} (${state.user})`;
  $("#as-wrap").hidden = profs.length < 2;
  $("#as-select").innerHTML = options(profs.map((p) => [p, DATA.PROFILE_LABELS[p]]), state.profile);
  const unread = state.profile === "archer" && myArcherId() ? unreadNotes(myArcherId()) : 0;
  $("#nav").innerHTML = menu.map(([id, label]) => `<button type="button" data-act="nav" data-view="${id}"${state.view === id ? ' aria-current="page"' : ""}>${esc(label)}${id === "notes" && unread ? ` <span class="badge" aria-label="${unread} sin leer">${unread}</span>` : ""}${id === "calendar" && state.profile === "archer" && calendarChanges().length ? ` <span class="badge" aria-label="${calendarChanges().length} cambios">${calendarChanges().length}</span>` : ""}</button>`).join("");
  $("#main").innerHTML = VIEWS[state.profile][state.view]();

  if (!skipSave) saveShared();
  if (key) {
    const found = Array.from(document.querySelectorAll("#nav [data-act], #main [id], #main [data-act], #as-select")).find((el) => focusKey(el) === key);
    if (found) { found.focus(); if (found.setSelectionRange && /text|search/.test(found.type || "")) { try { found.setSelectionRange(9999, 9999); } catch (e) { /* tipo sin selección */ } } }
  }
}

function go(view) {
  state.view = view;
  window.scrollTo(0, 0);
}

/* ---------- Acciones por clic ---------- */
const ACTIONS = {
  "cal-read": () => {
    const a = state.admin;
    CAL_DEMO_ROWS.forEach((r) => a.pending.push({ id: `p${a.nextEventId++}`, name: r.name, date: addDays(todayIso(), r.days), type: r.type, venue: r.venue, warning: r.warning }));
    audit("Calendario: leídas 3 filas de ejemplo (simulación)");
    setNotice("admin", "Filas leídas. Revísalas y publícalas.", "info");
  },
  "cal-publish": (el) => {
    const a = state.admin, p = a.pending.find((x) => x.id === el.dataset.id);
    a.pending = a.pending.filter((x) => x !== p);
    a.events.push({ id: `fa${a.nextEventId++}`, name: p.name, date: p.date, type: p.type, venue: p.venue, place: "", status: "ok" });
    audit(`Calendario: publicada «${p.name}»`);
    setNotice("admin", `«${p.name}» publicada.`, "good");
  },
  "cal-discard": (el) => { state.admin.pending = state.admin.pending.filter((x) => x.id !== el.dataset.id); },
  "cal-cancel": (el) => { const e = calEvent(el.dataset.id); e.status = "cancelled"; e.note = "Anulada por la organización."; audit(`Calendario: anulada «${e.name}»`); },
  "cal-restore": (el) => { const e = calEvent(el.dataset.id); e.status = e.previousVenue ? "venue_changed" : "ok"; audit(`Calendario: restaurada «${e.name}»`); },
  nav: (el) => { go(el.dataset.view); },
  "coach-tab": (el) => { state.coachTab = el.dataset.tab; },
  "sheet-pick": (el) => { const sel = sheetSelection(el.dataset.archer); sel.comp = el.dataset.comp; sel.rounds = compById(el.dataset.comp).planned; },
  "consent-accept": (el) => decideConsent(el.dataset.id, true, false),
  "consent-accept-name": (el) => decideConsent(el.dataset.id, true, true),
  "guardian-accept": (el) => guardianAccept(el.dataset.id),
  "consent-deny": (el) => decideConsent(el.dataset.id, false),
  "consent-revoke": (el) => revokeConsent(el.dataset.id),
  "consent-renew": (el) => renewConsent(el.dataset.id),
  "reg-mode": (el) => { state.reg.mode = el.dataset.mode; },
  key: (el) => { state.regError = null; addArrow(el.dataset.label, null); },
  "reg-undo": () => undoArrow(),
  "reg-extra": () => { state.reg.extraMode = true; },
  "reg-demo": () => demoFill(),
  "reg-save": () => saveRegister(),
  "reg-discard": () => { state.reg = newRegister(state.reg); },
  "session-open": (el) => { state.mine.viewing = el.dataset.id; window.scrollTo(0, 0); },
  "session-back": () => { state.mine.viewing = null; },
  "own-export": () => { const n = exportOwn(); setNotice("sessions", n ? `Exportadas ${n} tirada(s).` : "No hay tiradas propias que exportar.", n ? "good" : "warn"); },
  print: () => window.print(),
  dns: (el) => toggleDns(el.dataset.id),
  "entry-del": (el) => { state.judge.log.entries.splice(Number(el.dataset.index), 1); audit("Entrada a tanda quitada"); },
  "training-del": (el) => { state.judge.log.training.splice(Number(el.dataset.index), 1); audit("Ronda de entrenamiento oficial quitada"); },
  resume: () => {
    const s = state.judge.log.suspension;
    s.active = false; s.resumed = timeNow();
    audit("Competición reanudada");
    setNotice("judge", "Competición reanudada.", "good");
  },
  "dup-merge": (el) => {
    const d = state.admin.duplicates.find((x) => x.id === el.dataset.id);
    state.admin.duplicates = state.admin.duplicates.filter((x) => x.id !== el.dataset.id);
    audit(`Fichas fusionadas: ${d.a} y ${d.b}`);
    setNotice("admin", `Fichas ${d.a} y ${d.b} fusionadas.`, "good");
  },
  "dup-distinct": (el) => {
    const d = state.admin.duplicates.find((x) => x.id === el.dataset.id);
    state.admin.duplicates = state.admin.duplicates.filter((x) => x.id !== el.dataset.id);
    audit(`Marcados como distintos: ${d.a} y ${d.b}`);
    setNotice("admin", `${d.a} y ${d.b} marcados como personas distintas.`, "info");
  },
  "pdf-run": () => runPdfProcess(),
  "up-approve": (el) => { const u = state.admin.uploads.find((x) => x.id === el.dataset.id); u.status = "approved"; audit(`Archivo aprobado a mano: ${u.file}`); },
  "up-reject": (el) => { const u = state.admin.uploads.find((x) => x.id === el.dataset.id); u.status = "rejected"; audit(`Archivo rechazado: ${u.file}`); },
  "up-approve-all": () => {
    const ok = state.admin.uploads.filter((u) => !u.status && uploadPasses(u));
    ok.forEach((u) => { u.status = "approved"; });
    audit(`Aprobados ${ok.length} archivos provisionales de una vez`);
    setNotice("admin", `${ok.length} archivos aprobados de una vez.`, "good");
  },
  "acta-tab": (el) => { state.judge.actaTab = el.dataset.tab; },
  "acta-add": (el) => { state.judge.acta[el.dataset.list].push(el.dataset.list === "judges" ? { role: DATA.ACTA.JUDGE_ROLES[2] } : { type: DATA.ACTA.WARNINGS[0] }); },
  "acta-del": (el) => { state.judge.acta[el.dataset.list].splice(Number(el.dataset.index), 1); },
  "acta-fill": (el) => { fillTemplate(el.dataset.mode === "all"); setNotice("judge", el.dataset.mode === "all" ? "Frases habituales aplicadas a todos los campos." : "Frases habituales aplicadas a los campos vacíos.", "good"); },
  "acta-template-save": () => { saveTemplate(); setNotice("judge", "Las respuestas actuales quedan guardadas como tus frases habituales.", "good"); },
  "acta-template-source": (el) => { state.judge.templateSource = el.dataset.value; },
  "acta-sign-clear": () => { state.judge.acta.sign.image = null; },
  "acta-logo-clear": () => { state.judge.acta.logo = null; },
  "acta-part-reset": () => { state.judge.acta.part = null; },
  "acta-part-reset": () => { state.judge.acta.part = null; },
  "acta-schedule-reset": () => { state.judge.acta.schedule = null; },
  "cal-prev": () => { state.calMonth = shiftMonth(state.calMonth, -1); },
  "cal-next": () => { state.calMonth = shiftMonth(state.calMonth, 1); },
  "cal-today": () => { state.calMonth = todayIso().slice(0, 7); },
  "note-read": (el) => { const n = state.notes.find((x) => x.id === Number(el.dataset.id)); if (n) n.read = true; },
  "rules-example": (el) => { state.rulesQuestion = DATA.RULES_EXAMPLES[Number(el.dataset.index)]; state.rulesAsked = false; },
  "rules-ask": () => { const q = $("#rules-q"); if (q) state.rulesQuestion = q.value; state.rulesAsked = true; },
  "timer-start": () => timerStart(),
  "timer-reset": () => timerReset(),
  "timer-repeat": () => timerRepeat(),
  "timer-skip": () => timerSkip(),
  "timer-zero": () => { state.timer.done = 0; },
  "timer-prep": (el) => { state.timer.prep = Number(el.dataset.value); if (state.timer.phase === "idle" || state.timer.phase === "over") timerReset(); },
  "timer-shoot": (el) => { state.timer.shoot = Number(el.dataset.value); if (state.timer.phase === "idle" || state.timer.phase === "over") timerReset(); },
  "free-start": () => freeToggle(),
  "free-lap": () => freeLap(),
  "free-reset": () => freeReset(),
  "up-preview": (el) => { state.admin.preview = el.dataset.id; window.scrollTo(0, 0); },
  "up-preview-close": () => { state.admin.preview = null; },
  "alias-del": (el) => { const [a] = state.admin.aliases.splice(Number(el.dataset.index), 1); audit(`Alias de club quitado: ${a.alias}`); },
};

/* ---------- Cambios en selectores y campos ---------- */
const CHANGES = {
  "cal-pend-date": (el) => { state.admin.pending.find((x) => x.id === el.dataset.id).date = el.value; },
  "cal-pend-venue": (el) => { state.admin.pending.find((x) => x.id === el.dataset.id).venue = el.value.trim(); },
  "cal-venue": (el) => {
    const e = calEvent(el.dataset.id), venue = el.value.trim();
    if (venue === e.venue) return;
    if (e.status === "ok" && e.venue) { e.status = "venue_changed"; e.previousVenue = e.venue; e.note = "La organización ha cambiado la sede."; }
    e.venue = venue;
    audit(`Calendario: sede de «${e.name}» → ${venue || "sin indicar"}`);
  },
  "log-per-series": (el) => { state.judge.log.perSeries = Number(el.value); },
  "sheet-comp": (el) => { const sel = sheetSelection(el.dataset.archer); sel.comp = el.value; sel.rounds = compById(el.value).planned; },
  "sheet-period": (el) => { sheetSelection(el.dataset.archer).period = el.value; },
  "sheet-train": (el) => { sheetSelection(el.dataset.archer).withTraining = el.value; },
  "cmp-format": (el) => { state.mine.cmpFormat = el.value; },
  "cmp-days": (el) => { state.mine.cmpDays = Number(el.value); },
  "sheet-rounds": (el) => { sheetSelection(el.dataset.archer).rounds = Number(el.value); },
  "sheet-order": (el) => { sheetSelection(el.dataset.archer).order = el.value; },
  "reg-format": (el) => { state.reg = Object.assign(newRegister(state.reg), { format: el.value, date: state.reg.date, face: Target.FORMATS[el.value].face || "wa18", distance: defaultDistance(el.value) }); },
  "reg-distance": (el) => { state.reg.distance = Number(el.value); },
  "reg-date": (el) => { state.reg.date = el.value; },
  "reg-face": (el) => { state.reg.face = el.value; },
  "reg-perend": (el) => { state.reg.perEnd = Number(el.value); },
  "mine-order": (el) => { state.mine.order = el.value; },
  "mine-filter": (el) => { state.mine.filter = el.value; },
  "judge-group": (el) => { state.judge.group = el.value; },
  "judge-sort": (el) => { state.judge.sort = el.value; },
  "judge-enc": (el) => { state.judge.encounter = el.value; },
  "judge-tgroup": (el) => { if (state.judge.encounter === "team") state.judge.team = el.value; else state.judge.mixed = el.value; },
  "bracket-score": (el) => bracketScoreChange(el),
  "acta-sign-image": (el) => {
    const f = el.files && el.files[0];
    if (!f) return false;
    if (f.size > 500 * 1024 || !/^image\/(png|jpeg)$/.test(f.type)) { setNotice("judge", "La firma debe ser PNG o JPG y pesar menos de 500 KB.", "bad"); return; }
    const rd = new FileReader();
    rd.onload = () => { state.judge.acta.sign.image = rd.result; render(); };
    rd.readAsDataURL(f);
    return false;
  },
  "acta-logo-image": (el) => {
    const f = el.files && el.files[0];
    if (!f) return false;
    if (f.size > 500 * 1024 || !/^image\/(png|jpeg)$/.test(f.type)) { setNotice("judge", "El escudo debe ser PNG o JPG y pesar menos de 500 KB.", "bad"); return; }
    const rd = new FileReader();
    rd.onload = () => { state.judge.acta.logo = rd.result; render(); };
    rd.readAsDataURL(f);
    return false;
  },
  "rules-q": (el) => { state.rulesQuestion = el.value; state.rulesAsked = false; },
    "timer-arrows": (el) => { state.timer.arrows = Number(el.value); state.timer.shoot = Number(el.value) === 3 ? 120 : 240; },
  "timer-sound": (el) => { state.timer.sound = el.checked; },
  "log-bracket": (el) => { state.judge.log.hasBracket = el.checked; },
  "acta-field": (el) => {
    const path = el.dataset.path;
    actaSet(path, el.value);
    if (path === "info.install" && el.value === "sala" && !state.judge.acta.templated) { fillTemplate(false); state.judge.acta.templated = true; setNotice("judge", "Se han rellenado las frases habituales de sala en los campos vacíos. Puedes cambiarlas.", "info"); }
    // si se vacía un dato con valor automático, vuelve a usar el automático
    if ((path === "schedule" || /^info\.(name|start|end)$/.test(path)) && el.value === "") actaSet(path, null);
    return el.dataset.defer ? "defer" : false;
  },
  "pdf-pick": (el) => { state.admin.pdfFiles = Array.from(el.files).map((f) => f.name); state.admin.pdfLog = []; },
};

/* ---------- Formularios ---------- */
const SUBMITS = {
  "cal-add": (form) => calAdd(form),
  "coach-request": (form) => requestAccess(form),
  "coach-note": (form) => sendNote(form),
  "upload-add": (form) => addUpload(form),
  "judge-starts": (form) => judgeFormSubmit("judge-starts", form),
  "judge-training": (form) => judgeFormSubmit("judge-training", form),
  "judge-entry": (form) => judgeFormSubmit("judge-entry", form),
  "judge-suspend": (form) => judgeFormSubmit("judge-suspend", form),
  "coach-alias": (form) => {
    const c = state.consents.find((x) => x.archer === form.dataset.archer && x.coach === state.user && isActive(x));
    if (!c) return;
    c.alias = form.elements.alias.value.trim().slice(0, 30);
    audit(`Alias de alumno actualizado: ${coachLabel(state.user)} → ${c.archer}`);
    setNotice("coach", c.alias ? `Alias guardado: ${c.alias}.` : "Alias quitado.", "good");
  },
  "alias-add": (form) => {
    const alias = form.elements.alias.value.trim(), club = form.elements.club.value.trim();
    if (!alias || !club) { setNotice("admin", "Escribe el alias y el club oficial.", "bad"); return; }
    if (state.admin.aliases.some((a) => a.alias.toLowerCase() === alias.toLowerCase())) { setNotice("admin", "Ese alias ya existe.", "bad"); return; }
    state.admin.aliases.push({ alias, club });
    audit(`Alias de club añadido: ${alias} → ${club}`);
    setNotice("admin", `Alias «${alias}» añadido.`, "good");
  },
};

/* ---------- Acceso ---------- */
function login(userName, pass) {
  const key = userName.trim().toLowerCase();
  const user = DATA.USERS[key];
  if (!user || pass !== DATA.PASSWORD) return false;
  state.user = key;
  state.profile = user.profiles[0];
  state.view = MENUS[state.profile][0][0];
  state.coachTab = "requests";
  audit("Inicio de sesión");
  return true;
}

function setup() {
  document.addEventListener("keydown", (e) => {      // puntos de la gráfica: Intro o espacio equivalen a tocar
    if ((e.key === "Enter" || e.key === " ") && e.target.matches && e.target.matches("g.pt")) { e.preventDefault(); e.target.dispatchEvent(new MouseEvent("click", { bubbles: true })); }
  });
  document.addEventListener("click", (e) => {
    syncIn();
    const svg = e.target.closest("svg.target");
    if (svg) {                                   // diana táctil: calcula la puntuación y guarda dónde cae
      if (regLocked()) return;
      const p = Target.clientToCm(svg.getBoundingClientRect(), e.clientX, e.clientY, JSON.parse(svg.dataset.view));
      const hit = Target.locate(svg.dataset.face, p.x, p.y);
      state.regError = null;
      addArrow(hit.label, hit);
      render();
      announce(`Flecha anotada: ${hit.label === "M" ? "fallo" : hit.label}`);
      return;
    }
    const el = e.target.closest("[data-act]");
    if (!el || el.disabled) return;
    const action = ACTIONS[el.dataset.act];
    if (action) { action(el, e); render(); }
  });

  document.addEventListener("change", (e) => {
    syncIn();
    const el = e.target.closest("[data-change]");
    if (!el) return;
    const handler = CHANGES[el.dataset.change];
    if (!handler) return;
    const result = handler(el);
    if (result === false) return;               // campo de texto sin efecto en pantalla: no se redibuja
    // el foco ya se está moviendo al siguiente campo: se redibuja después
    if (el.dataset.change === "bracket-score" || result === "defer") setTimeout(render, 0);
    else render();
  });

  document.addEventListener("submit", (e) => {
    syncIn();
    const form = e.target;
    if (form.id === "login-form") {
      e.preventDefault();
      const ok = login(form.elements.user.value, form.elements.pass.value);
      const error = $("#login-error");
      error.hidden = ok;
      if (!ok) error.textContent = "Usuario o contraseña incorrectos.";
      else { form.reset(); }
      render();
      return;
    }
    if (form.dataset.submit && SUBMITS[form.dataset.submit]) {
      e.preventDefault();
      SUBMITS[form.dataset.submit](form);
      render();
    }
  });

  $("#as-select").addEventListener("change", (e) => {
    state.profile = e.target.value;
    state.view = MENUS[state.profile][0][0];
    state.mine.viewing = null;
    render();
    window.scrollTo(0, 0);
  });
  $("#logout").addEventListener("click", () => {
    audit("Cierre de sesión");
    state.user = null; state.profile = null; state.view = null;
    render();
    $("#login-user").focus();
  });
  $("#reset").addEventListener("click", () => {
    state = freshState({ user: state.user, profile: state.profile, view: state.view });
    loadOwn();
    lastSync = Date.now();
    render();
    announce("Datos de la demostración reiniciados");
  });
  loadShared(STORE_MAX_AGE_MS);
  loadOwn();
  window.addEventListener("storage", (e) => {      // otra pestaña ha cambiado datos compartidos
    if (e.key !== STORE_KEY || !state.user) return;
    if (!loadShared(null)) return;
    const ae = document.activeElement;      // si se está escribiendo en un formulario no se redibuja, para no borrar lo escrito
    const typing = ae && /^(INPUT|TEXTAREA|SELECT)$/.test(ae.tagName) && $("#main").contains(ae);
    if (!typing) {
      state.notice = Object.assign({}, lastShown, state.notice);
      skipSave = true;
      try { render(); } finally { skipSave = false; }
    }
  });
  setInterval(timerTick, 100);
  render();
}

document.addEventListener("DOMContentLoaded", setup);
