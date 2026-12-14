"""Acta de la competición en PDF, siguiendo el modelo de la liga (docs/referencias/Modelo_Informe_Acta_Liga_Aire_Libre_y_Sala.docx).

Recibe un diccionario con lo que rellena el juez y escribe un PDF A4 de cuatro páginas: datos y evaluación,
lista de comprobaciones, impresiones y amonestaciones, y sensaciones, firma, participación y jueces. No depende de Streamlit.
Los datos personales (nombres de jueces, licencias, sancionados) los pone quien genera el acta; no se guardan en el repositorio.
"""

import io
import logging

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import BaseDocTemplate, Frame, Image, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle

logger = logging.getLogger(__name__)

BLUE = colors.HexColor("#00b0f0")
RATINGS = ["1 = Escaso", "2 = Justo", "3 = Satisfactorio", "4 = Bueno", "5 = Excelente"]
EVALUATION = ["Parapetos", "Dianas", "Equipamiento deportivo en general", "Sistema de control de tiempo", "Walkie-talkies",
              "Espacio para jueces", "Catering", "Cooperación con el comité organizador"]
CHECKS = ["Seguridad en general", "Muro de seguridad", "Distancias", "Línea de dianas", "Línea de tiro", "Línea de espera",
          "Línea de 3 metros", "Línea de prensa", "Calles entre dianas", "Refuerzos para los parapetos", "Dianas (cantidad, calidad)",
          "Montaje de dianas", "Altura de los parapetos", "Ángulo de parapetos", "Fijación de los parapetos", "Posición de los números de diana",
          "Banderas (tamaño y altura)", "Mangas de viento (cantidad, tamaño y altura)", "Números de diana en la línea de tiro",
          "Puestos de tiro (marcados y medidas)", "Señales visuales y acústicas", "Sistema de megafonía (DOS)",
          "Sistema de control de tiempo (marca, eficacia)", "Sistema de control de tiempo de repuesto", "Parapetos de repuesto", "Dianas de repuesto",
          "Campo de prácticas (seguridad y capacidad)", "Publicidad (reflejos, obstrucciones)", "Números telefónicos de emergencia",
          "Lugar para la revisión de material", "Sistema de resultados utilizado", "Asientos y refugio para jueces y tanteadores",
          "Jueces y sistema de comunicación DOS", "Iluminación interior", "Plataformas, moqueta", "Jurado de apelación (quién, dónde)"]
NOTES = [("worked", "¿Qué funcionó bien?"), ("failed", "¿Qué no funcionó bien?"), ("suggestions", "Sugerencias para mejorar el evento"),
         ("gear", "Notas sobre la revisión de material"), ("practice", "Notas y evaluaciones de las prácticas"),
         ("rules", "¿Reglas o interpretaciones a revisar para mejorar los procedimientos de arbitraje?"),
         ("dq", "Descalificaciones: nombre del atleta y motivo"), ("judgeErrors", "Errores de los jueces: nombre, error y cómo se manejó"),
         ("captains", "Observaciones del presidente en la reunión de capitanes de equipo")]
WARNINGS = ["Aperturas altas o laterales", "Infracciones de vestimenta", "Infracciones de equipo", "Acreditaciones actualizadas", "Comportamientos antideportivos"]
INSTALLATIONS = {"sala": "Sala", "aire": "Aire libre", "campo": "Campo", "3d-bosque": "3D bosque", "3d-linea": "3D en línea", "3d-indoor": "3D indoor"}
JUDGE_ROLES = ["P.C.T. (presidente de la comisión de jueces)", "Director de tiro", "Vocal", "Juez", "Juez en prácticas"]
TERRAINS = {"futbol": "Campo de fútbol", "rugby": "Campo de rugby", "explanada": "Explanada sin obstáculos", "otro": "Otro"}
CHECK_STATES = {"ok": "Correcto", "mejorable": "A mejorar", "na": "No procede"}

BASE = ParagraphStyle("base", fontName="Helvetica", fontSize=9.5, leading=12)
BOLD = ParagraphStyle("bold", parent=BASE, fontName="Helvetica-Bold")
SMALL = ParagraphStyle("small", parent=BASE, fontSize=8, leading=10)
BAND = ParagraphStyle("band", parent=BASE, fontName="Helvetica-Bold", textColor=colors.white, alignment=1)
QUESTION = ParagraphStyle("q", parent=BOLD, spaceBefore=5, spaceAfter=1)


