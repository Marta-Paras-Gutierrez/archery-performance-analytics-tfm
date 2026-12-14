"""Aplicación del MVP (Streamlit): ficha del arquero, acceso con consentimiento, entrenador, juez (clasificación y acta en PDF) y administración.

Uso: streamlit run app/streamlit_app.py   (con ARCHERY_DEMO=1 trabaja con data_demo/; sin él, con data/)
La lógica está en src/ (accounts, access, ficha_view, acta_pdf, archer_sheet); aquí solo se dibujan las pantallas.
El asistente del reglamento es una página más cuando hay clave de Gemini y libros indexados (también funciona aparte: streamlit run src/assistant/chat_app.py)
"""

import html
import io
import json
import logging
import os
import re
import sqlite3
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd      # noqa: E402
import streamlit as st   # noqa: E402

from src import config   # noqa: E402
from src.security import access, accounts   # noqa: E402
from src.data import read_calendar   # noqa: E402
from src.security import pseudonyms   # noqa: E402
from src.services import acta_pdf, admin_tools, archer_sheet, bracket, calendar_store, demo_setup, ficha_chart, ficha_view, judge_log, month_grid, my_sessions, own_sessions, register_flow, scoring, uploads   # noqa: E402
from src.ui import target_component, timer_component   # noqa: E402

logger = logging.getLogger("app")
ACCESS_DB = config.PRIVATE_DIR / "access.db"


# ---------- Aspecto ----------
# Mismos colores que el prototipo HTML. Solo CSS sobre elementos estables de Streamlit; se prueba mirando la aplicación en el móvil.
STYLE = """
<style>
#MainMenu, footer {visibility: hidden;}
.block-container {padding-top: 3.5rem; padding-bottom: 3rem; max-width: 1100px;}
.brandbar {background: #14261f; color: #fff; padding: 10px 16px; border-radius: 10px; margin-bottom: 14px; font-weight: 700;}
.brandbar small {display: block; font-weight: 400; font-size: 12px; color: #b7d3c7;}
h1 {font-size: 1.5rem !important;}
h2, h3 {font-size: 1.15rem !important;}
[data-testid="stMetric"] {background: #fff; border: 1px solid #d9dfe6; border-radius: 10px; padding: 10px 12px;}
[data-testid="stMetricValue"] {font-size: 1.5rem;}
.stButton > button, .stDownloadButton > button {min-height: 44px; border-radius: 8px; font-weight: 600;}
[data-testid="stSidebar"] {background: #e6f1ec;}
[data-testid="stSidebar"] label {font-weight: 600;}
@media (max-width: 640px) {
  .block-container {padding-left: 0.8rem; padding-right: 0.8rem;}
  h1 {font-size: 1.25rem !important;}
  [data-testid="stMetricValue"] {font-size: 1.25rem;}
}
</style>
"""


def brand_bar(subtitle):
    st.markdown(STYLE, unsafe_allow_html=True)
    st.markdown(f'<div class="brandbar">Archery Performance Analytics<small>{subtitle}</small></div>', unsafe_allow_html=True)


# ---------- Conexiones ----------
@st.cache_resource
def gold_conn():
    if config.DEMO:
        demo_setup.ensure_demo_db()         # en la demostración la base se crea sola si falta
    if not config.DB_PATH.exists():
        return None
    return sqlite3.connect(config.DB_PATH, check_same_thread=False)


@st.cache_resource
def access_conn():
    config.PRIVATE_DIR.mkdir(parents=True, exist_ok=True)
    conn = access.connect(ACCESS_DB, shared=True)
    conn.execute("PRAGMA busy_timeout = 5000")
    accounts.init(conn)
    return conn


