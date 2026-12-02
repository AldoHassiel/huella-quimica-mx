"""Acerca del proyecto: equipo, contacto y créditos."""
import streamlit as st

import core as C
import pdfs
from features import ANIO, FUENTE_DATOS

P = C.PROYECTO
caja_pdf = C.encabezado("Acerca", "Acerca del proyecto", con_pdf=True)

a, b = st.columns([3, 2], gap="large")
with a:
    st.markdown(f"""
{P['nombre']} es una plataforma para que gobiernos municipales, autoridades de salud, empresas y ciudadanía
entiendan cuánta contaminación emite cada municipio de México, de dónde viene y qué medidas pueden reducirla.

Integra tres componentes:
1. **Datos abiertos oficiales:** el inventario de emisiones {ANIO} de {FUENTE_DATOS['institucion']} y la población y
   los límites municipales de INEGI.
2. **Aprendizaje automático:** dos modelos que estiman el nivel de riesgo por partículas finas y el origen de la
   contaminación, y un simulador para evaluar políticas antes de aplicarlas.
3. **Inteligencia artificial:** recomendaciones adaptadas a cada público, alineadas a normas mexicanas.

Es un proyecto académico: no es un producto oficial de SEMARNAT ni de INEGI, ni cuenta con su aval.
""")
with b:
    with st.container(border=True):
        st.markdown("**Integrantes**\n\n" + "\n".join(f"- {n}" for n in P["integrantes"]))
        st.markdown(f"**Curso:** {P['curso']}  \n**Docente:** {P['docente']}  \n**Versión:** {P['version']}")
        if P["contacto"]:
            st.markdown(f"**Contacto:** [{P['contacto']}](mailto:{P['contacto']})")
        if P["repositorio"]:
            st.markdown(f"**Código:** [{P['repositorio']}]({P['repositorio']})")

st.subheader("Tecnología")
st.markdown("Python · Streamlit · scikit-learn (Random Forest) · Plotly · ReportLab · Groq (modelos de lenguaje) · "
            "datos.gob.mx · API del Catálogo Único de Claves Geoestadísticas de INEGI.")

st.subheader("Créditos de datos")
st.markdown(f"""
- Fuente: {FUENTE_DATOS['institucion']}, *{FUENTE_DATOS['titulo']}*, datos.gob.mx, {FUENTE_DATOS['licencia']}.
- Fuente: INEGI, Censo de Población y Vivienda 2020.
- Fuente: INEGI, Marco Geoestadístico (diciembre de 2025), API del Catálogo Único de Claves Geoestadísticas.
- Mapa base: © OpenStreetMap contributors, © CARTO.
""")
ctx_acerca = {
    "proyecto": P, "fuentes": C.FUENTES_PDF, "subtitulo": f"{P['curso']} · Versión {P['version']}",
    "descripcion": f"{P['nombre']} es una plataforma para que gobiernos municipales, autoridades de salud, empresas y "
                   "ciudadanía conozcan cuánta contaminación emite cada municipio de México, de dónde proviene y qué "
                   "medidas pueden reducirla. Integra datos abiertos oficiales, aprendizaje automático y "
                   "recomendaciones generadas con inteligencia artificial. Es un proyecto académico; no es un producto "
                   "oficial de SEMARNAT ni de INEGI.",
    "datos": [("Integrantes", C.autores()), ("Curso", P["curso"]), ("Docente", P["docente"]),
              ("Versión", P["version"])] + ([("Contacto", P["contacto"])] if P["contacto"] else [])
             + ([("Repositorio", P["repositorio"])] if P["repositorio"] else []),
    "creditos": [f"Fuente: {FUENTE_DATOS['institucion']}, {FUENTE_DATOS['titulo']}, datos.gob.mx, "
                 f"{FUENTE_DATOS['licencia']}.", "Fuente: INEGI, Censo de Población y Vivienda 2020.",
                 "Fuente: INEGI, Marco Geoestadístico (diciembre de 2025).",
                 "Mapa base: OpenStreetMap contributors, CARTO."],
}
with caja_pdf:
    C.boton_pdf(lambda: pdfs.pdf_acerca(ctx_acerca), "acerca_huella_quimica.pdf", key="pdf_acerca")
C.pie_de_pagina()
