/* Si existe datos_reales.js (lo genera tools/export_demo_data.py a partir de data/archery.db), la demo usa esos datos
 * seudonimizados en lugar de los ficticios de data.js. Sin ese archivo no hace nada. */
"use strict";
(function applyRealData() {
  const real = window.REAL_DATA;
  if (!real || !real.archers || !real.demo) return;
  const d = real.demo;
  const map = { "DEM-0001": d.arquera, "DEM-0002": d.todo, "DEM-0003": d.acceso1, "DEM-0004": d.acceso2, "DEM-0006": d.acceso2, "DEM-0007": d.menor };
  const to = (id) => map[id] || id;
  DATA.COMPETITIONS = real.competitions;
  DATA.ARCHERS = real.archers;
  DATA.VENUES = {};           // los datos reales no traen sede ni calendario
  DATA.EVENTS_FUTURE = [];
  DATA.USERS.arquera.archerId = d.arquera;
  DATA.USERS.todo.archerId = d.todo;
  DATA.USERS.menor.archerId = d.menor;
  DATA.CONSENTS.forEach((c) => { c.archer = to(c.archer); });
  DATA.SESSIONS.forEach((s) => { s.archer = to(s.archer); });
  DATA.UPLOADS.forEach((u) => { u.by = to(u.by); });
  DATA.REAL = true;
  document.addEventListener("DOMContentLoaded", () => { const n = document.getElementById("data-note"); if (n) n.textContent = "Prototipo · datos reales seudonimizados"; });
})();
