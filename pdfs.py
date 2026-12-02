"""Exportación a PDF de cada sección de la plataforma (ReportLab, sin dependencias externas).

Todas las funciones devuelven los bytes del PDF. Se llaman desde los botones «Exportar PDF» de cada página;
Streamlit las ejecuta solo cuando se pulsa el botón.
"""
import io
import math
from datetime import date

import pandas as pd
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Flowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from reporte import _barras, _markdown, _txt

AZUL = colors.HexColor("#1b64be")
OSCURO = colors.HexColor("#16263d")
GRIS = colors.HexColor("#64748b")
CLARO = colors.HexColor("#f4f6f9")
LINEA = colors.HexColor("#d5dbe3")
ANCHO = letter[0] - 4 * cm

_base = getSampleStyleSheet()
E = {
    "kicker": ParagraphStyle("k", parent=_base["Normal"], fontSize=8, textColor=AZUL, fontName="Helvetica-Bold"),
    "titulo": ParagraphStyle("t", parent=_base["Title"], fontSize=20, leading=24, alignment=TA_LEFT,
                             textColor=colors.HexColor("#111827"), spaceAfter=2),
    "sub": ParagraphStyle("s", parent=_base["Normal"], fontSize=9.5, leading=13, textColor=GRIS, spaceAfter=10),
    "h2": ParagraphStyle("h2", parent=_base["Heading2"], fontSize=13, textColor=AZUL, spaceBefore=12, spaceAfter=6,
                         keepWithNext=1),
    "h3": ParagraphStyle("h3", parent=_base["Heading3"], fontSize=11, spaceBefore=8, spaceAfter=4),
    "p": ParagraphStyle("p", parent=_base["Normal"], fontSize=9.5, leading=13.5, spaceAfter=4),
    "li": ParagraphStyle("li", parent=_base["Normal"], fontSize=9.5, leading=13.5, leftIndent=12, bulletIndent=2),
    "celda": ParagraphStyle("c", parent=_base["Normal"], fontSize=8, leading=10),
    "celda_b": ParagraphStyle("cb", parent=_base["Normal"], fontSize=8, leading=10, fontName="Helvetica-Bold",
                              textColor=colors.white),
    "celda_r": ParagraphStyle("cr", parent=_base["Normal"], fontSize=8, leading=10, alignment=TA_RIGHT),
    "celda_br": ParagraphStyle("cbr", parent=_base["Normal"], fontSize=8, leading=10, fontName="Helvetica-Bold",
                               textColor=colors.white, alignment=TA_RIGHT),
    "nota": ParagraphStyle("n", parent=_base["Normal"], fontSize=7.5, leading=10, textColor=GRIS),
}


def P(texto, estilo="p"):
    t = _txt(texto).replace("&lt;b&gt;", "<b>").replace("&lt;/b&gt;", "</b>")
    return Paragraph(t, E[estilo])


