"""Reporte PDF de un municipio (ReportLab): indicadores, predicción, emisiones y recomendaciones."""
import io
import re
from datetime import date

from reportlab.graphics.charts.barcharts import HorizontalBarChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

INDIGO = colors.HexColor("#1b64be")
GRIS = colors.HexColor("#64748b")
CLARO = colors.HexColor("#f4f6f9")
NIVEL = {"Bajo": colors.HexColor("#0aac23"), "Medio": colors.HexColor("#fbb315"), "Alto": colors.HexColor("#dc3c3d")}


def _txt(s):
    """Texto seguro para las fuentes base de PDF: quita emojis y cambia subíndices."""
    s = str(s).translate(str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789"))
    s = s.replace("²", "2").replace("³", "3").replace("µ", "u").replace("—", "-").replace("–", "-").replace("•", "·")
    s = s.encode("latin-1", "ignore").decode("latin-1")
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _markdown(md):
    """Convierte el Markdown sencillo de la IA en párrafos de ReportLab."""
    out = []
    for linea in str(md).splitlines():
        l = linea.strip()
        if not l:
            continue
        es_titulo = l.startswith("#")
        l = _txt(re.sub(r"^#+\s*", "", l))
        l = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", l)
        l = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<i>\1</i>", l)
        if es_titulo:
            out.append(("h", l))
        elif re.match(r"^([-*]|\d+[.)])\s+", l):
            out.append(("li", re.sub(r"^([-*]|\d+[.)])\s+", "", l)))
        else:
            out.append(("p", l))
    return out


def _barras(datos, titulo, ancho=16 * cm, color=INDIGO):
    """datos: lista de (etiqueta, valor en %)."""
    alto = 1.0 * cm * max(len(datos), 1) + 1.4 * cm
    d = Drawing(ancho, alto)
    d.add(String(0, alto - 12, _txt(titulo), fontName="Helvetica-Bold", fontSize=10, fillColor=colors.black))
    if not datos:
        return d
    ch = HorizontalBarChart()
    ch.x, ch.y = 4.6 * cm, 0.4 * cm
    ch.width, ch.height = ancho - 6.2 * cm, alto - 1.4 * cm
    ch.data = [[v for _, v in datos][::-1]]
    ch.categoryAxis.categoryNames = [_txt(e) for e, _ in datos][::-1]
    ch.categoryAxis.labels.fontSize = 8
    ch.categoryAxis.labels.fontName = "Helvetica"
    ch.valueAxis.labels.fontName = "Helvetica"
    ch.barLabels.fontName = "Helvetica"
    ch.valueAxis.valueMin = 0
    ch.valueAxis.valueMax = max(100, max(v for _, v in datos))
    ch.valueAxis.valueStep = 25
    ch.valueAxis.labels.fontSize = 7
    ch.valueAxis.labelTextFormat = "%d%%"
    ch.bars[0].fillColor = color
    ch.bars[0].strokeColor = None
    ch.barLabelFormat = "%.0f%%"
    ch.barLabels.fontSize = 7
    ch.barLabels.nudge = 12
    d.add(ch)
    return d


def generar_pdf(info):
    """info: diccionario armado por la página del municipio. Devuelve los bytes del PDF."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=1.8 * cm, bottomMargin=1.8 * cm,
                            title=_txt(f"Huella Química MX - {info['mun']}, {info['estado']}"),
                            author="Huella Química MX")
    base = getSampleStyleSheet()
    st = {
        "titulo": ParagraphStyle("t", parent=base["Title"], fontSize=20, leading=24, alignment=TA_LEFT,
                                 textColor=colors.HexColor("#111827"), spaceAfter=2),
        "sub": ParagraphStyle("s", parent=base["Normal"], fontSize=9.5, textColor=GRIS, spaceAfter=10),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontSize=13, textColor=INDIGO, spaceBefore=12,
                             spaceAfter=6),
        "h3": ParagraphStyle("h3", parent=base["Heading3"], fontSize=11, spaceBefore=8, spaceAfter=4),
        "p": ParagraphStyle("p", parent=base["Normal"], fontSize=10, leading=14),
        "li": ParagraphStyle("li", parent=base["Normal"], fontSize=10, leading=14, leftIndent=12,
                             bulletIndent=2),
        "nota": ParagraphStyle("n", parent=base["Normal"], fontSize=8, leading=11, textColor=GRIS),
    }

    E = []
    E.append(Paragraph("HUELLA QUÍMICA MX · REPORTE MUNICIPAL", ParagraphStyle(
        "k", parent=st["nota"], textColor=INDIGO, fontName="Helvetica-Bold")))
    E.append(Paragraph(_txt(f"{info['mun']}, {info['estado']}"), st["titulo"]))
    E.append(Paragraph(_txt(
        f"Inventario de emisiones {info['anio']} (SEMARNAT) · Población: {info['poblacion']} (Censo 2020) · "
        f"Superficie: {info['superficie']} · Generado el {date.today():%d/%m/%Y}"), st["sub"]))

    # Indicadores clave
    k = [["Indicador", "Valor", "Detalle"]] + [[_txt(a), _txt(b), _txt(c)] for a, b, c in info["indicadores"]]
    tabla = Table(k, colWidths=[6.2 * cm, 4 * cm, 6.8 * cm])
    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), INDIGO), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, CLARO]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LINEBELOW", (0, 0), (-1, -1), .25, colors.HexColor("#cbd5e1")),
    ]))
    E += [Paragraph("Indicadores clave", st["h2"]), tabla]

    # Predicción
    color_nivel = NIVEL.get(info["nivel"], INDIGO)
    E.append(Paragraph("Resultado de los modelos", st["h2"]))
    E.append(Paragraph(_txt(
        f"Riesgo por partículas finas (PM2.5): <b>{info['nivel']}</b> ({info['p_nivel']:.0%} de probabilidad). "
        f"Fuente principal estimada: <b>{info['fuente']}</b> ({info['p_fuente']:.0%}). "
        f"Modelo de riesgo: {info['acc_riesgo']:.1%} de aciertos en prueba; validación cruzada "
        f"{info['cv_riesgo']:.1%}.").replace("&lt;b&gt;", "<b>").replace("&lt;/b&gt;", "</b>"),
        ParagraphStyle("pred", parent=st["p"], borderColor=color_nivel, borderWidth=1, borderPadding=8,
                       backColor=colors.HexColor("#f8fafc"), spaceBefore=4, spaceAfter=10)))
    if info.get("escenario"):
        E.append(Paragraph(_txt(f"Nota: {info['escenario']}."), st["nota"]))

    E.append(KeepTogether([
        Paragraph("Origen de las emisiones", st["h2"]),
        _barras(info["reparto_pm"], "Partículas finas PM2.5 por tipo de fuente", color=colors.HexColor("#257de0")),
    ]))
    E += [Spacer(1, 6), _barras(info["reparto"], "Todas las emisiones (toneladas) por tipo de fuente")]

    # Emisiones por contaminante
    em = [["Contaminante", "Municipio (t/año)", "Promedio del estado (t/año)", "Veces el promedio"]]
    for c, v, p in info["emisiones"]:
        em.append([_txt(c), f"{v:,.1f}", f"{p:,.1f}", f"{v / p:,.1f}x" if p else "-"])
    t2 = Table(em, colWidths=[4 * cm, 4.2 * cm, 4.8 * cm, 4 * cm])
    t2.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, CLARO]),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    E += [Paragraph(f"Emisiones por contaminante ({info['anio']})", st["h2"]), t2]

    if info.get("recomendaciones"):
        E.append(Paragraph(_txt(f"Recomendaciones (dirigidas a: {info['publico']})"), st["h2"]))
        for tipo, texto in _markdown(info["recomendaciones"]):
            if tipo == "h":
                E.append(Paragraph(texto, st["h3"]))
            elif tipo == "li":
                E.append(Paragraph(texto, st["li"], bulletText="•"))
            else:
                E.append(Paragraph(texto, st["p"]))
        E.append(Paragraph(_txt(f"Generado con IA ({info.get('modelo_ia', 'Groq')}). Debe revisarse antes de "
                                "utilizarse en una decisión."), st["nota"]))

    E.append(Spacer(1, 14))
    E.append(Paragraph(_txt(
        "Fuentes: SEMARNAT, Inventario de emisiones de contaminantes atmosféricos por municipio y fuente, "
        f"{info['anio']} (datos.gob.mx, CC BY 4.0). INEGI, Censo de Población y Vivienda 2020 y Marco "
        "Geoestadístico. Las cifras son toneladas emitidas al año, no concentraciones en el aire. El nivel de "
        "riesgo compara al municipio con el resto del país (terciles nacionales)."), st["nota"]))

    def pie(canvas, doc_):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(GRIS)
        pie_txt = "Huella Química MX · Proyecto Final ISOF CLASS" + (f" · {info['autores']}" if info.get("autores") else "")
        canvas.drawString(2 * cm, 1.1 * cm, pie_txt.encode("latin-1", "ignore").decode("latin-1"))
        canvas.drawRightString(letter[0] - 2 * cm, 1.1 * cm, f"Página {doc_.page}")
        canvas.restoreState()

    doc.build(E, onFirstPage=pie, onLaterPages=pie)
    return buf.getvalue()