def _p(text, style=BASE):
    text = (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")
    return Paragraph(text or "&nbsp;", style)


def _band(title, width):
    table = Table([[Paragraph(title, BAND)]], colWidths=[width])
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), BLUE), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return table


def _grid(rows, widths, header=False):
    table = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.5, colors.black), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e9eef3")))
    table.setStyle(TableStyle(style))
    return table


def _box(on):
    return "[X]" if on else "[ ]"


def average_rating(acta):
    """Promedio de las valoraciones puestas (1 a 5); None si no hay ninguna."""
    scores = [int(v.get("score")) for v in (acta.get("rating") or {}).values() if str(v.get("score") or "").isdigit() and int(v["score"]) > 0]
    return sum(scores) / len(scores) if scores else None


def build_acta_pdf(acta, target, logo_png=None, signature_png=None):
    """Escribe el acta en `target` (ruta o buffer). `logo_png` y `signature_png` son los bytes de las imágenes que inserta quien genera el acta (sin escudo si falta). Devuelve el número de páginas.

    acta: info{name, place, install, terrain, start, end, president}, rating{i: {score, comment}}, checks{i: {state, note}},
    text{clave: texto}, warnings[{type, name, role, territory, comment}], appeal ('si'/'no'), adapted, field3d, other,
    schedule, judges[{name, role, licence, category}], sign{name, date}, participation[(categoría, hombres, mujeres)].
    """
    info = acta.get("info") or {}
    width = A4[0] - 2 * 18 * mm
    pages = {"n": 0}

    def decorate(canvas, doc):
        pages["n"] = doc.page
        canvas.saveState()
        top = A4[1] - 12 * mm
        if logo_png:
            canvas.drawImage(ImageReader(io.BytesIO(logo_png)), 18 * mm, top - 12 * mm, height=12 * mm, width=12 * mm, preserveAspectRatio=True, mask="auto")
        canvas.setFont("Helvetica-Bold", 12)
        canvas.drawCentredString(A4[0] / 2 + 6 * mm, top - 7 * mm, "Informe/Acta de competición Aire Libre y Sala")
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Página {doc.page}")
        canvas.restoreState()

    out = target if hasattr(target, "write") else str(target)
    doc = BaseDocTemplate(out, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=28 * mm, bottomMargin=16 * mm,
                          title="Informe/Acta de competición", author="")
    doc.addPageTemplates([PageTemplate(id="acta", frames=[Frame(18 * mm, 16 * mm, width, A4[1] - 44 * mm, id="f", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)], onPage=decorate)])
    story = []

    # Página 1: datos y evaluación
    inst = info.get("install") or ""
    terrain = f" ({TERRAINS.get(info.get('terrain'), '')})" if inst == "aire" and info.get("terrain") else ""
    three_d = f" ({INSTALLATIONS.get(inst, '')})" if inst.startswith("3d") else ""
    kind = _p(f"Sala {_box(inst == 'sala')} · Aire libre {_box(inst == 'aire')}{terrain}\nCampo {_box(inst == 'campo')} · 3D {_box(inst.startswith('3d'))}{three_d}")
    story += [_band("Datos de la competición", width), _grid([
        [_p("Nombre de la competición", BOLD), _p(info.get("name")), ""],
        [_p("Lugar de celebración", BOLD), _p(info.get("place")), kind],
        [_p("Fecha del evento", BOLD), _p(f"Día de inicio: {info.get('start') or ''}    Día de finalización: {info.get('end') or ''}"), ""],
        [_p("Presidente de la comisión de jueces", BOLD), _p(info.get("president")), ""]],
        [48 * mm, 74 * mm, width - 122 * mm]), Spacer(1, 5), _band("Evaluación", width)]
    ratings = acta.get("rating") or {}
    rows = [[""] + [_p(r, SMALL) for r in RATINGS]]
    for i, label in enumerate(EVALUATION):
        entry = ratings.get(str(i)) or ratings.get(i) or {}
        score = int(entry["score"]) if str(entry.get("score") or "").isdigit() else 0
        rows.append([_p(label, BOLD)] + [_box(score == n) for n in range(1, 6)])
        rows.append([_p("Comentarios", SMALL), _p(entry.get("comment"))] + [""] * 4)
    avg = average_rating(acta)
    rows.append([_p("Calificación general (promedio de las valoraciones)", BOLD), "" if avg is None else f"{avg:.1f}", "", "", "", ""])
    table = _grid(rows, [62 * mm] + [(width - 62 * mm) / 5] * 5, header=True)
    table.setStyle(TableStyle([("SPAN", (1, 2 * i + 2), (5, 2 * i + 2)) for i in range(len(EVALUATION))] + [("SPAN", (1, len(rows) - 1), (5, len(rows) - 1))]
                              + [("ALIGN", (1, 1), (-1, -1), "CENTER")]))
    story += [table, PageBreak()]

    # Página 2: comprobaciones
    checks = acta.get("checks") or {}
    rows = []
    for i, label in enumerate(CHECKS):
        entry = checks.get(str(i)) or checks.get(i) or {}
        state = CHECK_STATES.get(entry.get("state"), "")
        rows.append([_p(label, BOLD), _p(entry.get("note") or state)])
    story += [_band("Lista de comprobaciones", width), _grid(rows, [70 * mm, width - 70 * mm]), PageBreak()]

    # Página 3: impresiones y amonestaciones
    text = acta.get("text") or {}
    story.append(_band("Impresiones personales", width))
    for key, label in NOTES:
        story += [Paragraph(label.upper().replace("&", "&amp;"), QUESTION), _p(text.get(key))]
    story += [Spacer(1, 4), _band("Amonestaciones emitidas en el evento", width)]
    warnings = acta.get("warnings") or [{"type": t} for t in WARNINGS]
    rows = [[_p(h, BOLD) for h in ("Amonestación", "Nombre", "Cargo", "Territorial", "Comentarios")]]
    rows += [[_p(w.get("type")), _p(w.get("name")), _p(w.get("role")), _p(w.get("territory")), _p(w.get("comment"))] for w in warnings]
    story += [_grid(rows, [46 * mm, 32 * mm, 24 * mm, 24 * mm, width - 126 * mm], header=True)]
    appeal = acta.get("appeal")
    story += [Paragraph(f"¿SE HA RECURRIDO AL JURADO DE APELACIÓN?   SÍ {_box(appeal == 'si')}   NO {_box(appeal == 'no')}", QUESTION), PageBreak()]

    # Página 4: sensaciones, firma, participación y jueces
    story.append(_band("Sensaciones personales", width))
    for label, key in (("COMPETICIONES ARCO ADAPTADO", "adapted"), ("COMPETICIONES DE CAMPO Y 3D", "field3d"), ("OTROS COMENTARIOS / OBSERVACIONES ADICIONALES", "other")):
        story += [Paragraph(label, QUESTION), _p(acta.get(key))]
    story += [Spacer(1, 4), _p(acta.get("schedule")), Spacer(1, 4), _band("Verificación de la revisión", width)]
    sign = acta.get("sign") or {}
    sign_cell = [_p(f"Fdo: {sign.get('name') or ''}")]
    if signature_png:
        sign_cell.append(Image(io.BytesIO(signature_png), width=40 * mm, height=14 * mm, kind="proportional"))
    story += [_grid([[_p("Firma del presidente de la comisión de jueces", BOLD), sign_cell, _p("Fecha", BOLD), _p(sign.get("date"))]],
                    [50 * mm, width - 50 * mm - 40 * mm, 14 * mm, 26 * mm]), Spacer(1, 4), _band("Datos de participación de competición", width)]
    part = acta.get("participation") or []
    rows = [[_p(h, BOLD) for h in ("Categoría", "Hombres", "Mujeres", "Total")]] + [[_p(c.upper()), str(m), str(w), str(m + w)] for c, m, w in part]
    if part:
        rows.append([_p("TOTAL", BOLD), str(sum(m for _, m, _ in part)), str(sum(w for _, _, w in part)), str(sum(m + w for _, m, w in part))])
    story += [_grid(rows, [width - 60 * mm] + [20 * mm] * 3, header=True), Spacer(1, 4), _band("Relación de los jueces de la competición", width)]
    judges = acta.get("judges") or []
    rows = [[_p(h, BOLD) for h in ("Nombre y apellidos", "Cargo", "Número de licencia", "Categoría de juez")]]
    rows += [[_p(j.get("name")), _p(j.get("role")), _p(j.get("licence")), _p(j.get("category"))] for j in judges]
    story.append(_grid(rows, [52 * mm, 56 * mm, 30 * mm, width - 138 * mm], header=True))
    doc.build(story)
    logger.info("Acta generada: %d páginas", pages["n"])
    return pages["n"]