# ──────────────────────────── Documento base ────────────────────────────
def documento(seccion, titulo, subtitulo, contenido, proyecto, fuentes):
    """Arma el PDF con encabezado, pie de página y numeración. `contenido` es una lista de flowables."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
                            bottomMargin=1.9 * cm, title=_txt(f"{proyecto['nombre']} - {titulo}"),
                            author=_txt(", ".join(proyecto.get("integrantes") or [proyecto["nombre"]])))
    historia = [P(f"{proyecto['nombre'].upper()} · {seccion.upper()}", "kicker"), P(titulo, "titulo"),
                P(f"{subtitulo} · Generado el {date.today():%d/%m/%Y}", "sub")]
    historia += contenido
    historia += [Spacer(1, 14), P(fuentes, "nota")]

    autores = _txt(" y ".join(proyecto.get("integrantes") or []))

    def pie(canvas, doc_):
        canvas.saveState()
        canvas.setStrokeColor(LINEA)
        canvas.line(2 * cm, 1.45 * cm, letter[0] - 2 * cm, 1.45 * cm)
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(GRIS)
        izq = f"{proyecto['nombre']} · {proyecto['curso']}" + (f" · {autores}" if autores else "")
        canvas.drawString(2 * cm, 1.05 * cm, _txt(izq).replace("&amp;", "&"))
        canvas.drawRightString(letter[0] - 2 * cm, 1.05 * cm, f"Página {doc_.page}")
        canvas.restoreState()

    doc.build(historia, onFirstPage=pie, onLaterPages=pie)
    return buf.getvalue()


def tabla(filas, anchos, encabezado=True, num_desde=None, color=OSCURO):
    """filas: lista de listas de texto. Las columnas desde `num_desde` se alinean a la derecha."""
    datos = []
    for i, fila in enumerate(filas):
        estilo = "celda_b" if encabezado and i == 0 else "celda"
        datos.append([Paragraph(_txt(c), E[estilo + ("r" if estilo == "celda_b" else "_r")]
                                if num_desde is not None and j >= num_desde else E[estilo])
                      for j, c in enumerate(fila)])
    t = Table(datos, colWidths=anchos, repeatRows=1 if encabezado else 0)
    st = [("FONTSIZE", (0, 0), (-1, -1), 8), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
          ("LINEBELOW", (0, 0), (-1, -1), .25, LINEA),
          ("ROWBACKGROUNDS", (0, 1 if encabezado else 0), (-1, -1), [colors.white, CLARO])]
    if encabezado:
        st.append(("BACKGROUND", (0, 0), (-1, 0), color))
    if num_desde is not None:
        st.append(("ALIGN", (num_desde, 0), (-1, -1), "RIGHT"))
    t.setStyle(TableStyle(st))
    return t


def indicadores(items):
    """Tarjetas de indicadores en una fila: lista de (etiqueta, valor, detalle)."""
    n = len(items)
    celdas = [[Paragraph(_txt(e).upper(), ParagraphStyle("ke", parent=E["nota"], fontSize=6.5, leading=8)),
               Paragraph(f"<b>{_txt(v)}</b>", ParagraphStyle("kv", parent=E["p"], fontSize=12, leading=15,
                                                             spaceAfter=0)),
               Paragraph(_txt(d), ParagraphStyle("kd", parent=E["nota"], fontSize=7, leading=9))]
              for e, v, d in items]
    t = Table([celdas], colWidths=[ANCHO / n] * n)
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), .4, LINEA), ("INNERGRID", (0, 0), (-1, -1), .4, LINEA),
                           ("BACKGROUND", (0, 0), (-1, -1), CLARO), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return t


class Mapa(Flowable):
    """Mapa coroplético vectorial. colores: dict cvegeo → color hex."""

    def __init__(self, geojson, colores, ancho, alto, resaltar=None):
        super().__init__()
        self.geo, self.colores, self.width, self.height, self.resaltar = geojson, colores, ancho, alto, resaltar

    def draw(self):
        feats = [f for f in self.geo["features"] if f["properties"]["cvegeo"] in self.colores]
        if not feats:
            return
        xs, ys = [], []
        for f in feats:
            for pol in f["geometry"]["coordinates"]:
                for x, y in pol[0]:
                    xs.append(x)
                    ys.append(y)
        lat0 = math.cos(math.radians((min(ys) + max(ys)) / 2))
        x0, x1, y0, y1 = min(xs) * lat0, max(xs) * lat0, min(ys), max(ys)
        esc = min(self.width / (x1 - x0), self.height / (y1 - y0))
        dx = (self.width - (x1 - x0) * esc) / 2
        dy = (self.height - (y1 - y0) * esc) / 2
        c = self.canv
        c.setLineWidth(0.12)
        c.setStrokeColor(colors.white)
        for f in feats:
            cve = f["properties"]["cvegeo"]
            c.setFillColor(colors.HexColor(self.colores[cve]))
            for pol in f["geometry"]["coordinates"]:
                anillo = pol[0]
                path = c.beginPath()
                for i, (x, y) in enumerate(anillo):
                    px, py = dx + (x * lat0 - x0) * esc, dy + (y - y0) * esc
                    path.moveTo(px, py) if i == 0 else path.lineTo(px, py)
                path.close()
                c.drawPath(path, stroke=1, fill=1)
        if self.resaltar:
            c.setLineWidth(1.2)
            c.setStrokeColor(colors.HexColor("#111827"))
            for f in feats:
                if f["properties"]["cvegeo"] == self.resaltar:
                    for pol in f["geometry"]["coordinates"]:
                        path = c.beginPath()
                        for i, (x, y) in enumerate(pol[0]):
                            px, py = dx + (x * lat0 - x0) * esc, dy + (y - y0) * esc
                            path.moveTo(px, py) if i == 0 else path.lineTo(px, py)
                        path.close()
                        c.drawPath(path, stroke=1, fill=0)


def leyenda(items, ancho=ANCHO):
    """items: lista de (texto, color hex)."""
    d = Drawing(ancho, 14)
    x = 0
    for texto, col in items:
        d.add(Rect(x, 3, 8, 8, fillColor=colors.HexColor(col), strokeColor=None))
        etiqueta = _txt(texto).replace("&amp;", "&")
        d.add(String(x + 11, 4, etiqueta, fontName="Helvetica", fontSize=7.5, fillColor=colors.HexColor("#334155")))
        x += 18 + len(etiqueta) * 3.9
    return d


# ──────────────────────────── Secciones ────────────────────────────
def pdf_inicio(ctx):
    """ctx: kpis, indicador, zona, geojson, colores, leyenda, reparto (lista %), top_total, top_hab, nota."""
    c = [indicadores(ctx["kpis"]), Spacer(1, 10),
         P(f"Mapa municipal: {ctx['indicador']}" + ("" if ctx["zona"] == "Todo el país" else f" ({ctx['zona']})"),
           "h2"),
         Mapa(ctx["geojson"], ctx["colores"], ANCHO, 9.5 * cm), Spacer(1, 4), leyenda(ctx["leyenda"]),
         P(ctx["nota"], "nota"),
         KeepTogether([P("Origen del PM2.5 en el país", "h2"),
                       _barras(ctx["reparto"], "Porcentaje del PM2.5 nacional por tipo de fuente")])]
    filas = [["Posición", "Municipio", "Entidad", "PM2.5 (t/año)", "kg por habitante"]] + ctx["top_total"]
    c += [P("Municipios con mayor emisión de PM2.5", "h2"),
          tabla(filas, [1.6 * cm, 5.4 * cm, 4.2 * cm, 3 * cm, 3 * cm], num_desde=3)]
    filas = [["Posición", "Municipio", "Entidad", "kg por habitante", "Población 2020"]] + ctx["top_hab"]
    c += [P("Municipios con mayor emisión de PM2.5 por habitante", "h2"),
          tabla(filas, [1.6 * cm, 5.4 * cm, 4.2 * cm, 3 * cm, 3 * cm], num_desde=3)]
    return documento("Inicio", "Emisiones contaminantes por municipio en México", ctx["subtitulo"], c,
                     ctx["proyecto"], ctx["fuentes"])


def pdf_recomendaciones(ctx):
    """ctx: mun, estado, publico, texto, modelo, escenario, resumen (lista de (etiqueta, valor, detalle))."""
    c = [indicadores(ctx["resumen"]), Spacer(1, 6),
         P(f"Escenario evaluado: {ctx['escenario']}. Dirigidas a: {ctx['publico']}.", "nota")]
    for tipo, texto in _markdown(ctx["texto"]):
        if tipo == "h":
            c.append(Paragraph(texto, E["h3"]))
        elif tipo == "li":
            c.append(Paragraph(texto, E["li"], bulletText="•"))
        else:
            c.append(Paragraph(texto, E["p"]))
    c.append(Spacer(1, 6))
    c.append(P(f"Texto generado automáticamente con el modelo {ctx['modelo']} (Groq). Debe revisarse antes de "
               "utilizarse en una decisión.", "nota"))
    return documento("Recomendaciones", f"Recomendaciones para {ctx['mun']}, {ctx['estado']}", ctx["subtitulo"],
                     c, ctx["proyecto"], ctx["fuentes"])


def pdf_comparacion(ctx):
    """ctx: lugares, filas (indicador + un valor por lugar), origen (filas fuente × lugar en %), emisiones."""
    n = len(ctx["lugares"])
    ancho_ind = 4.6 * cm
    resto = (ANCHO - ancho_ind) / n
    c = [P("Indicadores", "h2"),
         tabla([["Indicador"] + ctx["lugares"]] + ctx["filas"], [ancho_ind] + [resto] * n, num_desde=1),
         P("Origen del PM2.5 por tipo de fuente (%)", "h2"),
         tabla([["Fuente"] + ctx["lugares"]] + ctx["origen"], [ancho_ind] + [resto] * n, num_desde=1),
         P("Emisiones por contaminante (t/año)", "h2"),
         tabla([["Contaminante"] + ctx["lugares"]] + ctx["emisiones"], [ancho_ind] + [resto] * n, num_desde=1)]
    return documento("Comparación", "Comparación entre municipios", ctx["subtitulo"], c, ctx["proyecto"],
                     ctx["fuentes"])


def pdf_clasificacion(ctx):
    """ctx: metrica, zona, encabezado, filas, anchos, total."""
    c = [P(f"Ordenado por: {ctx['metrica']}. Zona: {ctx['zona']}. Se muestran {len(ctx['filas']):,} de "
           f"{ctx['total']:,} municipios.", "p"), Spacer(1, 4),
         tabla([ctx["encabezado"]] + ctx["filas"], ctx["anchos"], num_desde=3)]
    return documento("Clasificación", "Clasificación de municipios", ctx["subtitulo"], c, ctx["proyecto"],
                     ctx["fuentes"])


def pdf_metodologia(ctx):
    """ctx: secciones (lista de (titulo, [párrafos o ('tabla', filas, anchos)]))."""
    c = []
    for titulo, bloques in ctx["secciones"]:
        c.append(P(titulo, "h2"))
        for b in bloques:
            if isinstance(b, tuple) and b[0] == "tabla":
                c.append(tabla(b[1], b[2], num_desde=b[3] if len(b) > 3 else None))
                c.append(Spacer(1, 4))
            elif isinstance(b, str) and b.startswith("- "):
                c.append(Paragraph(_txt(b[2:]).replace("&lt;b&gt;", "<b>").replace("&lt;/b&gt;", "</b>"),
                                   E["li"], bulletText="•"))
            else:
                c.append(P(b))
    return documento("Metodología", "Metodología", ctx["subtitulo"], c, ctx["proyecto"], ctx["fuentes"])


def pdf_acerca(ctx):
    c = [P(ctx["descripcion"]), Spacer(1, 6),
         tabla([[a, b] for a, b in ctx["datos"]], [4.5 * cm, ANCHO - 4.5 * cm], encabezado=False),
         P("Créditos de datos", "h2")] + [Paragraph(_txt(x), E["li"], bulletText="•") for x in ctx["creditos"]]
    return documento("Acerca del proyecto", "Acerca del proyecto", ctx["subtitulo"], c, ctx["proyecto"],
                     ctx["fuentes"])


def clases_continuas(serie, paleta, n=5, fmt="{:,.1f}"):
    """Agrupa una serie numérica en n clases por cuantiles. Devuelve (color por índice, leyenda)."""
    s = serie.dropna()
    cortes = sorted(set(s.quantile([i / n for i in range(n + 1)]).tolist()))
    etiquetas = list(range(len(cortes) - 1))
    clase = pd.cut(serie, cortes, labels=etiquetas, include_lowest=True)
    pal = [paleta[round(i * (len(paleta) - 1) / max(len(etiquetas) - 1, 1))] for i in etiquetas]
    color = clase.map(lambda k: pal[int(k)] if pd.notna(k) else "#cbd2da")
    ley = [(f"{fmt.format(cortes[i])} – {fmt.format(cortes[i + 1])}", pal[i]) for i in etiquetas]
    return color, ley
