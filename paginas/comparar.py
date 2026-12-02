"""Comparar: hasta 4 municipios lado a lado."""
import pandas as pd
import plotly.express as px
import streamlit as st

import core as C
import pdfs
from features import ANIO, CONTAMINANTES, ETIQUETA_CORTA

df, TOT, paq, MET = C.datos()

caja_pdf = C.encabezado("Comparación", "Comparación entre municipios",
              f"Seleccione de dos a cuatro municipios. Emisiones del inventario {ANIO}; población del Censo 2020.",
              con_pdf=True)

opciones = list(TOT.index)
inicial = [i for i in [C.MUN_DEFAULT, ("Sinaloa", "Culiacán"), ("Sonora", "Hermosillo")] if i in TOT.index]
if "sel" in st.session_state and st.session_state["sel"] not in inicial:
    inicial = [st.session_state["sel"]] + inicial[:2]
elegidos = st.multiselect("Municipios", opciones, default=inicial, format_func=C.etiqueta, max_selections=4,
                          placeholder="Escriba el nombre de un municipio…")
if len(elegidos) < 2:
    st.info("Seleccione al menos dos municipios.")
    C.pie_de_pagina()
    st.stop()

T = TOT.loc[elegidos].copy()
r_pred, f_pred = C.predecir_tabla(paq, T)
T["pred_riesgo"], T["pred_fuente"] = r_pred, f_pred
T["Lugar"] = [C.etiqueta(i) for i in T.index]

filas = {
    "Población (2020)": T["poblacion_2020"].map(C.fmt_pob),
    "Superficie": T["superficie_km2"].map(lambda v: f"{C.fmt_num(v)} km²"),
    "PM2.5 emitido": T["PM_2_5"].map(C.fmt_t),
    "Nivel de riesgo (inventario)": T["nivel"].map(lambda n: n),
    "Nivel estimado por el modelo": T["pred_riesgo"],
    "PM2.5 por habitante": T["pm25_kg_hab"].map(lambda v: f"{C.fmt_num(v, 1)} kg"),
    "Nivel por habitante": T["nivel_hab"].fillna("—"),
    "PM2.5 por km²": T["pm25_t_km2"].map(lambda v: f"{C.fmt_num(v, 2)} t"),
    "Posición nacional (PM2.5)": T["rank_pm25"].map(lambda v: f"{int(v):,}"),
    "Fuente con más emisiones": T["fuente_principal"].map(C.MINI),
    "Origen principal del PM2.5": T["origen_pm25"].map(lambda f: C.MINI.get(f, "—")),
}
tabla = pd.DataFrame(filas).T
tabla.columns = T["Lugar"].tolist()
st.dataframe(tabla, width="stretch")

g1, g2 = st.columns(2)
with g1:
    t = T.reset_index()[["Lugar", "PM_2_5", "pm25_kg_hab"]]
    fig = px.bar(t, x="Lugar", y="pm25_kg_hab", color="Lugar", title="PM2.5 por habitante (kg al año)",
                 labels={"pm25_kg_hab": "kg por habitante", "Lugar": ""},
                 color_discrete_sequence=list(C.COLORES.values()))
    fig.update_layout(showlegend=False)
    C.plot(fig, 380)
with g2:
    pm = df.set_index(["Entidad_federativa", "Municipio"]).loc[elegidos].reset_index()
    pm["Lugar"] = pm["Municipio"] + ", " + pm["Entidad_federativa"]
    pm = pm[pm["PM_2_5"] > 0]
    pm["Fuente"] = pm["Tipo_de_Fuente"].map(ETIQUETA_CORTA)
    pm["%"] = pm["PM_2_5"] / pm.groupby("Lugar")["PM_2_5"].transform("sum") * 100
    fig = px.bar(pm, x="Lugar", y="%", color="Fuente", title="Origen del PM2.5 por tipo de fuente (%)",
                 color_discrete_map=C.COLORES_CORTOS, labels={"Lugar": ""},
                 category_orders={"Fuente": list(C.COLORES_CORTOS)})
    fig.update_layout(legend=dict(orientation="h", y=-0.25, title=None))
    C.plot(fig, 380)

largo = T.reset_index().melt(id_vars="Lugar", value_vars=CONTAMINANTES, var_name="c", value_name="Toneladas")
largo["Contaminante"] = largo["c"].map(C.CORTO)
fig = px.bar(largo, x="Contaminante", y="Toneladas", color="Lugar", barmode="group", log_y=True,
             title=f"Emisiones por contaminante en {ANIO} (t/año, escala log)",
             color_discrete_sequence=list(C.COLORES.values()))
fig.update_layout(legend=dict(orientation="h", y=-0.2, title=None))
C.plot(fig, 420)

st.download_button("Descargar comparación (CSV)",
                   data=T.reset_index()[["Entidad_federativa", "Municipio", "cvegeo", "poblacion_2020",
                                         "superficie_km2"] + CONTAMINANTES + ["pm25_kg_hab", "pm25_t_km2", "nivel",
                                                                              "nivel_hab", "fuente_principal",
                                                                              "origen_pm25"]]
                   .rename(columns=C.SIMPLE).to_csv(index=False).encode("utf-8-sig"),
                   file_name=f"comparacion_municipios_{ANIO}.csv", mime="text/csv")
pm_tab = df.set_index(["Entidad_federativa", "Municipio"]).loc[elegidos].reset_index()
pm_tab["Lugar"] = pm_tab["Municipio"] + ", " + pm_tab["Entidad_federativa"]
pm_piv = pm_tab.pivot_table(index="Tipo_de_Fuente", columns="Lugar", values="PM_2_5", aggfunc="sum").fillna(0)
pm_piv = (pm_piv / pm_piv.sum().replace(0, 1) * 100)[T["Lugar"].tolist()]
ctx_comp = {
    "proyecto": C.PROYECTO, "fuentes": C.FUENTES_PDF,
    "subtitulo": f"Inventario de emisiones {ANIO} (SEMARNAT) y población 2020 (INEGI)",
    "lugares": T["Lugar"].tolist(),
    "filas": [[ind] + [str(v) for v in tabla.loc[ind].tolist()] for ind in tabla.index],
    "origen": [[ETIQUETA_CORTA.get(f, f)] + [f"{v:.0f}%" for v in pm_piv.loc[f].tolist()] for f in pm_piv.index],
    "emisiones": [[C.SIMPLE[c]] + [f"{v:,.1f}" for v in T[c].tolist()] for c in CONTAMINANTES],
}
with caja_pdf:
    C.boton_pdf(lambda: pdfs.pdf_comparacion(ctx_comp), f"comparacion_municipios_{ANIO}.pdf", key="pdf_comparar")
C.pie_de_pagina()
