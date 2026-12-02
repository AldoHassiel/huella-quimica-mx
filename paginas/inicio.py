"""Inicio: búsqueda de municipio, panorama nacional y mapa."""
import streamlit as st

import core as C
import pdfs
from features import ANIO, ETIQUETA_CORTA, FUENTE_DATOS

df, TOT, paq, MET = C.datos()

st.markdown(
    f"""<div class="hero"><div class="kicker">Inventario nacional de emisiones {ANIO}</div>
<h1>Emisiones contaminantes por municipio en México</h1>
<p>Consulte cuánto PM2.5 emite cada uno de los {len(TOT):,} municipios del país, de qué fuentes proviene y qué
medidas podrían reducirlo. La plataforma integra datos oficiales de {FUENTE_DATOS['institucion']} e INEGI con
modelos de aprendizaje automático.</p></div>""",
    unsafe_allow_html=True,
)
_, caja_pdf = st.columns([5, 1])

st.write("")
with st.container(border=True):
    b1, b2 = st.columns([4, 1], vertical_alignment="bottom")
    eleccion = b1.selectbox("Buscar un municipio", list(TOT.index), index=None, format_func=C.etiqueta,
                            placeholder="Escriba el nombre del municipio…")
    if b2.button("Consultar", type="primary", width="stretch", disabled=eleccion is None):
        st.session_state["sel"] = eleccion
        st.switch_page("paginas/municipio.py")

pm_total = df["PM_2_5"].sum()
pm_fuente = df.groupby("Tipo_de_Fuente")["PM_2_5"].sum().sort_values(ascending=False)
top = TOT["PM_2_5"].idxmax()
top_hab = TOT["pm25_kg_hab"].idxmax()
C.tarjetas([
    ("PM2.5 emitido en el país", f"{pm_total / 1000:,.0f} mil t", f"Toneladas en {ANIO}", "neutro"),
    ("Principal origen del PM2.5", C.MINI[pm_fuente.index[0]],
     f"{pm_fuente.iloc[0] / pm_total:.0%} del total nacional", "neutro"),
    ("Mayor emisión total", top[1], f"{top[0]}, {C.fmt_t(TOT.loc[top, 'PM_2_5'])}", "neutro"),
    ("Mayor emisión por habitante", top_hab[1], f"{top_hab[0]}, {TOT.loc[top_hab, 'pm25_kg_hab']:,.0f} kg por persona",
     "neutro"),
    ("Población cubierta", C.fmt_pob(TOT["poblacion_2020"].sum()), "Censo de Población y Vivienda 2020", "neutro"),
])

# ──────────────────────────── Mapa ────────────────────────────
st.subheader("Mapa municipal")
OPC = {
    "Nivel de riesgo por PM2.5 (toneladas)": ("nivel", None),
    "Nivel de PM2.5 por habitante": ("nivel_hab", None),
    "PM2.5 total (t/año)": ("PM_2_5", "t/año"),
    "PM2.5 por habitante (kg/año)": ("pm25_kg_hab", "kg/hab"),
    "PM2.5 por km² (t/año)": ("pm25_t_km2", "t/km²"),
    "Origen principal del PM2.5": ("origen_pm25", None),
    "Fuente con más emisiones (todos los contaminantes)": ("fuente_principal", None),
}
c1, c2 = st.columns([2, 1])
indicador = c1.selectbox("Indicador", list(OPC), index=0)
zona = c2.selectbox("Zona", ["Todo el país"] + sorted(TOT.index.get_level_values(0).unique()), index=0)

col, unidad = OPC[indicador]
t = TOT.reset_index()
if zona != "Todo el país":
    t = t[t["Entidad_federativa"] == zona]
t["Lugar"] = t["Municipio"] + ", " + t["Entidad_federativa"]
t["PM2.5 (t/año)"] = t["PM_2_5"].round(1)
t["kg/hab"] = t["pm25_kg_hab"].round(1)
t["Nivel"] = t["nivel"]
geo = C.cargar_geojson() if zona == "Todo el país" else C.geojson_de(C.cargar_geojson(), t["cvegeo"].dropna())
centro, zoom = (None, None) if zona == "Todo el país" else C.centro_estado(TOT, zona)

if col in ("nivel", "nivel_hab"):
    t[col] = t[col].fillna("Sin dato")
    discreto = {n: C.COLOR_NIVEL[n] for n in ["Alto", "Medio", "Bajo"]} | {"Sin dato": C.GRIS}
    C.mapa(t, col, geo, ["PM2.5 (t/año)", "kg/hab"], indicador, discreto=discreto, centro=centro, zoom=zoom,
           key="mapa_inicio")