def alphabetical(pairs):
    """Desplegables en orden alfabético (los números, en su orden natural)."""
    return sorted(pairs, key=lambda p: [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", str(p[1]))])


# ---------- Arquero ----------
def page_ficha(archer_id, key="ficha", own=False):
    conn = gold_conn()
    if conn is None:
        st.error("No hay base de datos: ejecuta `python main.py` (o `python main.py --demo`).")
        if config.DEMO and demo_setup.LAST_ERROR:
            st.code(demo_setup.LAST_ERROR)
        return
    first = ficha_view.ficha(conn, archer_id)
    if first["empty"]:
        st.info("Este arquero todavía no tiene resultados con fecha.")
        return
    options = alphabetical([(c["competition_id"], f"{c['competition']} ({str(c['start_date'])[:10]})") for c in first["competitions"]])
    labels = dict(options)
    chosen = st.selectbox("Competición", [o[0] for o in options], index=[o[0] for o in options].index(int(first["row"]["competition_id"])),
                          format_func=lambda cid: labels[cid], key=f"{key}-comp")
    planned = ficha_view.planned_rounds(conn, chosen)
    rounds = st.selectbox("Rondas previstas", [1, 2], index=planned - 1, format_func=lambda n: f"{n} {'ronda' if n == 1 else 'rondas'}", key=f"{key}-rounds-{chosen}")
    view = ficha_view.ficha(conn, archer_id, chosen, rounds)
    row = view["row"]
    st.caption(f"{view['group']} · {view['club']} · {archer_id}")
    if view["age_unconfirmed"]:
        st.info("En campo la clase de edad no está confirmada: antes de comparar con otros arqueros hay que comprobarla.")
    if view["partial"]:
        st.warning(f"Posible ronda a medias: {int(row['rounds_shot'])} de las {view['planned']} rondas previstas. La puntuación cuenta, pero no entra en el cálculo del rango. "
                   "El listado no dice si fue una retirada o un resultado bajo.")
    gap = "Primero de su grupo" if not row["gap_to_first"] else f"A {int(row['gap_to_first'])} puntos del primero"
    cols = st.columns(4)
    cols[0].metric("Posición", f"{int(row['position'])}º de {int(row['group_size'])}", gap, delta_color="off")
    cols[1].metric("Puntuación", f"{int(row['total_score'])}", _rounds_text(row), delta_color="off")
    fc = view["forecast"]
    if view["forecast_state"] == "ok":
        cols[2].metric("Puntuación esperada", f"{fc['esperada']}", f"rango {fc['rango_bajo']}–{fc['rango_alto']}", delta_color="off")
        cols[3].metric("Diferencia con su media", f"{row['score_round'] - fc['per_round']:+.1f}", f"su media previa es {fc['per_round']}", delta_color="off")
        if not fc["reliable"]:
            st.warning(f"Pocos resultados previos ({fc['previous']}): el rango es poco fiable.")
    else:
        cols[2].metric("Puntuación esperada", "—", "solo se calcula con aire libre" if view["forecast_state"] == "not-outdoor" else "sin datos previos", delta_color="off")
        cols[3].metric("Diferencia con su media", "—")
    st.subheader(f"Evolución de la liga de {view['type_name']}")
    evolution = view["evolution"].assign(fecha=lambda d: d["start_date"].dt.strftime("%d-%m-%Y")).rename(columns={"score_round": "Por ronda"})
    _ficha_chart(conn, archer_id, view, evolution, rounds, own, key)
    st.dataframe(evolution.assign(Estado=lambda d: d["partial"].map({True: "◆ a medias", False: "completa"}))[["fecha", "competition", "Por ronda", "Estado"]]
                 .rename(columns={"fecha": "Fecha", "competition": "Competición"}), hide_index=True, use_container_width=True)


def _rounds_text(row):
    """«2 rondas: 224 + 225 · media 224,5»: la puntuación de cada ronda y su media."""
    scores = [int(row[c]) for c in ("round1_score", "round2_score") if pd.notna(row[c])] or [int(row["total_score"])]
    n = len(scores)
    return f"{n} {'ronda' if n == 1 else 'rondas'}: {' + '.join(map(str, scores))} · media {row['score_round']:.1f}".replace(".", ",")


def _draw_chart(data, discipline, rounds, with_points):
    """Eje vertical de 0 al máximo posible (nunca negativo). Con altair si está; si no, las gráficas de Streamlit."""
    top = {"indoor": 300, "outdoor": 360}.get(discipline)
    try:
        import altair as alt
    except ImportError:
        alt = None
    if alt is None:
        st.scatter_chart(data.rename(columns={"series": "Serie", "value": "Puntos"}), x="Fecha", y="Puntos", color="Serie") if with_points else st.line_chart(
            data.pivot(index="Fecha", columns="series", values="value"))
        return
    limit = top * rounds if top else max(float(data["value"].max()) * 1.1, 1.0)
    base = alt.Chart(data).encode(x=alt.X("Fecha:T", title=None), y=alt.Y("value:Q", title="Puntos", scale=alt.Scale(domain=[0, limit], nice=False)),
                                  color=alt.Color("series:N", title=None), tooltip=[alt.Tooltip("Fecha:T"), alt.Tooltip("series:N", title="Serie"), alt.Tooltip("value:Q", title="Puntos")])
    chart = base.mark_line(point=True) if not with_points else base.mark_line(point=True).encode(shape=alt.Shape("series:N", title=None))
    st.altair_chart(chart.properties(height=320), use_container_width=True)


def _ficha_chart(conn, archer_id, view, evolution, rounds, own, key):
    """Gráfica de la ficha: periodo, entrenamientos propios (solo el arquero los ve) y puntuación de 1 o 2 rondas."""
    can_train = own and view["discipline"] in ficha_chart.TRAINING
    period = st.selectbox("Periodo", list(ficha_chart.PERIODS), format_func=ficha_chart.PERIODS.get, key=f"{key}-period")
    with_training = st.selectbox("Mis entrenamientos", [True, False], format_func=lambda v: "Mostrarlos junto con las tiradas" if v else "No mostrarlos",
                                 key=f"{key}-train") if can_train else False
    league = [{"day": str(r["start_date"])[:10], "per_round": float(r["Por ronda"])} for _, r in evolution.iterrows()]
    sessions = own_sessions.list_for(access_conn(), archer_id) if can_train else []
    out = ficha_chart.chart_rows(league, sessions, view["discipline"], period, rounds, with_training, can_train)
    unit = "por ronda" if rounds == 1 else f"en {rounds} rondas"
    if not out["rows"]:
        st.info("No hay resultados en ese periodo.")
        return
    data = pd.DataFrame(out["rows"]).assign(Fecha=lambda d: pd.to_datetime(d["day"]))
    st.caption(f"Puntos {unit}.")
    _draw_chart(data, view["discipline"], rounds, bool(out["trainings"]))
    if out["trainings"]:
        st.caption(f"■ {out['note']}")
    elif can_train and with_training:
        st.info("No hay entrenamientos de esta modalidad en ese periodo.")


def _format_name(key):
    return scoring.FORMATS[key]["label"]


def _show_comparison(result):
    """Resultado de la última tirada guardada frente a las anteriores del mismo formato y distancia."""
    now, cmp_ = result["comparison"]["now"], result["comparison"]
    st.subheader("Tirada guardada")
    cols = st.columns(4)
    cols[0].metric("Puntos", f"{now['total']} de {now['max']}", f"{now['arrows']} flechas", delta_color="off")
    cols[1].metric("Media por flecha", f"{now['mean']:.2f}", f"X: {now['xs']} · fallos: {now['misses']}", delta_color="off")
    if cmp_["state"] == "ok":
        cols[2].metric(f"Media de tus últimas {cmp_['n']}", f"{cmp_['avg']:.2f}", f"{cmp_['diff']:+.2f} por flecha")
        cols[3].metric("Puesto entre ellas", f"{cmp_['rank']}º de {cmp_['n'] + 1}", f"mejor anterior: {cmp_['best']:.2f}", delta_color="off")
        eq = scoring.round_equivalent(result["format"], now["mean"])
        if eq is not None:
            st.caption(f"A este ritmo, una ronda de {scoring.FORMATS[result['format']]['round_arrows']} flechas sumaría {eq} puntos.")
        if cmp_["personal_best"]:
            st.success("Récord personal en este formato y distancia.")
        if not cmp_["reliable"]:
            st.warning(f"Solo hay {cmp_['n']} tirada(s) anteriores del mismo formato y distancia: la comparación es poco fiable.")
        history = pd.DataFrame([{"fecha": r["day"], "Media por flecha": r["mean"]} for r in reversed(cmp_["rows"])] + [{"fecha": result["day"] + " (esta)", "Media por flecha": now["mean"]}])
        st.line_chart(history.set_index("fecha")["Media por flecha"])
    else:
        cols[2].metric("Media de tus últimas", "—", "sin tiradas anteriores", delta_color="off")
        st.info("Es tu primera tirada de este formato y distancia: todavía no hay con qué compararla.")
    st.caption("La comparación usa la media por flecha de la parte oficial, para no castigar una tirada incompleta. Solo la ves tú.")


def _chips(labels, face):
    return "".join(scoring.chip_html(lab, face) for lab in labels)


def _ends_html(draft):
    """Tandas de la tirada en curso: flechas de mayor a menor con su color, puntos de la tanda y acumulado."""
    rows, running = "", 0
    for i, e in enumerate(draft["ends"], 1):
        total = sum(scoring.value_of(x) for x in e["arrows"])
        if not e.get("extra"):
            running += total
        tag = " <small>(extra)</small>" if e.get("extra") else ""
        rows += (f"<tr><td>{i}{tag}</td><td>{_chips(scoring.sorted_labels(e['arrows']), draft['face'])}</td>"
                 f"<td style='text-align:right'>{total}</td><td style='text-align:right'>{'—' if e.get('extra') else running}</td></tr>")
    return ("<table style='width:100%;border-collapse:collapse'><thead><tr><th style='text-align:left'>Tanda</th><th style='text-align:left'>Flechas</th>"
            f"<th style='text-align:right'>Puntos</th><th style='text-align:right'>Acum.</th></tr></thead><tbody>{rows}</tbody></table>")


def _sheet_html(fmt, face, ends):
    """Hoja de puntuación por series, como la de la competición (en sala no hay columna X)."""
    card = scoring.scorecard(fmt, ends)
    show_x = fmt not in scoring.NO_X_FORMATS
    cell = lambda v: f"<td style='text-align:right'>{v}</td>"          # noqa: E731
    out = ""
    for k, serie in enumerate(card["series"], 1):
        rows = "".join(f"<tr><td>{r['n']}</td><td>{_chips([x for x in r['arrows'] if x], face)}</td>{cell(r['total'])}{cell(r['acc'])}"
                       f"{cell(r['xs']) if show_x else ''}{cell(r['tens'])}</tr>" for r in serie["rows"])
        head_x = "<th style='text-align:right'>X</th>" if show_x else ""
        total_x = cell(serie["xs"]) if show_x else ""
        out += (f"<p><strong>Serie {k}</strong></p><table style='width:100%;border-collapse:collapse'><thead><tr><th style='text-align:left'>Tanda</th>"
                f"<th style='text-align:left'>Flechas</th><th style='text-align:right'>Total</th><th style='text-align:right'>Acum.</th>{head_x}"
                f"<th style='text-align:right'>10</th></tr></thead><tbody>{rows}<tr><td colspan='2'><strong>Total de la serie</strong></td>"
                f"<td style='text-align:right'><strong>{serie['total']}</strong></td><td></td>{total_x}{cell(serie['tens'])}</tr></tbody></table>")
    if card["extra"]:
        out += "<p><strong>Tandas extra</strong> (no cuentan)</p>" + "".join(f"<p>{_chips(x['arrows'], face)} = {x['total']}</p>" for x in card["extra"])
    return out


def page_register(account):
    conn = access_conn()
    archer_id = account["archer_id"]
    st.caption("Anota una tirada flecha a flecha, con las teclas o tocando la diana, y compárala al terminar con tus últimas del mismo formato y distancia. "
               "Esta pantalla necesita conexión: para anotar sin cobertura está el prototipo HTML (docs/probar_en_movil.md). Solo tú ves tus tiradas.")
    if st.session_state.get("last_result"):
        _show_comparison(st.session_state["last_result"])
        if st.button("Anotar otra tirada", key="reg-new"):
            st.session_state.pop("last_result", None)
            st.rerun()
        return
    draft = st.session_state.get("draft")
    if draft is None:
        fmt = st.selectbox("Formato", list(scoring.FORMATS), format_func=_format_name, key="reg-format")
        spec = scoring.FORMATS[fmt]
        face = st.selectbox("Diana", spec["faces"], format_func=lambda f: scoring.FACES[f][0], key="reg-face")
        distance = st.selectbox("Distancia (m)", scoring.FREE_DISTANCES, index=scoring.FREE_DISTANCES.index(18), key="reg-distance") if fmt == "free" else spec["distance"]
        per_end = st.selectbox("Flechas por tanda", [3, 6], key="reg-per-end") if fmt == "free" else spec["per_end"]
        day = st.date_input("Fecha", value=date.today(), key="reg-day")
        if fmt != "free":
            st.caption(f"{spec['arrows']} flechas en tandas de {per_end}, a {distance} m. Cuenta para el récord personal si se completa.")
        if st.button("Empezar", key="reg-start"):
            st.session_state["draft"] = register_flow.new_draft(fmt, face, distance, per_end, day)
            st.rerun()
        st.caption("Tus tiradas guardadas están en «Mis tiradas».")
        return
    spec = scoring.FORMATS[draft["format"]]
    face, locked = draft["face"], register_flow.locked(draft)
    st.write(f"**{spec['label']}** · {draft['distance'] or ''} m · {scoring.FACES[face][0]} · {draft['day']}")
    labels = scoring.labels_for(face, draft["format"])
    modes = ["Teclado", "Diana"] if target_component.available() else ["Teclado"]
    mode = st.radio("Forma de anotar", modes, horizontal=True, key="reg-mode") if len(modes) > 1 else "Teclado"
    now = scoring.stats(draft["ends"], face)
    if locked:
        st.success("Parte oficial completa. Ya puedes guardar la tirada o añadir una tanda extra.")
    else:
        extra = " (tanda extra)" if draft["extra_mode"] else ""
        st.write(f"**Tanda {len(draft['ends']) + 1}**{extra} · flecha {len(draft['current']) + 1} de {draft['per_end']}")
    shown = register_flow.current_view(draft)
    slots = _chips([x["label"] for x in shown], face) + "".join("<span style='display:inline-block;min-width:1.9em;text-align:center;margin:0 2px;color:#9aa5b1'>·</span>" for _ in range(draft["per_end"] - len(shown)))
    st.markdown(f"<div aria-label='Tanda en curso' style='margin:4px 0 10px'>{slots}</div>", unsafe_allow_html=True)
    dups = register_flow.duplicates(draft)
    if dups:
        st.info(f"{dups} flecha{'s' if dups > 1 else ''} cuenta{'n' if dups > 1 else ''} como M: hay más de una flecha en la misma diana del triple y puntúa la de menor valor.")
    if mode == "Diana":
        points = [dict(x=sh["x"], y=sh["y"], spot=sh.get("spot", 0), cur=False) for e in draft["ends"] for sh in e.get("shots", []) if sh.get("x") is not None]
        points += [dict(x=sh["x"], y=sh["y"], spot=sh.get("spot", 0), cur=True) for sh in draft["current"] if sh.get("x") is not None]
        tap = target_component.target_input(face, points, locked, key="reg-target")
        if tap and tap.get("n") != st.session_state.get("reg-last-tap"):
            st.session_state["reg-last-tap"] = tap.get("n")
            if register_flow.add_arrow(draft, tap["label"], tap):
                st.rerun()
    else:
        pad = st.session_state.get("reg-pad-n", 0)
        pick = st.pills("Valor de la flecha", labels, key=f"reg-pad-{pad}", disabled=locked)
        if pick and register_flow.add_arrow(draft, pick):
            st.session_state["reg-pad-n"] = pad + 1                  # otra clave: las teclas vuelven a quedar sin pulsar
            st.rerun()
        if face in scoring.MULTI_SPOT:
            st.caption("Con las teclas no se sabe en qué diana cayó cada flecha. Para que se aplique la regla de dos flechas en la misma diana, anota tocando la diana.")
    if draft["ends"]:
        st.markdown(_ends_html(draft), unsafe_allow_html=True)
    st.write(f"Total: **{now['total']}**" + (f" de {spec['arrows'] * scoring.FACES[face][2]}" if spec["arrows"] else "") + f" · {now['arrows']} flechas" + ("" if draft["format"] in scoring.NO_X_FORMATS else f" · X: {now['xs']}"))
    a, b, c, d = st.columns(4)
    if a.button("Deshacer", key="reg-undo") and register_flow.undo(draft):
        st.rerun()
    if b.button("Descartar", key="reg-discard"):
        st.session_state.pop("draft", None)
        st.rerun()
    if locked and c.button("Tanda extra", key="reg-extra"):
        register_flow.start_extra(draft)
        st.rerun()
    if draft["ends"] and not locked and spec["arrows"] and not draft["extra_mode"] and not scoring.is_complete(draft["format"], draft["ends"]):
        st.warning(f"Parte oficial incompleta ({now['arrows']} de {spec['arrows']} flechas): se puede guardar, pero no cuenta para el récord personal.")
    if draft["ends"] and d.button("Terminar y guardar", key="reg-save"):
        comparison = scoring.compare(own_sessions.list_for(conn, archer_id), draft)
        own_sessions.save(conn, archer_id, draft["day"], draft["format"], draft["distance"], face, draft["ends"])
        st.session_state["last_result"] = {"comparison": comparison, "format": draft["format"], "day": draft["day"]}
        st.session_state.pop("draft", None)
        st.rerun()


def _compare_periods(mine):
    """Comparación de entrenamientos por periodos hacia atrás desde la última tirada del formato elegido."""
    formats = [f for f in scoring.FORMATS if scoring.FORMATS[f]["arrows"] is not None and any(s["format"] == f for s in mine)]
    if not formats:
        return
    first = my_sessions.default_compare_format(mine)
    st.subheader("Comparación por periodos")
    st.caption("Media de puntos por flecha de la parte oficial, agrupada en periodos hacia atrás desde tu última tirada de ese formato. Solo se comparan tiradas del mismo formato.")
    fmt = st.selectbox("Formato", formats, index=formats.index(first) if first in formats else 0, format_func=_format_name, key="cmp-format")
    days = st.selectbox("Periodo", [15, 30], index=1, format_func=lambda d: f"Cada {d} días", key="cmp-days")
    rows = []
    for w in my_sessions.training_windows(mine, fmt, days):
        text = "—"
        if w["change"]:
            text = {"mejora": f"▲ {w['diff']:+.2f} mejora", "baja": f"▼ {w['diff']:+.2f} baja", "igual": "= igual"}[w["change"]]
            text += " (pocas tiradas: orientativo)" if w["few"] else ""
        rows.append({"Periodo": f"{w['from']:%d-%m-%Y} a {w['to']:%d-%m-%Y}", "Tiradas": w["n"], "Flechas": w["arrows"],
                     "Media por flecha": "—" if w["mean"] is None else round(w["mean"], 2), "Cambio frente al anterior": text})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)


FACE_RADIUS_CM = {"wa18": 20, "wa40x5": 20, "wa60": 30, "wa80": 40, "wa70": 61}      # dianas de un solo blanco


def _scatter(points, face):
    """Impactos con los aros de la diana de fondo y ejes iguales, para ver dónde cae cada flecha respecto al centro."""
    try:
        import altair as alt
    except ImportError:
        st.scatter_chart(points, x="x", y="y", height=300)
        return
    radius = FACE_RADIUS_CM.get(face)
    reach = radius or max(float(points["x"].abs().max()), float(points["y"].abs().max()), 1.0) * 1.1
    scale = alt.Scale(domain=[-reach, reach], nice=False)
    layers = []
    if radius:
        from math import cos, pi, sin
        rings = pd.DataFrame([{"ring": k, "t": t, "x": radius * k / 10 * cos(2 * pi * t / 72), "y": radius * k / 10 * sin(2 * pi * t / 72)}
                              for k in range(1, 11) for t in range(73)])
        layers.append(alt.Chart(rings).mark_line(color="#9aa5b1", strokeWidth=1).encode(
            x=alt.X("x:Q", scale=scale, title="x (cm)"), y=alt.Y("y:Q", scale=scale, title="y (cm)"), detail="ring:N", order="t:Q"))
    layers.append(alt.Chart(points).mark_circle(size=60, opacity=0.8, color="#1f6f54").encode(
        x=alt.X("x:Q", scale=scale, title="x (cm)"), y=alt.Y("y:Q", scale=scale, title="y (cm)"), tooltip=["x", "y"]))
    st.altair_chart(alt.layer(*layers).properties(height=300, width=300), use_container_width=False)


def _session_detail(chosen):
    """Hoja de puntuación y descripción de dónde cayeron las flechas."""
    st.markdown(_sheet_html(chosen["format"], chosen["face"], chosen["ends"]), unsafe_allow_html=True)
    pts, n = my_sessions.positions(chosen)
    if pts:
        st.subheader("Dónde cayeron las flechas")
        st.caption("Descripción de los impactos (x, y en cm desde el centro de la diana); no da consejos.")
        _scatter(pd.DataFrame(pts), chosen["face"])
        lines = my_sessions.describe_scatter(pts)
        if len(pts) < n:
            lines.append(f"Hay {n - len(pts)} flecha(s) anotadas sin posición (teclado).")
        st.markdown("\n".join(f"- {line}" for line in lines))


def page_sessions(account):
    """Mis tiradas: orden, filtro, récord personal, comparación por periodos, hoja de puntuación y borrado."""
    conn = access_conn()
    archer_id = account["archer_id"]
    mine = own_sessions.list_for(conn, archer_id)
    with st.expander("Importar tiradas del móvil (anotadas sin conexión)"):
        st.caption("En la aplicación del móvil, abre «Mis tiradas» → «Exportar mis tiradas (JSON)» y sube aquí ese archivo. Las repetidas se saltan.")
        file = st.file_uploader("Archivo JSON", type=["json"], key="own-import")
        if file is not None and st.button("Importar", key="own-import-go"):
            try:
                done, repeated, rejected = own_sessions.import_json(conn, archer_id, json.loads(file.getvalue().decode("utf-8")))
                st.success(f"Importadas {done}; ya estaban {repeated}; no válidas {len(rejected)}.")
                for line in rejected:
                    st.warning(line)
                if done:
                    st.rerun()
            except (ValueError, UnicodeDecodeError) as error:
                st.error(f"No se pudo importar: {error}")
    st.caption("★ P.B. marca la mejor tirada de cada formato: solo parte oficial completa y sin tandas extra. Solo tú ves tus tiradas.")
    if not mine:
        st.info("Todavía no has guardado ninguna tirada. Anota la primera en «Registrar tirada».")
        return
    order = st.selectbox("Ordenar por", list(my_sessions.SORTS), format_func=my_sessions.SORTS.get, key="mine-order")
    fmt = st.selectbox("Tipo de competición", ["all"] + list(scoring.FORMATS), format_func=lambda f: "Todos" if f == "all" else _format_name(f), key="mine-filter")
    _compare_periods(mine)
    shown = my_sessions.sort_sessions(my_sessions.filter_sessions(mine, fmt), order)
    if not shown:
        st.info("No hay tiradas con este filtro.")
        return
    pb = my_sessions.personal_bests(mine)
    rows = []
    for s in shown:
        state, official, extra = my_sessions.status_of(s)
        need = scoring.FORMATS[s["format"]]["arrows"]
        label = {"libre": "Libre", "completa": "✔ Completa", "incompleta": f"⚠ Incompleta {official}/{need}"}[state]
        rows.append({"Fecha": s["day"], "Tipo": _format_name(s["format"]), "Distancia": s["distance"], "Puntos": my_sessions.total(s),
                     "Máximo": "" if need is None else need * scoring.FACES[s["face"]][2], "Estado": label + (f" · +{extra} extra (no cuentan)" if extra else ""),
                     "P.B.": "★ P.B." if pb.get(s["format"], {}).get("id") == s["session_id"] else ""})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    ids = [s["session_id"] for s in shown]
    pick = st.selectbox("Ver la hoja de una tirada", ids, format_func=lambda i: next(f"{r['Fecha']} · {r['Tipo']} · {r['Puntos']} puntos" for r, s in zip(rows, shown) if s["session_id"] == i), key="mine-pick")
    chosen = next(s for s in shown if s["session_id"] == pick)
    _session_detail(chosen)
    if st.button("Borrar esta tirada", key="mine-del"):
        own_sessions.delete(conn, archer_id, pick)
        st.rerun()


def page_access(account):
    conn = access_conn()
    archer_id = account["archer_id"]
    st.subheader("Tu código privado")
    st.caption("Compártelo solo con el entrenador que quieras. Con el código puede pedir acceso, pero no ve nada hasta que aceptes. Se enseña una sola vez al generarlo.")
    if st.button("Generar un código nuevo (anula el anterior)", key="gen-code"):
        st.session_state["new_code"] = access.create_archer_code(conn, archer_id, actor=account["username"])
    if st.session_state.get("new_code"):
        st.code(st.session_state["new_code"])
    consents = access.consents_of_archer(conn, archer_id)
    st.subheader("Solicitudes pendientes")
    pending = [c for c in consents if c["status"] == "pending"]
    for c in pending:
        st.write(f"**{c['coach']}** · pedida el {c['requested_at'][:10]}")
        if c["guardian_status"] == "pending":
            st.caption(f"Eres menor: hace falta tu aceptación y la de tu padre, madre o tutor (que registra la administración). Tú: {'✔' if c['archer_ok'] else '⏳'} · Tutor: ⏳")
        if not c["archer_ok"]:
            a, b, d = st.columns(3)
            if a.button("Aceptar", key=f"acc-{c['consent_id']}"):
                access.decide(conn, c["consent_id"], True, account["username"])
                st.rerun()
            if b.button("Aceptar y compartir mi nombre", key=f"accn-{c['consent_id']}"):
                access.decide(conn, c["consent_id"], True, account["username"], share_name=True)
                st.rerun()
            if d.button("Denegar", key=f"den-{c['consent_id']}"):
                access.decide(conn, c["consent_id"], False, account["username"])
                st.rerun()
    if not pending:
        st.write("No hay solicitudes pendientes.")
    st.subheader("Con acceso")
    now = access._now().isoformat()
    granted = [c for c in consents if c["status"] == "granted"]
    for c in granted:
        expired = c["expires_at"] <= now
        st.write(f"**{c['coach']}** · {'⌛ caducó' if expired else 'vigente hasta'} el {c['expires_at'][:10]}")
        a, b = st.columns(2)
        if a.button("Renovar", key=f"ren-{c['consent_id']}"):
            access.renew(conn, c["consent_id"], account["username"])
            st.rerun()
        if b.button("Retirar", key=f"rev-{c['consent_id']}"):
            access.revoke(conn, c["consent_id"], account["username"])
            st.rerun()
    if not granted:
        st.write("Ningún entrenador tiene acceso.")
    history = [c for c in consents if c["status"] in ("denied", "revoked")]
    if history:
        st.subheader("Historial")
        st.dataframe(pd.DataFrame(history)[["coach", "status", "decided_at"]], hide_index=True)


def page_notes(account):
    conn = access_conn()
    notes = access.notes_for(conn, account["archer_id"])
    st.subheader("Avisos")
    st.caption("Notas cortas de los entrenadores que tienen acceso a tu ficha. Son de un solo sentido.")
    if not notes:
        st.write("No tienes avisos.")
    for n in notes:
        st.write(f"{'●' if not n['read'] else '✔'} **{n['kind']}** · {n['coach']} · {n['created_at'][:10]}\n\n{n['text']}")
        if not n["read"] and st.button("Marcar como leído", key=f"read-{n['note_id']}"):
            access.mark_note_read(conn, n["note_id"], account["archer_id"])
            st.rerun()


# ---------- Entrenador ----------
def page_coach(account):
    conn, gold = access_conn(), gold_conn()
    coach = account["username"]
    st.subheader("Pedir acceso")
    code = st.text_input("Código privado del arquero", placeholder="XXXX-XXXX", key="coach-code")
    if st.button("Pedir acceso", key="coach-request") and code:
        archer = access.archer_of_code(conn, code)
        minor = bool(archer) and gold is not None and ficha_view.is_minor(gold, archer)
        try:
            result = access.request_access(conn, coach, code, is_minor=minor, max_archers=accounts.MAX_ARCHERS_PER_COACH)
        except access.QuotaExceeded as error:
            st.error(str(error))
        else:
            st.error("Código no válido. Comprueba que está bien escrito.") if result is None else st.success("Solicitud enviada. Queda pendiente: no verás nada hasta que el arquero la acepte.")
    st.caption(f"Cupo: {access.coach_slots(conn, coach)} de {accounts.MAX_ARCHERS_PER_COACH} (cuentan accesos vigentes y solicitudes pendientes).")
    consents = access.consents_of_coach(conn, coach)
    registry = config.REGISTRY_PATH
    now = access._now().isoformat()
    active = [c for c in consents if c["status"] == "granted" and c["expires_at"] > now]
    st.subheader("Estado de mis solicitudes")
    for c in consents:
        state = {"pending": "⏳ pendiente", "granted": "✔ concedido" if c["expires_at"] > now else "⌛ caducado", "denied": "✖ denegado", "revoked": "⊘ retirado"}[c["status"]]
        extra = " (falta también su padre, madre o tutor)" if c["status"] == "pending" and c["guardian_status"] else ""
        st.write(f"{ficha_view.coach_label(conn, c, registry)} · {state}{extra}")
    if not active:
        return
    labels = {c["archer_id"]: ficha_view.coach_label(conn, c, registry) for c in active}
    archer_id = st.selectbox("Arquero", sorted(labels, key=lambda a: labels[a].lower()), format_func=lambda a: labels[a], key="coach-archer")
    consent = next(c for c in active if c["archer_id"] == archer_id)
    st.info(f"Acceso concedido hasta el {consent['expires_at'][:10]}. Solo lectura. Código: {archer_id}")
    alias = st.text_input("Alias (solo lo ves tú)", value=consent["alias"] or "", max_chars=30, key=f"alias-{archer_id}")
    if st.button("Guardar alias", key=f"alias-save-{archer_id}"):
        access.set_alias(conn, consent["consent_id"], coach, alias)
        st.rerun()
    kind = st.selectbox("Tipo de aviso", sorted(access.NOTE_KINDS), key="note-kind")
    text = st.text_input(f"Aviso (máximo {access.NOTE_MAX} caracteres)", max_chars=access.NOTE_MAX, key=f"note-{archer_id}")
    if st.button("Enviar aviso", key=f"note-send-{archer_id}"):
        try:
            access.send_note(conn, coach, archer_id, kind, text)
            st.success("Aviso enviado.")
        except (ValueError, PermissionError) as error:
            st.error(str(error))
    if access.can_view_sheet(conn, "coach", coach, archer_id):
        page_ficha(archer_id, key=f"coach-{archer_id}")


# ---------- Juez ----------
def page_classification():
    gold = gold_conn()
    comps = archer_sheet.competitions(gold)
    comps = comps[comps["discipline"] != "field"]
    labels = {int(r["competition_id"]): r["name"] for _, r in comps.iterrows()}
    cid = st.selectbox("Competición", sorted(labels, key=lambda c: labels[c].lower()), format_func=lambda c: labels[c], key="judge-comp")
    table = archer_sheet.competition_table(gold, cid)
    if table.empty:
        st.info("Esta competición no tiene clasificación (solo hojas de puntuación).")
        return
    table = table.assign(Grupo=table["division_code"] + " · " + table["age_class"] + " · " + table["sex_code"])
    group = st.selectbox("Grupo", sorted(table["Grupo"].unique()), key="judge-group")
    st.dataframe(table[table["Grupo"] == group][["position", "archer_id", "club_name", "total_score"]]
                 .rename(columns={"position": "Puesto", "archer_id": "Arquero", "club_name": "Club", "total_score": "Puntos"}), hide_index=True, use_container_width=True)


# ---------- Eliminatorias ----------
_MATCH_FOOT = {"bye": "Pasa directo (bye)", "sin-partido": "Sin partido: el tercer puesto es para el único perdedor", "empate": "Empate: indicar la flecha de desempate",
               "empate-mas-cercana": "Empate en la flecha: indicar la más cercana al centro"}


def _slot_text(match, side, br):
    slot = match[side]
    if slot["kind"] == "bye":
        return "—  BYE (pasa directo)"
    if slot["kind"] == "none":
        return "—  Sin rival (bye en la semifinal)"
    if slot["kind"] == "tbd":
        return f"?  Por determinar · {'Perdedor' if match['id'] == 'BRONCE' else 'Ganador'} de {bracket.from_label(slot['from'], br)}"
    won = " ✔ Pasa" if match["winner"] == side else ""
    return f"{slot['seed']}  **{slot['archer']['id']}** · {slot['archer'].get('club', '')}{won}"


def _complete_set(key_a, key_b, side):
    """Al elegir los puntos de un arquero en una tanda, el otro se completa solo (2-0, 1-1, 0-2) si aún está vacío."""
    mine, other = (key_a, key_b) if side == "a" else (key_b, key_a)
    value = st.session_state.get(mine)
    if value is not None and st.session_state.get(other) is None:
        st.session_state[other] = 2 - value


def _match_title(match_id):
    """R0M1 -> «Partido 2»."""
    found = re.match(r"R\d+M(\d+)$", match_id)
    return f"Partido {int(found.group(1)) + 1}" if found else "Bronce" if match_id == "BRONCE" else match_id


def _match_inputs(ckey, match, cfg):
    """Campos del marcador de un partido. Devuelve (datos, limitado) o None si no hay dos participantes."""
    a, b = match["a"]["archer"], match["b"]["archer"]
    res = match["res"] or {}
    ends = range(cfg["ends"])
    prefix = f"brk-{ckey}-{match['id']}-{a['id']}-{b['id']}"
    saved = {"a": res.get("ea") or [None] * cfg["ends"], "b": res.get("eb") or [None] * cfg["ends"]}
    keys = {side: [f"{prefix}-{side}{i}" for i in ends] for side in "ab"}
    values, totals = {}, {}
    for side, slot in (("a", match["a"]), ("b", match["b"])):
        row = st.columns([3] + [1] * cfg["ends"] + [1])
        row[0].markdown(f"{slot['seed']}  **{slot['archer']['id']}** · {slot['archer'].get('club', '')}" + (" ✔ Pasa" if match["winner"] == side else ""))
        cells = []
        for i in ends:
            with row[i + 1]:
                label = f"Tanda {i + 1} de {slot['archer']['id']}"
                if cfg["mode"] == "sets":
                    cells.append(st.selectbox(label, [None, 0, 1, 2], index=[None, 0, 1, 2].index(saved[side][i]) if saved[side][i] in (0, 1, 2) else 0,
                                              format_func=lambda v: "–" if v is None else str(v), key=keys[side][i], label_visibility="collapsed",
                                              on_change=_complete_set, args=(keys["a"][i], keys["b"][i], side)))
                else:
                    cells.append(st.number_input(label, min_value=0, max_value=cfg["max"], value=saved[side][i], step=1, key=keys[side][i], label_visibility="collapsed"))
        values[side] = cells
        totals[side] = row[-1].empty()
    ea, eb = values["a"], values["b"]
    score = bracket.match_score(cfg["mode"], ea, eb, cfg)
    totals["a"].markdown(f"### {score['sa']}")
    totals["b"].markdown(f"### {score['sb']}")
    if cfg["mode"] == "sets":
        if score["invalid"] is not None:
            st.warning(f"En la tanda {score['invalid'] + 1} los dos deben sumar 2 puntos.")
        st.caption(f"Sets: {' '.join(map(str, score['sets_a'])) or '—'} = {score['sa']} · {' '.join(map(str, score['sets_b'])) or '—'} = {score['sb']}")
    else:
        st.caption(f"Acumulado: {a['id']} {score['sa']} · {b['id']} {score['sb']}")
    tba = tbb = closer = None
    if score["complete"] and score["sa"] == score["sb"]:
        top = cfg["tie_arrows"] * 10
        st.markdown(f"**Desempate** ({'flecha' if cfg['tie_arrows'] == 1 else str(cfg['tie_arrows']) + ' flechas, una por componente'})")
        tba = st.number_input(f"Desempate de {a['id']}", min_value=0, max_value=top, value=res.get("tba"), step=1, key=f"{prefix}-tba")
        tbb = st.number_input(f"Desempate de {b['id']}", min_value=0, max_value=top, value=res.get("tbb"), step=1, key=f"{prefix}-tbb")
        if tba is not None and tba == tbb:
            options = ["a", "b"]
            closer = st.radio("Misma puntuación: más cerca del centro", options, index=options.index(res["closer"]) if res.get("closer") in options else None,
                              format_func=lambda x: a["id"] if x == "a" else b["id"], key=f"{prefix}-closer")
    return bracket.result_data(cfg["mode"], cfg, ea, eb, tba, tbb, closer)


def _show_match(ckey, match, cfg, br, results):
    """Dibuja un partido y devuelve los resultados actualizados."""
    with st.container(border=True):
        st.markdown(f"**{_match_title(match['id'])}**")
        can_play = match["a"]["kind"] == "archer" and match["b"]["kind"] == "archer" and not match["bye"]
        if not can_play:
            st.markdown(_slot_text(match, "a", br))
            st.markdown(_slot_text(match, "b", br))
        if can_play:
            data, clamped = _match_inputs(ckey, match, cfg)
            if clamped:
                st.warning(f"Puntuación limitada: una tanda de {cfg['arrows']} flechas suma como máximo {cfg['max']} y el desempate, {cfg['tie_arrows'] * 10}.")
            old = results.get(match["id"])
            if data is None:
                results = bracket.clear_result(results, match["id"])
            else:
                results = bracket.set_result(results, match, data)
            if results.get(match["id"]) != old:
                st.session_state["brk-changed"] = True
        winner = match["winner"]
        foot = _MATCH_FOOT.get(match["state"]) or ("Pendiente de jugar" if can_play and match["state"] == "pendiente" else "Rival aún desconocido" if match["state"] == "pendiente" else "")
        if match["state"] in ("jugado", "desempate") and winner:
            foot = f"Ganador{' por desempate' if match['state'] == 'desempate' else ''}: {match[winner]['archer']['id']}"
        if foot:
            st.caption(foot)
    return results


def _entrants(table, encounter, group):
    """Filas (id, club, puntos) del grupo elegido, según el tipo de encuentro."""
    rows = [{"id": r["archer_id"], "club": r["club_name"], "division": r["division_code"], "sex": r["sex_code"], "score": r["total_score"]} for r in table.to_dict("records")]
    if encounter == "individual":
        return [r for r, t in zip(rows, table.to_dict("records")) if f"{t['division_code']} · {t['age_class']} · {t['sex_code']}" == group]
    division, sex = group[0], group[2:]
    return bracket.team_rows(rows, encounter, division, sex or None)


def page_bracket():
    gold = gold_conn()
    comps = archer_sheet.competitions(gold)
    comps = comps[comps["discipline"] != "field"]
    labels = {int(r["competition_id"]): r["name"] for _, r in comps.iterrows()}
    cid = st.selectbox("Competición", sorted(labels, key=lambda c: labels[c].lower()), format_func=lambda c: labels[c], key="brk-comp")
    install = str(comps[comps["competition_id"] == cid].iloc[0]["discipline"])
    table = archer_sheet.competition_table(gold, cid)
    if table.empty:
        st.info("Esta competición no tiene clasificación: no hay cuadro.")
        return
    st.caption("Cuadro a partir de la clasificación, con la colocación de cabezas de serie de la WA. Los marcadores se guardan mientras la sesión esté abierta; el cuadro no se guarda en la base.")
    encounter = st.selectbox("Encuentro", list(bracket.ENCOUNTERS), format_func=bracket.ENCOUNTERS.get, key="brk-enc")
    if encounter == "individual":
        options = sorted((table["division_code"] + " · " + table["age_class"] + " · " + table["sex_code"]).unique())
    elif encounter == "team":
        options = sorted({f"{d} {s}" for d, s in zip(table["division_code"], table["sex_code"])})
    else:
        options = sorted(table["division_code"].unique())
    group = st.selectbox("Grupo" if encounter == "individual" else "Equipos", options, key=f"brk-group-{encounter}")
    division = group[0]
    cfg = bracket.config(install, division, encounter)
    ckey = f"{cid}|{encounter}|{group}"
    st.caption(f"Formato ({bracket.FORMATS[cfg['env']]['distance']}): {cfg['ends']} {cfg['unit']} de {cfg['arrows']} flechas · desempate: "
               f"{'1 flecha' if cfg['tie_arrows'] == 1 else str(cfg['tie_arrows']) + ' flechas (una por componente)'}.")
    if encounter == "team":
        st.caption("Cada equipo suma a sus tres mejores arqueros del club en la misma división y sexo.")
    if encounter == "mixed":
        st.caption("Cada equipo mixto suma al mejor hombre y a la mejor mujer del club en la misma división.")
    entrants = _entrants(table, encounter, group)
    absent = st.multiselect("No presentados", [e["id"] for e in entrants], key=f"brk-dns-{ckey}")
    ranked = bracket.rank_entrants([{**e, "dns": e["id"] in absent} for e in entrants])
    if any(r["tie"] for r in ranked):
        st.warning("Hay empates exactos en la clasificación. La base no guarda dieces ni X, así que se mantiene el orden de la tabla: resuélvelos con una flecha de desempate antes de fijar el cuadro.")
    all_results = st.session_state.setdefault("brk-results", {})
    results, removed = bracket.clean(ranked, all_results.get(ckey, {}))
    if removed:
        st.info(f"Cambió el rival de {removed} partido(s): se borraron sus marcadores.")
    br = bracket.build(ranked, results)
    if br.get("error"):
        st.warning(br["error"])
        return
    byes = sum(1 for m in br["rounds"][0]["matches"] if m["bye"])
    st.caption(f"{br['count']} en el cuadro{f' ({len(absent)} no presentado(s))' if absent else ''} · cuadro de {br['size']}" + (f" · {byes} bye(s) (solo en la primera ronda)" if byes else ""))
    st.session_state["brk-changed"] = False
    for rnd in br["rounds"]:
        st.subheader(rnd["name"])
        for match in rnd["matches"]:
            results = _show_match(ckey, match, cfg, br, results)
    if br["bronze"]:
        st.subheader("Bronce")
        results = _show_match(ckey, br["bronze"], cfg, br, results)
    all_results[ckey] = results
    p = br["podium"]
    st.markdown(f"🥇 Oro: **{p['gold']['id'] if p['gold'] else 'por decidir'}** · 🥈 Plata: **{p['silver']['id'] if p['silver'] else 'por decidir'}** · "
                f"🥉 Bronce: **{p['bronze']['id'] if p['bronze'] else 'por decidir'}**")
    if st.session_state.get("brk-changed"):
        st.session_state["brk-changed"] = False
        st.rerun()


# ---------- Registro de la competición ----------
def _judge_log(cid, install):
    return st.session_state.setdefault("judge-logs", {}).setdefault(cid, judge_log.new_log(install))


def _retired(cid):
    """No presentados marcados en «Eliminatorias» para esta competición."""
    return sum(len(v) for k, v in st.session_state.items() if str(k).startswith(f"brk-dns-{cid}|") and isinstance(v, list))


def _time_text(value):
    return value.strftime("%H:%M") if value else ""


def _notice(error, done):
    st.error(error) if error else st.success(done)


def page_log():
    gold = gold_conn()
    comps = archer_sheet.competitions(gold)
    labels = {int(r["competition_id"]): r["name"] for _, r in comps.iterrows()}
    cid = st.selectbox("Competición", sorted(labels, key=lambda c: labels[c].lower()), format_func=lambda c: labels[c], key="log-comp")
    install = str(comps[comps["competition_id"] == cid].iloc[0]["discipline"])
    log = _judge_log(cid, install)
    st.caption("El registro vive en esta sesión (no se guarda en la base) y alimenta los horarios del acta.")
    sp = log["suspension"]
    st.markdown("⏸ **Suspendida**" if sp and sp["active"] else "▶ **En curso**")
    log["has_bracket"] = st.checkbox("Hay eliminatorias", value=log["has_bracket"], key=f"log-br-{cid}")
    with st.form(f"log-starts-{cid}"):
        st.subheader("Inicio de rondas")
        values = {s: st.text_input(s, value=log["starts"].get(s, ""), placeholder="hh:mm", key=f"log-start-{cid}-{s}") for s in judge_log.stages(log)}
        if st.form_submit_button("Guardar horas"):
            log["starts"].update({k: v.strip() for k, v in values.items()})
            st.success("Horas de inicio guardadas.")
    st.subheader("Rondas de entrenamiento oficial")
    for i, t in enumerate(log["training"]):
        if st.button(f"Quitar · {t['time']} · {t['note'] or 'Entrenamiento oficial'}", key=f"log-trdel-{cid}-{i}"):
            log["training"].pop(i)
            st.rerun()
    if not log["training"]:
        st.caption("Sin rondas de entrenamiento registradas.")
    t_time = st.time_input("Hora del entrenamiento", value=None, key=f"log-trtime-{cid}")
    t_note = st.text_input("Nota (opcional)", key=f"log-trnote-{cid}")
    if st.button("Añadir entrenamiento", key=f"log-tradd-{cid}"):
        error = judge_log.add_training(log, _time_text(t_time), t_note.strip())
        _notice(error, "Ronda de entrenamiento añadida.")
    st.subheader("Entradas a tanda")
    st.caption("Apunta la hora a la que entra cada turno. Con letras (AB y CD) el cronómetro se activa dos veces por tanda; sin letra, una. "
               "La serie 1 empieza por AB y luego CD; la serie 2, por CD y luego AB. No van al acta.")
    log["per_series"] = st.selectbox("Tandas por serie", list(judge_log.PER_SERIES), index=list(judge_log.PER_SERIES).index(log["per_series"]),
                                     format_func=judge_log.PER_SERIES.get, key=f"log-per-{cid}")
    nxt = judge_log.next_entry(log["entries"][-1] if log["entries"] else None, log["per_series"])
    n = len(log["entries"])                     # al registrar una entrada, los campos se rellenan con la siguiente prevista
    series = st.selectbox("Serie", [1, 2], index=min(nxt["series"], 2) - 1, key=f"log-series-{cid}-{n}")
    end = st.number_input("Tanda", min_value=1, max_value=log["per_series"], value=min(nxt["end"], log["per_series"]), step=1, key=f"log-end-{cid}-{n}")
    turn = st.selectbox("Turno", list(judge_log.TURNS), index=list(judge_log.TURNS).index(nxt["turn"]), format_func=judge_log.TURNS.get, key=f"log-turn-{cid}-{n}")
    e_time = st.time_input("Hora", value=None, key=f"log-etime-{cid}-{n}")
    st.caption(f"Orden previsto en la serie {min(nxt['series'], 2)}: {' → '.join(judge_log.turn_order(nxt['series']))}.")
    if st.button("Registrar entrada", key=f"log-eadd-{cid}"):
        error = judge_log.add_entry(log, int(series), int(end), turn, _time_text(e_time))
        if error:
            st.error(error)
        else:
            st.rerun()
    if log["entries"]:
        st.dataframe(pd.DataFrame([{"Serie": x["series"], "Tanda": x["end"], "Turno": judge_log.TURNS[x["turn"]], "Hora": x["time"]} for x in log["entries"]]),
                     hide_index=True, use_container_width=True)
        if st.button("Quitar la última entrada", key=f"log-edel-{cid}"):
            log["entries"].pop()
            st.rerun()
    else:
        st.caption("Sin entradas registradas.")
    st.subheader("Suspensión")
    if sp and sp["active"]:
        st.error(f"⏸ Competición suspendida desde las {sp['time']}. Motivo: {sp['reason']}{f' ({sp['detail']})' if sp['detail'] else ''}.")
        r_time = st.time_input("Hora de reanudación", value=None, key=f"log-rtime-{cid}")
        if st.button("Reanudar competición", key=f"log-resume-{cid}"):
            judge_log.resume(log, _time_text(r_time) or datetime.now().strftime("%H:%M"))
            st.rerun()
    else:
        reason = st.selectbox("Motivo", judge_log.SUSPENSION_REASONS, key=f"log-reason-{cid}")
        detail = st.text_input("Detalle (obligatorio si es «Otro»)", key=f"log-detail-{cid}")
        s_time = st.time_input("Hora de la suspensión", value=None, key=f"log-stime-{cid}")
        if st.button("Suspender competición", key=f"log-suspend-{cid}"):
            error = judge_log.suspend(log, reason, detail.strip(), _time_text(s_time) or datetime.now().strftime("%H:%M"))
            if error:
                st.error(error)
            else:
                st.rerun()
        if sp:
            st.caption(f"Última suspensión: {sp['reason']}, de las {sp['time']} a las {sp.get('resumed', '')}.")
    st.info("El acta tiene su propia pestaña y recoge estos horarios.")


def page_acta():
    gold = gold_conn()
    comps = archer_sheet.competitions(gold)
    labels = {int(r["competition_id"]): r["name"] for _, r in comps.iterrows()}
    cid = st.selectbox("Competición", sorted(labels, key=lambda c: labels[c].lower()), format_func=lambda c: labels[c], key="acta-comp")
    row = comps[comps["competition_id"] == cid].iloc[0]
    st.caption("Los nombres de jueces y firmas se escriben aquí y no se guardan: solo van en el PDF que descargas.")
    install = st.selectbox("Instalación", list(acta_pdf.INSTALLATIONS), format_func=lambda k: acta_pdf.INSTALLATIONS[k], key="acta-install")
    place = st.text_input("Lugar de celebración", key="acta-place")
    terrain = st.selectbox("Terreno", list(acta_pdf.TERRAINS), format_func=acta_pdf.TERRAINS.get, key="acta-terrain") if install == "aire" else ""
    president = st.text_input("Presidente de la comisión de jueces", key="acta-president")
    start = str(row["start_date"] or "")[:10]
    rating = {}
    st.markdown("**Evaluación**")
    for i, label in enumerate(acta_pdf.EVALUATION):
        score = st.selectbox(label, [0, 1, 2, 3, 4, 5], format_func=lambda n: "—" if n == 0 else acta_pdf.RATINGS[n - 1], key=f"acta-rate-{i}")
        rating[str(i)] = {"score": score, "comment": ""}
    checks_df = st.data_editor(pd.DataFrame({"Comprobación": acta_pdf.CHECKS, "Estado": "", "Nota": ""}), hide_index=True, key="acta-checks", use_container_width=True,
                               disabled=["Comprobación"], column_config={"Estado": st.column_config.SelectboxColumn(options=["", "ok", "mejorable", "na"])})
    checks = {str(i): {"state": r["Estado"], "note": r["Nota"]} for i, r in checks_df.iterrows()}
    text = {key: st.text_area(label, key=f"acta-text-{key}") for key, label in acta_pdf.NOTES}
    log = _judge_log(cid, str(row["discipline"]))
    generated = judge_log.schedule_text(log, _retired(cid))
    schedule = st.text_area("Horarios de la competición (se generan desde el registro; si cambia el registro se vuelven a generar)", value=generated,
                            height=220, key=f"acta-schedule-{cid}-{hash(generated)}")
    st.markdown("**Amonestaciones emitidas en el evento**")
    warn_df = st.data_editor(pd.DataFrame({"type": acta_pdf.WARNINGS, "name": "", "role": "", "territory": "", "comment": ""}), key="acta-warnings", hide_index=True,
                             use_container_width=True, disabled=["type"], column_config={"type": "Amonestación", "name": "Nombre", "role": "Cargo", "territory": "Territorial", "comment": "Comentarios"})
    adapted = st.text_area("Competiciones de arco adaptado", key="acta-adapted")
    field3d = st.text_area("Competiciones de campo y 3D", key="acta-field3d")
    other = st.text_area("Otros comentarios / observaciones adicionales", key="acta-other")
    appeal = st.radio("¿Se ha recurrido al jurado de apelación?", ["no", "si"], key="acta-appeal")
    st.markdown("**Relación de los jueces de la competición**")
    judges_df = st.data_editor(pd.DataFrame({"name": ["", ""], "role": acta_pdf.JUDGE_ROLES[:2], "licence": ["", ""], "category": ["", ""]}), num_rows="dynamic", key="acta-judges",
                               column_config={"role": st.column_config.SelectboxColumn(options=acta_pdf.JUDGE_ROLES)})
    sign_name = st.text_input("Firma: nombre", key="acta-sign")
    signature = st.file_uploader("Imagen de la firma (opcional)", type=["png"], key="acta-signature")
    logo = st.file_uploader("Escudo de la cabecera (opcional; no se guarda en el repositorio)", type=["png", "jpg", "jpeg"], key="acta-logo")
    acta = {"info": {"name": row["name"], "place": place, "install": install, "terrain": terrain, "start": start, "end": start, "president": president},
            "rating": rating, "checks": checks, "text": text, "appeal": appeal, "judges": judges_df.to_dict("records"),
            "sign": {"name": sign_name, "date": start}, "participation": ficha_view.participation(gold, cid),
            "schedule": schedule, "adapted": adapted, "field3d": field3d, "other": other,
            "warnings": [r for r in warn_df.to_dict("records") if any(str(r[k]).strip() for k in ("name", "role", "territory", "comment"))]}
    buffer = io.BytesIO()
    acta_pdf.build_acta_pdf(acta, buffer, logo_png=logo.getvalue() if logo else None, signature_png=signature.getvalue() if signature else None)
    st.download_button("Descargar el acta en PDF", buffer.getvalue(), file_name="acta.pdf", mime="application/pdf", key="acta-download")


# ---------- Administración ----------
def page_admin(account):
    conn = access_conn()
    st.subheader("Cuentas")
    st.dataframe(pd.DataFrame(accounts.list_accounts(conn)), hide_index=True, use_container_width=True)
    with st.form("new-account"):
        username = st.text_input("Usuario")
        password = st.text_input("Contraseña (mínimo 8 caracteres)", type="password")
        profiles = st.multiselect("Perfiles", list(accounts.PROFILES), format_func=lambda p: accounts.PROFILE_LABELS[p])
        archer_id = st.text_input("Identificador de arquero (si tiene perfil de arquero)")
        if st.form_submit_button("Crear cuenta"):
            try:
                accounts.create_account(conn, username, password, profiles, archer_id or None, actor=account["username"])
                st.success("Cuenta creada.")
            except ValueError as error:
                st.error(str(error))
    st.subheader("Autorizaciones de tutor pendientes")
    st.caption("Para menores: la administración registra aquí la autorización del padre, madre o tutor (por escrito o por el medio acordado).")
    pending = [r for r in conn.execute("SELECT * FROM consents WHERE status = 'pending' AND guardian_status = 'pending'")]
    for c in pending:
        st.write(f"Arquero {c['archer_id']} · entrenador {c['coach']} · pedida el {c['requested_at'][:10]}")
        a, b = st.columns(2)
        if a.button("Registrar autorización", key=f"g-ok-{c['consent_id']}"):
            access.guardian_decide(conn, c["consent_id"], True, account["username"])
            st.rerun()
        if b.button("Registrar rechazo", key=f"g-no-{c['consent_id']}"):
            access.guardian_decide(conn, c["consent_id"], False, account["username"])
            st.rerun()
    if not pending:
        st.write("No hay autorizaciones pendientes.")
    st.subheader("Registro de cambios")
    st.dataframe(pd.DataFrame([dict(r) for r in access.audit_rows(conn, 100)]), hide_index=True, use_container_width=True)


# ---------- Subir competición ----------
def page_upload(account):
    """El arquero envía el PDF de una competición que no está en su ficha; la administración lo revisa."""
    conn = access_conn()
    archer_id = account["archer_id"]
    st.caption("Sube el PDF con el listado de resultados de una competición que no esté en tu ficha. La administración lo revisa antes de darlo por bueno; "
               "mientras tanto no cambia tu ficha. El PDF se guarda en la base privada y no se publica.")
    st.caption("Una misma liga puede existir en varias comunidades; la comunidad evita que se mezclen.")
    with st.form("upload-form", clear_on_submit=True):
        kind = st.selectbox("Tipo de competición", list(uploads.KINDS), format_func=uploads.KINDS.get)
        region = st.selectbox("Comunidad autónoma", [""] + uploads.REGIONS, format_func=lambda r: r or "Elige una")
        name = st.text_input("Nombre de la competición")
        file = st.file_uploader("Archivo PDF con el listado de resultados", type=["pdf"])
        if st.form_submit_button("Enviar a revisión"):
            try:
                uploads.submit(conn, archer_id, kind, region, name, file.name if file else "", file.getvalue() if file else b"")
                st.success("Enviado a revisión.")
            except ValueError as error:
                st.error(str(error))
    mine = uploads.list_for(conn, archer_id)
    st.subheader(f"Mis archivos enviados ({len(mine)})")
    for u in mine:
        st.write(f"**{u['competition']}** · {u['region']} · {u['file_name']} · {uploads.STATUS_LABELS[u['status']]}")
        if u["status"] == "pending" and st.button("Retirar", key=f"up-del-{u['upload_id']}"):
            uploads.delete_own(conn, archer_id, u["upload_id"])
            st.rerun()
    if not mine:
        st.caption("Todavía no has enviado ningún archivo.")


def page_uploads_admin(account):
    """Revisión por excepción: los que pasan los controles se aprueban de una vez; solo se miran los que fallan."""
    conn = access_conn()
    st.caption("Los que pasan los controles quedan provisionales y se aprueban de una vez; solo se miran los que fallan. Los controles no leen el contenido del PDF: "
               "eso lo hace el proceso de carga.")
    fail, ok = uploads.pending(conn)
    st.subheader(f"Requieren revisión ({len(fail)})")
    for u in fail:
        st.write(f"**{u['file_name']}** · {u['archer_id']} · {u['competition']} · {u['region']}")
        for passed, text in uploads.checks(conn, u["upload_id"]):
            st.write(("✔ " if passed else "✖ ") + text)
        st.download_button("Descargar el PDF", uploads.content_of(conn, u["upload_id"]), file_name=u["file_name"], mime="application/pdf", key=f"upd-{u['upload_id']}")
        a, b = st.columns(2)
        if a.button("Aprobar igualmente", key=f"up-ok-{u['upload_id']}"):
            uploads.decide(conn, u["upload_id"], True, account["username"])
            st.rerun()
        if b.button("Rechazar", key=f"up-no-{u['upload_id']}"):
            uploads.decide(conn, u["upload_id"], False, account["username"])
            st.rerun()
    if not fail:
        st.write("No hay archivos que requieran revisión.")
    st.subheader(f"Pasan los controles: provisionales ({len(ok)})")
    if ok:
        st.dataframe(pd.DataFrame([{"Archivo": u["file_name"], "Arquero": u["archer_id"], "Competición": u["competition"], "Comunidad": u["region"]} for u in ok]),
                     hide_index=True, use_container_width=True)
        if st.button(f"Aprobar los {len(ok)} provisionales", key="up-ok-all"):
            uploads.approve_passing(conn, account["username"])
            st.rerun()
    else:
        st.write("No hay archivos provisionales.")
    done = uploads.resolved(conn)
    if done:
        st.subheader("Resueltos")
        st.dataframe(pd.DataFrame([{"Archivo": u["file_name"], "Arquero": u["archer_id"], "Estado": uploads.STATUS_LABELS[u["status"]], "Resuelto por": u["decided_by"]} for u in done]),
                     hide_index=True, use_container_width=True)


# ---------- Duplicados, carga de PDF y alias de club ----------
def page_duplicates(account):
    """Fichas que podrían ser la misma persona. Nada se fusiona sin confirmación; tras fusionar hay que regenerar Silver y Gold."""
    pairs = pseudonyms.load_possible_duplicates(config.REGISTRY_PATH)
    st.caption("Fichas que podrían ser la misma persona. Nada se fusiona sin tu confirmación. Por defecto solo se ven los identificadores.")
    if pairs.empty:
        st.success("✔ No quedan posibles duplicados.")
        return
    names = st.checkbox("Mostrar los nombres (solo administración)", key="dup-names")
    conn = access_conn()
    for i, p in pairs.reset_index(drop=True).iterrows():
        a, b = p["archer_id_a"], p["archer_id_b"]
        st.write(f"**{a}** y **{b}** · {p['reason']}" + (f" · {p['name_a'] or '—'} / {p['name_b'] or '—'}" if names else ""))
        c1, c2 = st.columns(2)
        if c1.button("Fusionar", key=f"dup-merge-{i}-{a}-{b}"):
            if pseudonyms.merge_archers(config.REGISTRY_PATH, a, b):
                access.audit(conn, account["username"], "fichas fusionadas", f"{a} y {b}")
                st.session_state["dup-notice"] = f"Fichas {a} y {b} fusionadas. Para que los datos usen un único identificador, regenera Silver y Gold en «Carga de PDF»."
            else:
                st.session_state["dup-notice"] = "No se pudo fusionar: una de las fichas ya no está activa."
            st.rerun()
        if c2.button("Son distintos", key=f"dup-no-{i}-{a}-{b}"):
            pseudonyms.dismiss_duplicate(config.REGISTRY_PATH, a, b)
            access.audit(conn, account["username"], "marcados como distintos", f"{a} y {b}")
            st.session_state["dup-notice"] = f"{a} y {b} marcados como personas distintas."
            st.rerun()
    if st.session_state.get("dup-notice"):
        st.info(st.session_state.pop("dup-notice"))


def page_pdf_load(account):
    """Sube los PDF de la federación a la carpeta de entrada y ejecuta el proceso Raw → Silver → Gold."""
    st.caption("Sube los PDF de la federación y ejecuta el proceso. El lector se elige solo según el formato. Los PDF y los nombres no se publican: "
               "quedan en `data/` (fuera del repositorio).")
    if config.DEMO:
        st.info("Modo demostración: así se ve la pantalla, pero aquí no se cargan datos reales (los controles están desactivados).")
    files = st.file_uploader("Archivos PDF", type=["pdf"], accept_multiple_files=True, key="pdf-files", disabled=config.DEMO)
    if st.button("Guardar en la carpeta de entrada", key="pdf-save", disabled=config.DEMO or not files):
        saved, rejected = admin_tools.save_pdfs([(f.name, f.getvalue()) for f in files or []], config.RAW_DIR)
        access.audit(access_conn(), account["username"], "PDF guardados en la carpeta de entrada", f"{len(saved)} archivo(s)")
        if saved:
            st.success(f"Guardados: {', '.join(saved)}")
        for name, reason in rejected:
            st.error(f"{name}: {reason}")
    st.caption("El proceso lee todos los PDF de la carpeta de entrada; puede tardar varios minutos y regenera las tablas.")
    if st.button("Ejecutar el proceso", key="pdf-run", disabled=config.DEMO):
        with st.spinner("Ejecutando main.py…"):
            code, output = admin_tools.run_pipeline(config.PROJECT_ROOT)
        access.audit(access_conn(), account["username"], "proceso de carga ejecutado", f"código {code}")
        gold_conn.clear()
        (st.success if code == 0 else st.error)("Proceso terminado." if code == 0 else f"El proceso terminó con error (código {code}).")
        st.code(output or "(sin salida)")


def page_club_aliases(account):
    """Nombres distintos que son el mismo club: los resultados se agrupan con el nombre oficial."""
    st.caption("Nombres distintos que son el mismo club. Los resultados se agrupan con el nombre oficial al ejecutar el proceso de carga.")
    table = admin_tools.load_aliases(config.ALIASES_PATH)
    if table.empty:
        st.info("Todavía no hay tabla de alias: se crea al ejecutar el proceso de carga.")
    else:
        edited = st.data_editor(table[["club_key", "club_name", "status", "variants", "results", "note"]], hide_index=True, use_container_width=True, key="alias-table",
                                disabled=["club_key", "variants", "results", "note"],
                                column_config={"club_key": "Clave", "club_name": "Club oficial", "status": st.column_config.SelectboxColumn("Estado", options=["propuesto", "confirmado"]),
                                               "variants": "Variantes vistas", "results": "Resultados", "note": "Nota"})
        if st.button("Guardar cambios", key="alias-save"):
            changed = 0
            for (_, old), (_, new) in zip(table.iterrows(), edited.iterrows()):
                if (old["club_name"], old["status"]) != (new["club_name"], new["status"]) and admin_tools.set_official(config.ALIASES_PATH, new["club_key"], new["club_name"], new["status"]):
                    changed += 1
            access.audit(access_conn(), account["username"], "alias de club editados", f"{changed} fila(s)")
            st.success(f"{changed} fila(s) actualizadas.")
        key = st.selectbox("Quitar una fila", [""] + list(table["club_key"]), key="alias-del-key")
        if key and st.button("Quitar", key="alias-del"):
            admin_tools.remove_alias(config.ALIASES_PATH, key)
            access.audit(access_conn(), account["username"], "alias de club quitado", key)
            st.rerun()
        st.caption("Si ese club vuelve a aparecer en un PDF, el proceso volverá a proponer la fila.")
    with st.form("alias-add", clear_on_submit=True):
        st.subheader("Añadir alias")
        alias = st.text_input("Alias")
        club = st.text_input("Club oficial")
        if st.form_submit_button("Añadir"):
            error = admin_tools.add_alias(config.ALIASES_PATH, alias, club)
            if error:
                st.error(error)
            else:
                access.audit(access_conn(), account["username"], "alias de club añadido", f"{alias} → {club}")
                st.success(f"Alias «{alias}» añadido.")


# ---------- Asistente del reglamento ----------
def _assistant_missing():
    """Motivo por el que el asistente no puede arrancar, o None si está listo."""
    import importlib.util
    try:                                       # la clave puede venir de .env, del entorno o de los secretos de Streamlit
        if "GEMINI_API_KEY" in st.secrets and not os.environ.get("GEMINI_API_KEY"):
            os.environ["GEMINI_API_KEY"] = st.secrets["GEMINI_API_KEY"]
    except Exception:
        pass
    if not (os.environ.get("GEMINI_API_KEY") or _dotenv_has_key()):
        return "Falta la clave `GEMINI_API_KEY` (archivo `.env` o secretos de Streamlit)."
    if not (config.PROJECT_ROOT / "data" / "chroma_rulebooks" / "libros.json").exists():
        return "Faltan los libros indexados. Ejecuta `python tools/index_rulebooks.py`."
    if any(importlib.util.find_spec(m) is None for m in ("langchain_chroma", "langgraph", "langchain_google_genai")):
        return "Faltan las librerías del asistente (`langchain-chroma`, `langgraph`, `langchain-google-genai`)."
    return None


def _dotenv_has_key():
    env = config.PROJECT_ROOT / ".env"
    return env.exists() and any(line.strip().startswith("GEMINI_API_KEY=") and line.strip() != "GEMINI_API_KEY=" for line in env.read_text(encoding="utf-8").splitlines())


def page_rules(account=None):
    """Chat con los libros de la WA (src/assistant/chat_app.py) como una página más."""
    st.caption("Responde solo con el texto de los libros, indicando libro, capítulo y artículo. Tu pregunta se envía a Google (Gemini) para buscar y redactar la respuesta; "
               "no escribas datos personales.")
    missing = _assistant_missing()
    if missing:
        st.info(f"El asistente no está activo en este equipo. {missing}")
        return
    from src.assistant import chat_app
    chat_app.main(embedded=True)


# ---------- Cronómetro ----------
def page_timer(account=None):
    """Cronómetro de tanda y cronómetro libre; el reloj corre en el navegador."""
    if not timer_component.show():
        st.warning("Este Streamlit no puede mostrar el cronómetro.")


# ---------- Calendario ----------
def page_calendar(account=None):
    df = calendar_store.load(config.CALENDAR_PATH)
    changes = calendar_store.changes(df)
    if len(changes):
        st.warning("Cambios en las próximas competiciones: " + "; ".join(f"{r['name']} ({calendar_store.STATUS_LABELS[r['status']].lower()})" for _, r in changes.iterrows()))
    _month_grid(df)
    up = calendar_store.upcoming(df)
    st.subheader("Próximas")
    if up.empty:
        st.info("No hay competiciones próximas publicadas. La administración las publica tras revisar el calendario de la federación.")
    for _, r in up.iterrows():
        _event_line(r)
    past = calendar_store.past(df)
    if not past.empty:
        st.subheader("Pasadas")
        for _, r in past.iterrows():
            _event_line(r)


def _event_line(r):
    url = calendar_store.maps_url(r["venue"], r["place"])
    sede = f"[{r['venue'] or r['place']} (ver en el mapa)]({url})" if url else "Sede sin indicar"
    estado = f" · **{calendar_store.STATUS_LABELS[r['status']]}**" if r["status"] != "ok" else ""
    fecha = r["start_date"] if r["start_date"] == r["end_date"] else f"{r['start_date']} al {r['end_date']}"
    nombre = f"~~{r['name']}~~" if r["status"] == "cancelled" else r["name"]
    st.markdown(f"**{nombre}** · {calendar_store.TYPE_LABELS.get(r['type'], '')}{estado}  \n{fecha} · {sede}")


def _month_grid(df):
    """Calendario del mes con las competiciones publicadas (los festivos todavía no están cargados)."""
    today = date.today()
    year, month = st.session_state.get("cal-month", (today.year, today.month))
    prev_col, title_col, next_col, today_col = st.columns([1, 4, 1, 1])
    if prev_col.button("‹", key="cal-prev", help="Mes anterior"):
        st.session_state["cal-month"] = month_grid.shift(year, month, -1)
        st.rerun()
    if next_col.button("›", key="cal-next", help="Mes siguiente"):
        st.session_state["cal-month"] = month_grid.shift(year, month, 1)
        st.rerun()
    if today_col.button("Hoy", key="cal-today"):
        st.session_state["cal-month"] = (today.year, today.month)
        st.rerun()
    title_col.markdown(f"### {month_grid.month_title(year, month)}")
    published = calendar_store.published(df)
    events = [{"name": r["name"], "start": r["start_date"], "end": r["end_date"], "status": r["status"]} for _, r in published.iterrows()]
    by_day = month_grid.events_by_day(events, year, month)
    cell = "border:1px solid #d5dbe3;vertical-align:top;height:74px;padding:3px;font-size:11px;overflow:hidden"
    head = "".join(f"<th style='text-align:center;font-size:12px'>{d}</th>" for d in month_grid.WEEKDAYS)
    body = ""
    for week in month_grid.weeks(year, month):
        body += "<tr>"
        for d in week:
            if not d:
                body += "<td style='border:1px solid #eef1f5'></td>"
                continue
            names = "".join(f"<div style='margin-top:2px;line-height:1.2{';text-decoration:line-through' if e['status'] == 'cancelled' else ''}'>{html.escape(str(e['name']))}</div>"
                            for e in by_day.get(d, []))
            mark = "outline:2px solid #1f6f54;outline-offset:-2px;" if (year, month, d) == (today.year, today.month, today.day) else ""
            fill = "background:#e6f2ec;" if names else ""
            body += f"<td style='{cell};{mark}{fill}'><strong>{d}</strong>{names}</td>"
        body += "</tr>"
    st.markdown(f"<table style='width:100%;table-layout:fixed;border-collapse:collapse'><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>", unsafe_allow_html=True)
    st.caption("Los festivos nacionales y autonómicos todavía no están cargados.")


def page_calendar_admin(account):
    st.caption("Sube el PDF del calendario (RFETA o Cantabria), revisa las filas leídas y marca «Revisada» para publicarlas. El PDF no se guarda.")
    pdf = st.file_uploader("Calendario en PDF", type="pdf", key="cal-pdf")
    df = calendar_store.load(config.CALENDAR_PATH)
    if pdf is not None and st.button("Leer calendario", key="cal-read"):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / Path(pdf.name).name
            path.write_bytes(pdf.getvalue())
            try:
                new = read_calendar.read_calendar(path)
            except ValueError as error:
                st.error(str(error))
                new = []
        if new:
            merged = read_calendar.merge_events(df.to_dict("records"), new)
            calendar_store.save(pd.DataFrame(merged, columns=read_calendar.COLUMNS), config.CALENDAR_PATH)
            st.success(f"{len(new)} filas leídas. Revísalas abajo.")
            st.rerun()
    if df.empty:
        st.info("Todavía no hay calendario cargado.")
        return
    view = df.assign(reviewed=df["reviewed"].astype(str) == "sí")
    edited = st.data_editor(
        view, key="cal-editor", hide_index=True, use_container_width=True,
        column_config={"reviewed": st.column_config.CheckboxColumn("Revisada"),
                       "status": st.column_config.SelectboxColumn("Estado", options=list(calendar_store.STATUS_LABELS)),
                       "type": st.column_config.SelectboxColumn("Modalidad", options=list(calendar_store.TYPE_LABELS))},
        disabled=["federation", "source_file", "source_note", "warnings", "source_start", "date_is_assumed"])
    pending = int((~edited["reviewed"]).sum())
    st.caption(f"{pending} filas sin revisar; las {int(edited['reviewed'].sum())} revisadas se publican. Las fechas supuestas y los avisos están en las columnas «date_is_assumed» y «warnings».")
    if st.button("Guardar cambios", key="cal-save"):
        calendar_store.save(edited.assign(reviewed=edited["reviewed"].map({True: "sí", False: "no"})), config.CALENDAR_PATH)
        st.success("Calendario guardado.")


# ---------- Inicio de sesión y menú ----------
def login_screen():
    conn = access_conn()
    brand_bar("Entrar")
    if config.DEMO and not accounts.list_accounts(conn):
        gold = gold_conn()
        if gold is not None:
            demo_setup.seed_accounts(conn, gold)
    if config.DEMO:
        st.info(f"Demostración con datos ficticios. Usuarios: {', '.join(demo_setup.DEMO_ACCOUNTS)}. Contraseña: {demo_setup.DEMO_PASSWORD}. "
                "Los datos que anotes se pueden perder al reiniciar el servidor.")
    if not accounts.list_accounts(conn):
        st.info("Todavía no hay cuentas. Crea la de la administradora (tendrá todos los perfiles).")
        with st.form("first-admin"):
            username = st.text_input("Usuario")
            password = st.text_input("Contraseña (mínimo 8 caracteres)", type="password")
            archer = st.text_input("Identificador de arquero propio (opcional)")
            if st.form_submit_button("Crear cuenta de administradora"):
                try:
                    profiles = ["coach", "judge", "admin"] + (["archer"] if archer else [])
                    accounts.create_account(conn, username, password, profiles, archer or None, actor="instalación")
                    account = accounts.authenticate(conn, username, password)
                    st.session_state["account"], st.session_state["profile"] = account, account["profiles"][0]
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))
        return
    with st.form("login"):
        username = st.text_input("Usuario")
        password = st.text_input("Contraseña", type="password")
        if st.form_submit_button("Entrar"):
            account = accounts.authenticate(conn, username, password)
            if account is None:
                st.error("Usuario o contraseña incorrectos.")
            else:
                st.session_state["account"], st.session_state["profile"] = account, account["profiles"][0]
                st.rerun()


