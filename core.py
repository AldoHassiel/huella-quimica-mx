"""Piezas compartidas por todas las páginas: datos, modelos, predicción, estilos y componentes."""
import json
import math
from html import escape
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from features import (
    CONTAMINANTES, ETIQUETA_CORTA, FUENTE_DATOS, GASES, NIVELES,
    cargar_datos, construir_features, tabla_municipios,
)

BASE = Path(__file__).parent
DATA = BASE / "data"
ASSETS = BASE / "assets"

# ──────────────────────────── Datos del proyecto (llénalos) ────────────────────────────
PROYECTO = {
    "nombre": "Huella Química MX",
    "lema": "Diagnóstico de emisiones contaminantes por municipio con datos abiertos y aprendizaje automático.",
    "curso": "Proyecto Final ISOF CLASS",
    "docente": "Dra. Aiblis Susej Herrera Palafox",
    "integrantes": ["Jesús David Valenzuela Arredondo", "Aldo Hassiel Acosta Espinoza"],
    "contacto": "",               # correo del equipo
    "repositorio": "",            # URL de GitHub
    "version": "2.0",
}

INEGI = {
    "estadistica": "INEGI, Censo de Población y Vivienda 2020",
    "vectorial": "INEGI, Marco Geoestadístico (diciembre de 2025)",
    "url": "https://www.inegi.org.mx/servicios/catalogounico/",
}

MUN_DEFAULT = ("Sinaloa", "Ahome")

# Paleta categórica validada para daltonismo (orden fijo; cada fuente conserva su color en toda la app).
COLORES = {
    "Fuentes de área": "#257de0",
    "Fuentes fijas": "#f47230",
    "Fuentes móviles carreteros": "#00b894",
    "Fuentes móviles que no circulan por carretera": "#f2a600",
    "Fuentes naturales": "#6a4ce2",
}
COLORES_CORTOS = {ETIQUETA_CORTA[k]: v for k, v in COLORES.items()}
MINI = {
    "Fuentes fijas": "Industria",
    "Fuentes de área": "Área",
    "Fuentes móviles carreteros": "Vehículos",
    "Fuentes móviles que no circulan por carretera": "Maquinaria",
    "Fuentes naturales": "Naturales",
}
TONO_NIVEL = {"Bajo": "bueno", "Medio": "medio", "Alto": "malo"}
# Colores de estado: siempre acompañados de la palabra (Bajo, Medio, Alto), nunca solos.
COLOR_NIVEL = {"Bajo": "#0aac23", "Medio": "#fbb315", "Alto": "#dc3c3d"}
AZULES = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
GRIS = "#9aa3ad"
CORTO = {"SO_2": "SO₂", "CO": "CO", "NOx": "NOx", "COV": "COV", "PM_010": "PM10", "PM_2_5": "PM2.5", "NH_3": "NH₃"}
SIMPLE = {"SO_2": "SO2", "CO": "CO", "NOx": "NOx", "COV": "COV", "PM_010": "PM10", "PM_2_5": "PM2.5", "NH_3": "NH3"}


# ──────────────────────────── Carga ────────────────────────────
@st.cache_data
def cargar():
    """Devuelve (filas por fuente, una fila por municipio con indicadores y datos de INEGI)."""
    df = cargar_datos(DATA / "emisiones_municipio.csv")
    tot = tabla_municipios(df)
    tot["TOTAL"] = tot[CONTAMINANTES].sum(axis=1)

    pm = df.pivot_table(index=["Entidad_federativa", "Municipio"], columns="Tipo_de_Fuente",
                        values="PM_2_5", aggfunc="sum", fill_value=0)
    tot["origen_pm25"] = pm.idxmax(axis=1).where(pm.sum(axis=1) > 0)

    inegi = pd.read_csv(DATA / "municipios_inegi.csv", dtype={"cvegeo": str}).set_index(
        ["Entidad_federativa", "Municipio"])
    tot = tot.join(inegi[["cvegeo", "poblacion_2020", "superficie_km2", "lon", "lat"]])
    pob = tot["poblacion_2020"].where(tot["poblacion_2020"] > 0)
    area = tot["superficie_km2"].where(tot["superficie_km2"] > 0)
    tot["pm25_kg_hab"] = tot["PM_2_5"] * 1000 / pob
    tot["pm25_t_km2"] = tot["PM_2_5"] / area

    paq = cargar_modelos()
    tot["nivel"] = pd.cut(tot["PM_2_5"], [-np.inf, paq["cortes_pm25"][1], paq["cortes_pm25"][2], np.inf],
                          labels=NIVELES).astype(str)
    tot["nivel_hab"] = pd.qcut(tot["pm25_kg_hab"], 3, labels=NIVELES).astype(str).replace("nan", np.nan)
    tot["rank_pm25"] = tot["PM_2_5"].rank(ascending=False, method="min").astype(int)
    tot["rank_hab"] = tot["pm25_kg_hab"].rank(ascending=False, method="min")
    return df, tot