elif col in ("origen_pm25", "fuente_principal"):
    t[col] = t[col].map(ETIQUETA_CORTA).fillna("Sin dato")
    discreto = {ETIQUETA_CORTA[f]: c for f, c in C.COLORES.items()} | {"Sin dato": C.GRIS}
    C.mapa(t, col, geo, ["PM2.5 (t/año)", "Nivel"], indicador, discreto=discreto, centro=centro, zoom=zoom,
           key="mapa_inicio")
else:
    C.mapa(t, col, geo, ["PM2.5 (t/año)", "kg/hab", "Nivel"], indicador + ", escala logarítmica", log=True,
           centro=centro, zoom=zoom, key="mapa_inicio", unidad=unidad)

st.caption("Coloque el cursor sobre un municipio para ver sus datos. Los niveles dividen a los municipios del país en "
           "tres grupos del mismo tamaño. El indicador por habitante usa la población de 2020: las grandes ciudades "
           "descienden y ascienden municipios pequeños con actividad industrial o con fuentes de área, como la quema "
           "de leña o agrícola.")

# ──────────────────────────── Herramientas ────────────────────────────
st.subheader("Herramientas")
HERR = [
    ("Consulta por municipio", "Diagnóstico, estimación del modelo, simulador de políticas, recomendaciones y "
     "reporte en PDF.", "municipio", "Abrir consulta"),
    ("Comparación", "Hasta cuatro municipios lado a lado, con totales, valores por habitante y origen del PM2.5.",
     "comparar", "Comparar municipios"),
    ("Clasificación", "Municipios ordenados por cualquier contaminante, por habitante o por km², con descarga.",
     "ranking", "Ver clasificación"),
    ("Metodología", "Fuentes de datos, indicadores, desempeño de los modelos y limitaciones.",
     "metodologia", "Leer metodología"),
]
st.markdown('<div class="herr">' + "".join(
    f'<div class="item"><b>{t}</b><p>{x}</p><a href="{u}" target="_self">{e} →</a></div>' for t, x, u, e in HERR)
    + "</div>", unsafe_allow_html=True)

# ──────────────────────────── Exportar PDF ────────────────────────────
if col in ("nivel", "nivel_hab", "origen_pm25", "fuente_principal"):
    colores_pdf = dict(zip(t["cvegeo"], t[col].map(discreto)))
    ley_pdf = [(k, v) for k, v in discreto.items() if (t[col] == k).any()]
else:
    serie_col, ley_pdf = pdfs.clases_continuas(t[col], C.AZULES[1:], fmt="{:,.2f}" if col == "pm25_t_km2" else "{:,.1f}")
    colores_pdf = dict(zip(t["cvegeo"], serie_col))
colores_pdf = {k: v for k, v in colores_pdf.items() if isinstance(k, str) and isinstance(v, str)}
top_t = TOT.sort_values("PM_2_5", ascending=False).head(15)
top_h = TOT.sort_values("pm25_kg_hab", ascending=False).head(15)
ctx_pdf = {
    "proyecto": C.PROYECTO, "fuentes": C.FUENTES_PDF,
    "subtitulo": f"Inventario de emisiones {ANIO} (SEMARNAT) y población 2020 (INEGI) · {len(TOT):,} municipios",
    "kpis": [("PM2.5 emitido", f"{pm_total / 1000:,.0f} mil t", f"Toneladas en {ANIO}"),
             ("Principal origen", C.MINI[pm_fuente.index[0]], f"{pm_fuente.iloc[0] / pm_total:.0%} del total"),
             ("Mayor emisión total", top[1], top[0]),
             ("Mayor por habitante", top_hab[1], top_hab[0]),
             ("Población cubierta", C.fmt_pob(TOT["poblacion_2020"].sum()), "Censo 2020")],
    "indicador": indicador, "zona": zona, "geojson": geo, "colores": colores_pdf, "leyenda": ley_pdf,
    "nota": "Los niveles dividen a los municipios del país en tres grupos del mismo tamaño; las escalas continuas, "
            "en cinco grupos del mismo tamaño.",
    "reparto": [(C.MINI[f], v / pm_total * 100) for f, v in pm_fuente.items() if v > 0],
    "top_total": [[str(i + 1), m, e, f"{r.PM_2_5:,.1f}", f"{r.pm25_kg_hab:,.1f}"]
                  for i, ((e, m), r) in enumerate(top_t.iterrows())],
    "top_hab": [[str(i + 1), m, e, f"{r.pm25_kg_hab:,.1f}", f"{r.poblacion_2020:,.0f}"]
                for i, ((e, m), r) in enumerate(top_h.iterrows())],
}
with caja_pdf:
    C.boton_pdf(lambda: pdfs.pdf_inicio(ctx_pdf), f"huella_quimica_inicio_{ANIO}.pdf", key="pdf_inicio")

C.pie_de_pagina()