PAGES = {
    "archer": [("Mi ficha", lambda a: page_ficha(a["archer_id"], own=True)), ("Registrar tirada", page_register), ("Mis tiradas", page_sessions), ("Subir competición", page_upload), ("Cronómetro", page_timer), ("Calendario", page_calendar), ("Avisos", page_notes), ("Mi acceso", page_access), ("Asistente del reglamento", page_rules)],
    "coach": [("Mis arqueros", page_coach), ("Asistente del reglamento", page_rules)],
    "judge": [("Clasificación", lambda a: page_classification()), ("Eliminatorias", lambda a: page_bracket()), ("Registro de la competición", lambda a: page_log()), ("Acta", lambda a: page_acta()), ("Asistente del reglamento", page_rules)],
    "admin": [("Administración", page_admin), ("Archivos subidos", page_uploads_admin), ("Duplicados", page_duplicates), ("Carga de PDF", page_pdf_load), ("Alias de club", page_club_aliases), ("Calendario", page_calendar_admin)],
}


def main():
    st.set_page_config(page_title="Archery Performance Analytics", layout="wide")
    account = st.session_state.get("account")
    if not account:
        login_screen()
        return
    with st.sidebar:
        st.write(f"**{account['username']}**")
        profiles = account["profiles"]
        profile = st.selectbox("Ver como", sorted(profiles, key=lambda p: accounts.PROFILE_LABELS[p]), format_func=lambda p: accounts.PROFILE_LABELS[p], key="profile") if len(profiles) > 1 else profiles[0]
        if st.button("Salir", key="logout"):
            st.session_state.clear()
            st.rerun()
    brand_bar(accounts.PROFILE_LABELS[profile])
    pages = PAGES[profile]
    # Menú lateral: en el móvil se pliega detrás del botón ≡ y deja la pantalla entera para el contenido
    with st.sidebar:
        names = [p[0] for p in pages]
        chosen = st.radio("Menú", names, key=f"menu-{profile}")
    dict(pages)[chosen](account)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    main()
