"""Huella Química MX: cuánta contaminación emite cada municipio de México y de dónde viene.

Datos: SEMARNAT, inventario de emisiones por municipio y fuente 2018 (datos.gob.mx) + INEGI (Censo 2020 y
       Marco Geoestadístico)
Modelos: dos RandomForestClassifier (scikit-learn)
IA: Groq API con detección dinámica del modelo activo

Ejecutar:  streamlit run app.py
"""
from pathlib import Path

import streamlit as st

import core as C
import tema

BASE = Path(__file__).parent
st.set_page_config(page_title="Huella Química MX", page_icon=str(BASE / "assets" / "icono.png"), layout="wide",
                   menu_items={"About": f"**{C.PROYECTO['nombre']}** v{C.PROYECTO['version']} · "
                                        f"{C.PROYECTO['curso']}\n\n{C.PROYECTO['lema']}"})
logo = "logo_oscuro.svg" if tema.oscuro() else "logo.svg"
st.logo(str(BASE / "assets" / logo), icon_image=str(BASE / "assets" / "icono.svg"), size="large")
C.estilos()
tema.selector()

paginas = [
    st.Page("paginas/inicio.py", title="Inicio", default=True),
    st.Page("paginas/municipio.py", title="Consulta por municipio", url_path="municipio"),
    st.Page("paginas/comparar.py", title="Comparación", url_path="comparar"),
    st.Page("paginas/ranking.py", title="Clasificación", url_path="ranking"),
    st.Page("paginas/metodologia.py", title="Metodología", url_path="metodologia"),
    st.Page("paginas/acerca.py", title="Acerca del proyecto", url_path="acerca"),
]
try:
    nav = st.navigation(paginas, position="top")
except TypeError:  # versiones de Streamlit sin menú superior
    nav = st.navigation(paginas)
nav.run()
