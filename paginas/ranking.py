"""Ranking: ordenar los municipios por cualquier indicador y descargarlo."""
import streamlit as st

import core as C
import pdfs
from features import ANIO, CONTAMINANTES, ETIQUETA_CORTA, NOMBRES

df, TOT, paq, MET = C.datos()

caja_pdf = C.encabezado("Clasificación", "Clasificación de municipios",
              f"Inventario de emisiones {ANIO} (SEMARNAT) y población 2020 (INEGI). Puede reordenar la tabla "
              "haciendo clic en el encabezado de cualquier columna.", con_pdf=True)

METRICAS = {"PM2.5 por habitante (kg/año)": "pm25_kg_hab", "PM2.5 por km² (t/año)": "pm25_t_km2"}
METRICAS |= {f"{NOMBRES[c]} (t/año)": c for c in CONTAMINANTES}

c1, c2, c3 = st.columns([2, 2, 1])
metrica = c1.selectbox("Ordenar por", list(METRICAS), index=list(METRICAS.values()).index("PM_2_5"))
estado = c2.selectbox("Entidad", ["Todo el país"] + sorted(TOT.index.get_level_values(0).unique()))
n = c3.selectbox("Mostrar", [10, 25, 50, 100, "Todos"], index=1)

col = METRICAS[metrica]
t = TOT.reset_index()
if estado != "Todo el país":
    t = t[t["Entidad_federativa"] == estado]
t = t.dropna(subset=[col]).sort_values(col, ascending=False)
t.insert(0, "#", range(1, len(t) + 1))
vista = t if n == "Todos" else t.head(int(n))

mostrar = vista[["#", "Municipio", "Entidad_federativa", col, "PM_2_5", "pm25_kg_hab", "poblacion_2020", "nivel",
                 "origen_pm25"]].copy()
mostrar = mostrar.loc[:, ~mostrar.columns.duplicated()]
mostrar["origen_pm25"] = mostrar["origen_pm25"].map(lambda f: ETIQUETA_CORTA.get(f, "—"))
st.dataframe(
    mostrar, hide_index=True, width="stretch", height=min(38 * (len(mostrar) + 1) + 3, 720),
    column_config={
        "#": st.column_config.NumberColumn("Posición", width="small"),
        "Entidad_federativa": "Entidad",
        col: st.column_config.ProgressColumn(metrica, format="%.1f", min_value=0,
                                             max_value=float(t[col].max())),
        "PM_2_5": st.column_config.NumberColumn("PM2.5 (t/año)", format="%.1f"),
        "pm25_kg_hab": st.column_config.NumberColumn("PM2.5 (kg/hab)", format="%.1f"),
        "poblacion_2020": st.column_config.NumberColumn("Población 2020", format="%d"),
        "nivel": "Nivel de riesgo",
        "origen_pm25": "Origen principal del PM2.5",
    },
)

completo = t[["#", "Entidad_federativa", "Municipio", "cvegeo", "poblacion_2020", "superficie_km2"] + CONTAMINANTES
             + ["pm25_kg_hab", "pm25_t_km2", "nivel", "nivel_hab", "fuente_principal", "origen_pm25"]]
completo = completo.loc[:, ~completo.columns.duplicated()].rename(columns=C.SIMPLE)
st.download_button(f"Descargar clasificación completa ({len(t):,} municipios, CSV)",
                   data=completo.to_csv(index=False).encode("utf-8-sig"),
                   file_name=f"ranking_{col}_{estado}_{ANIO}.csv".replace(" ", "_"), mime="text/csv")

if col == "pm25_kg_hab":
    st.caption("Nota: en municipios con muy poca población, una sola fuente grande (una mina, una planta o quemas "
               "agrícolas) dispara la cifra por habitante.")
es_kg = col == "pm25_kg_hab"
ctx_rank = {
    "proyecto": C.PROYECTO, "fuentes": C.FUENTES_PDF,
    "subtitulo": f"Inventario de emisiones {ANIO} (SEMARNAT) y población 2020 (INEGI)",
    "metrica": metrica, "zona": estado, "total": len(t),
    "encabezado": ["Posición", "Municipio", "Entidad", metrica] + ([] if col == "PM_2_5" else ["PM2.5 (t/año)"])
                  + ["kg/hab", "Nivel"],
    "filas": [[str(r["#"]), r["Municipio"], r["Entidad_federativa"], f"{r[col]:,.2f}" if col == "pm25_t_km2"
               else f"{r[col]:,.1f}"] + ([] if col == "PM_2_5" else [f"{r['PM_2_5']:,.1f}"])
              + [f"{r['pm25_kg_hab']:,.1f}" if r["pm25_kg_hab"] == r["pm25_kg_hab"] else "—", r["nivel"]]
              for _, r in vista.iterrows()],
    # Anchos en centímetros, convertidos a puntos (1 cm = 28.35 pt).
    "anchos": [v * 28.35 for v in ((1.7, 4.6, 3.6, 3.4, 2.2, 1.8) if col == "PM_2_5"
                                   else (1.7, 4.0, 3.2, 2.9, 2.2, 1.8, 1.6))],
}
with caja_pdf:
    C.boton_pdf(lambda: pdfs.pdf_clasificacion(ctx_rank), f"clasificacion_{col}_{estado}_{ANIO}.pdf",
                key="pdf_ranking")
C.pie_de_pagina()