@st.cache_resource
def cargar_modelos():
    return joblib.load(BASE / "model" / "modelo.pkl")


@st.cache_data
def cargar_metricas():
    return json.loads((BASE / "model" / "metricas.json").read_text(encoding="utf-8"))


@st.cache_data
def cargar_geojson():
    return json.loads((DATA / "municipios.geojson").read_text(encoding="utf-8"))


@st.cache_data
def cortes_por_habitante():
    _, tot = cargar()
    return tot["pm25_kg_hab"].quantile([1 / 3, 2 / 3]).tolist()


def datos():
    df, tot = cargar()
    return df, tot, cargar_modelos(), cargar_metricas()


# ──────────────────────────── Formato ────────────────────────────
def fmt_t(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "—"
    if v >= 1_000_000:
        return f"{v/1_000_000:,.1f} M t"
    return f"{v:,.0f} t" if v >= 10 else f"{v:,.2f} t"


def fmt_num(v, dec=0):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "—"
    return f"{v:,.{dec}f}"


def fmt_pob(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "—"
    return f"{v/1_000_000:,.2f} M hab." if v >= 1_000_000 else f"{v:,.0f} hab."


def tema_oscuro():
    try:
        return st.context.theme.type == "dark"
    except Exception:  # noqa: BLE001 — versiones sin st.context.theme
        return False


def plot(fig, h=360, key=None):
    fig.update_layout(height=h, margin=dict(l=8, r=8, t=48, b=8), font=dict(family="Inter, sans-serif", size=12),
                      title=dict(font=dict(size=14), x=0, xanchor="left"),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    fig.update_xaxes(showgrid=False)
    st.plotly_chart(fig, width="stretch", theme="streamlit", key=key, config={"displaylogo": False})


CSS = """
<style>
.block-container {padding-top: 2rem; max-width: 1280px;}
h1 {font-weight: 700; letter-spacing: -0.02em;}
h2, h3 {font-weight: 600; letter-spacing: -0.01em;}
.cards {display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: .9rem; margin: .4rem 0 1.2rem;}
.card {display: flex; flex-direction: column; gap: .25rem; padding: .95rem 1.1rem; border-radius: .5rem;
       border: 1px solid rgba(128, 128, 128, .22); background: rgba(128, 128, 128, .04);}
.card .lbl {font-size: .78rem; font-weight: 500; text-transform: uppercase; letter-spacing: .04em; opacity: .62;}
.card .val {font-size: 1.5rem; font-weight: 600; line-height: 1.25; overflow-wrap: anywhere;
            display: flex; align-items: center; gap: .5rem;}
.card .sub {margin-top: auto; padding-top: .15rem; font-size: .82rem; opacity: .68;}
.card .sub.malo, .card .sub.medio, .card .sub.bueno {opacity: 1;}
.card .sub.malo {color: #c62f30;}
.card .sub.medio {color: #a86a00;}
.card .sub.bueno {color: #0a7f1c;}
.dot {display: inline-block; width: .7rem; height: .7rem; border-radius: 50%; flex: none;}
.chips {margin: .1rem 0 1rem;}
.chip {display: inline-block; margin: 0 .4rem .4rem 0; padding: .18rem .6rem; border-radius: .35rem;
       font-size: .8rem; border: 1px solid rgba(128, 128, 128, .28); opacity: .85;}
.kicker {font-size: .78rem; font-weight: 600; text-transform: uppercase; letter-spacing: .08em; color: #1b64be;
         margin-bottom: .2rem;}
.hero h1 {font-size: 2.35rem; line-height: 1.15; margin: 0 0 .5rem; padding: 0;}
.hero p {font-size: 1.05rem; opacity: .75; max-width: 54rem; margin: 0;}
.barra {margin: .1rem 0 .75rem;}
.barra .fila {display: flex; justify-content: space-between; font-size: .88rem; margin-bottom: .25rem;}
.barra .fila b {font-weight: 600;}
.barra .pista {height: .5rem; border-radius: .25rem; background: rgba(128, 128, 128, .16); overflow: hidden;}
.barra .relleno {height: 100%; border-radius: .25rem;}
.nota {font-size: .82rem; opacity: .65;}
.aviso {padding: .7rem .9rem; border-left: 3px solid #f2a600; background: rgba(242, 166, 0, .08);
        border-radius: .25rem; font-size: .9rem; margin: .3rem 0 1rem;}
.herr {display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: .9rem; margin: .4rem 0;}
.herr .item {display: flex; flex-direction: column; height: 100%; padding: 1rem 1.15rem; border-radius: .5rem;
             border: 1px solid rgba(128, 128, 128, .22); background: rgba(128, 128, 128, .04);}
.herr .item b {font-size: 1rem; font-weight: 600; margin-bottom: .4rem;}
.herr .item p {font-size: .9rem; opacity: .72; margin: 0 0 .9rem; line-height: 1.5;}
.herr .item a {margin-top: auto; font-size: .88rem; font-weight: 600; text-decoration: none;}
.herr .item a:hover {text-decoration: underline;}
.pie {margin-top: 3rem; padding-top: 1rem; border-top: 1px solid rgba(128, 128, 128, .2);
      font-size: .78rem; opacity: .62; line-height: 1.6;}
</style>
"""


def estilos():
    st.markdown(CSS, unsafe_allow_html=True)


def punto(nivel):
    return f'<span class="dot" style="background:{COLOR_NIVEL[nivel]}"></span>' if nivel in COLOR_NIVEL else ""


def tarjetas(items):
    """items: (etiqueta, valor, detalle, tono[, nivel]). tono: 'neutro'|'bueno'|'medio'|'malo'.

    Si se da `nivel` (Bajo/Medio/Alto), el valor lleva un punto de color junto a la palabra.
    """
    html = []
    for it in items:
        l, v, d, t = it[:4]
        marca = punto(it[4]) if len(it) > 4 else ""
        html.append(f'<div class="card"><div class="lbl">{escape(str(l))}</div>'
                    f'<div class="val">{marca}{escape(str(v))}</div><div class="sub {t}">{escape(str(d))}</div></div>')
    st.markdown(f'<div class="cards">{"".join(html)}</div>', unsafe_allow_html=True)


def barras(items):
    """Barras de probabilidad. items: lista de (etiqueta, proporción 0-1, color)."""
    html = "".join(
        f'<div class="barra"><div class="fila"><span>{escape(str(e))}</span><b>{p:.0%}</b></div>'
        f'<div class="pista"><div class="relleno" style="width:{max(p, 0) * 100:.1f}%;background:{c}"></div></div></div>'
        for e, p, c in items
    )
    st.markdown(html, unsafe_allow_html=True)


def insignias(textos):
    st.markdown('<div class="chips">' + "".join(f'<span class="chip">{escape(t)}</span>' for t in textos)
                + "</div>", unsafe_allow_html=True)


def aviso(texto):
    st.markdown(f'<div class="aviso">{texto}</div>', unsafe_allow_html=True)


def autores():
    return " y ".join(PROYECTO["integrantes"])


FUENTES_PDF = (f"Fuente: {FUENTE_DATOS['institucion']}, {FUENTE_DATOS['titulo']} (datos.gob.mx, "
               f"{FUENTE_DATOS['licencia']}). Fuente: {INEGI['estadistica']}; {INEGI['vectorial']}. Las cifras son "
               "toneladas emitidas al año, no concentraciones en el aire. Proyecto académico; no es una publicación "
               "oficial de SEMARNAT ni de INEGI.")


def boton_pdf(generar, nombre, etiqueta="Exportar PDF", key=None, tipo="secondary"):
    """Botón de descarga que genera el PDF solo al pulsarlo. `generar` es una función sin argumentos."""
    st.download_button(etiqueta, data=generar, file_name=nombre.replace(" ", "_"), mime="application/pdf",
                       on_click="ignore", key=key, type=tipo, width="stretch")


def encabezado(kicker, titulo, texto=None, con_pdf=False):
    """Título de sección. Con `con_pdf=True` reserva a la derecha el lugar del botón «Exportar PDF» y lo devuelve."""
    st.markdown(f'<div class="kicker">{escape(kicker)}</div>', unsafe_allow_html=True)
    caja = None
    if con_pdf:
        a, caja = st.columns([5, 1], vertical_alignment="center")
        a.title(titulo)
    else:
        st.title(titulo)
    if texto:
        st.markdown(f'<p class="nota" style="font-size:.95rem;margin-top:-.4rem">{texto}</p>', unsafe_allow_html=True)
    return caja


def pie_de_pagina():
    st.markdown(
        f'<div class="pie">Fuente: {FUENTE_DATOS["institucion"]}, <a href="{FUENTE_DATOS["url"]}" target="_blank">'
        f'{escape(FUENTE_DATOS["titulo"])}</a>, {FUENTE_DATOS["licencia"]}. Fuente: '
        f'<a href="{INEGI["url"]}" target="_blank">{INEGI["estadistica"]}; {INEGI["vectorial"]}</a>.<br>'
        f'{PROYECTO["nombre"]}, versión {PROYECTO["version"]}. {autores()}. {PROYECTO["curso"]}. Proyecto académico; no es una '
        f'publicación oficial de SEMARNAT ni de INEGI.</div>',
        unsafe_allow_html=True,
    )


# ──────────────────────────── Selección de municipio ────────────────────────────
def selector_municipio(tot):
    """Selector de entidad y municipio en el cuerpo de la página. Lee y escribe ?estado=&municipio= en la URL."""
    ss = st.session_state
    if "sel" not in ss:
        qp = st.query_params
        pedido = (qp.get("estado"), qp.get("municipio"))
        ss["sel"] = pedido if pedido in tot.index else MUN_DEFAULT

    estados = sorted(tot.index.get_level_values(0).unique())
    e0, m0 = ss["sel"]
    c1, c2, _ = st.columns([1, 1.3, 1])
    estado = c1.selectbox("Entidad federativa", estados, index=estados.index(e0))
    muns = sorted(tot.loc[estado].index)
    mun = c2.selectbox("Municipio", muns, index=muns.index(m0) if estado == e0 and m0 in muns else 0,
                       help="Escriba para buscar.")
    ss["sel"] = (estado, mun)
    st.query_params.update({"estado": estado, "municipio": mun})
    return estado, mun


def etiqueta(idx):
    return f"{idx[1]}, {idx[0]}"


# ──────────────────────────── Predicción ────────────────────────────
def predecir(paq, valores):
    """valores: dict gas → toneladas. Devuelve (prob. de riesgo, prob. de fuente) como dicts."""
    X = construir_features(pd.DataFrame([valores]))[paq["features"]]
    p_r = dict(zip(paq["riesgo"].classes_, paq["riesgo"].predict_proba(X)[0]))
    p_f = dict(zip(paq["fuente"].classes_, paq["fuente"].predict_proba(X)[0]))
    return p_r, p_f


def predecir_tabla(paq, tabla):
    """Predicción para muchos municipios a la vez (tabla con columnas de GASES)."""
    X = construir_features(tabla[GASES])[paq["features"]]
    return paq["riesgo"].predict(X), paq["fuente"].predict(X)


def explicar(modelo, feats, valores, clase, referencia):
    """Cuánto cambia la probabilidad de `clase` si cada gas valiera lo de un municipio típico.

    Un valor positivo significa que ese gas empuja la predicción hacia `clase`.
    """
    filas = [valores] + [{**valores, g: referencia[g]} for g in GASES]
    X = construir_features(pd.DataFrame(filas))[feats]
    p = modelo.predict_proba(X)[:, list(modelo.classes_).index(clase)]
    return pd.Series(p[0] - p[1:], index=GASES)


def fuera_de_rango(paq, valores):
    """Gases cuya cantidad queda fuera del rango (percentil 1–99) con que se entrenó el modelo."""
    rango = paq.get("rango_entrenamiento")
    if not rango:
        return []
    X = construir_features(pd.DataFrame([valores]))
    fuera = []
    for g in GASES:
        lo, hi = rango[f"log_{g}"]
        v = X[f"log_{g}"].iloc[0]
        if v < lo - 1e-9 or v > hi + 1e-9:
            fuera.append((g, "por debajo" if v < lo else "por encima"))
    return fuera


# ──────────────────────────── Mapas ────────────────────────────
def mapa(tabla, color, geojson, etiquetas_hover, titulo, discreto=None, log=False, h=620,
         centro=None, zoom=None, key=None, unidad=""):
    """Mapa coroplético por municipio. `tabla` debe tener la columna cvegeo."""
    t = tabla.dropna(subset=["cvegeo"]).copy()
    hover = {c: True for c in etiquetas_hover}
    hover.update({"cvegeo": False})
    args = dict(geojson=geojson, locations="cvegeo", featureidkey="properties.cvegeo",
                hover_name="Lugar", hover_data=hover)
    if discreto:
        args.update(color=color, color_discrete_map=discreto,
                    category_orders={color: list(discreto.keys())})
    else:
        col = color
        if log:
            col = f"_log_{color}"
            t[col] = np.log10(t[color].clip(lower=t[color][t[color] > 0].min() if (t[color] > 0).any() else 1e-3))
            hover[col] = False
        args.update(color=col, color_continuous_scale=AZULES)
        if log:
            lo, hi = math.floor(t[col].min()), math.ceil(t[col].max())
            ticks = list(range(lo, hi + 1))
            args["range_color"] = (t[col].quantile(.02), t[col].quantile(.995))

    if centro is None:
        centro = {"lat": 23.6, "lon": -102.3}
    if zoom is None:
        zoom = 4.1

    if hasattr(px, "choropleth_map"):
        estilo = "carto-darkmatter" if tema_oscuro() else "carto-positron"
        fig = px.choropleth_map(t, map_style=estilo, center=centro, zoom=zoom, opacity=.88, **args)
    else:  # versiones viejas de Plotly: mapa geográfico sin mosaicos
        fig = px.choropleth(t, **args)
        fig.update_geos(fitbounds="locations", visible=False)
    fig.update_traces(marker_line_width=0.25, marker_line_color="rgba(255,255,255,.55)")
    if not discreto:
        cb = dict(title=unidad, thickness=12, len=.6)
        if log:
            cb.update(tickvals=ticks, ticktext=[f"{10**v:,.{max(0, -v)}f}" for v in ticks])
        fig.update_layout(coloraxis_colorbar=cb)
    else:
        fig.update_layout(legend=dict(orientation="h", y=-0.02, title=None, bgcolor="rgba(0,0,0,0)"))
    fig.update_layout(title=titulo)
    plot(fig, h, key=key)


def centro_estado(tot, estado):
    t = tot.loc[estado].dropna(subset=["lat"])
    lat, lon = t["lat"].mean(), t["lon"].mean()
    extension = max(t["lat"].max() - t["lat"].min(), (t["lon"].max() - t["lon"].min()) * .8, .3)
    zoom = float(np.clip(8.6 - math.log2(extension * 2.2), 4.5, 9))
    return {"lat": lat, "lon": lon}, zoom


def geojson_de(geojson, claves):
    claves = set(claves)
    return {"type": "FeatureCollection",
            "features": [f for f in geojson["features"] if f["properties"]["cvegeo"] in claves]}
