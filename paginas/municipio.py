"""Consulta por municipio: diagnóstico, modelo y simulador, recomendaciones y reporte."""
import math

import pandas as pd
import plotly.express as px
import streamlit as st

import core as C
import ia
import pdfs
from features import ANIO, CONTAMINANTES, ETIQUETA_CORTA, FUENTES, GASES, NIVELES, NOMBRES
from reporte import generar_pdf

df, TOT, paq, MET = C.datos()
ss = st.session_state

st.markdown('<div class="kicker">Consulta por municipio</div>', unsafe_allow_html=True)
estado, mun = C.selector_municipio(TOT)
real = TOT.loc[(estado, mun)]
sub = df[(df["Entidad_federativa"] == estado) & (df["Municipio"] == mun)]
por_fuente_gas = sub.set_index("Tipo_de_Fuente")[CONTAMINANTES]

if ss.get("cargado_de") != (estado, mun):
    for c in GASES:
        ss[f"in_{c}"] = float(round(real[c], 1))
    for f in FUENTES:
        ss[f"src_{f}"] = 0
    ss["cargado_de"] = (estado, mun)
    ss.pop("reco", None)

# Datos reales que usan varias pestañas
del_estado = TOT.loc[estado]
prom_est = del_estado[CONTAMINANTES].mean()
por_fuente = por_fuente_gas.sum(axis=1).sort_values(ascending=False)
fuente_ppal = por_fuente.index[0]
pm_fuente = por_fuente_gas["PM_2_5"].sort_values(ascending=False)
pm_ppal = pm_fuente.index[0]
ratio_pm = real["PM_2_5"] / prom_est["PM_2_5"] if prom_est["PM_2_5"] else 0
n_real = real["nivel"]
pob, area, kg_hab = real["poblacion_2020"], real["superficie_km2"], real["pm25_kg_hab"]
n_hab = real["nivel_hab"] if isinstance(real["nivel_hab"], str) else None
cortes_hab = C.cortes_por_habitante()

tit, caja_pdf = st.columns([5, 1], vertical_alignment="center")
tit.title(f"{mun}, {estado}")
C.insignias([f"Emisiones {ANIO}", f"Población {C.fmt_pob(pob)} (Censo 2020)", f"Superficie {C.fmt_num(area)} km²",
             f"Clave INEGI {real['cvegeo']}" if isinstance(real["cvegeo"], str) else "Sin clave INEGI"])

C.tarjetas([
    (f"PM2.5 emitido en {ANIO}", C.fmt_t(real["PM_2_5"]), f"Nivel {n_real.lower()} frente al resto del país",
     C.TONO_NIVEL[n_real], n_real),
    ("PM2.5 por habitante", f"{C.fmt_num(kg_hab, 1)} kg" if pd.notna(kg_hab) else "—",
     f"Nivel {n_hab.lower()} por habitante" if n_hab else "Sin dato de población",
     C.TONO_NIVEL.get(n_hab, "neutro"), *( [n_hab] if n_hab else [] )),
    ("Origen principal del PM2.5", C.MINI[pm_ppal],
     f"{pm_fuente.iloc[0] / pm_fuente.sum():.0%} de sus partículas finas" if pm_fuente.sum() else "Sin PM2.5 reportado",
     "neutro"),
    ("Posición nacional", f"{int(real['rank_pm25']):,} de {len(TOT):,}", "Por toneladas de PM2.5 emitidas", "neutro"),
])

t_diag, t_sim, t_reco, t_rep = st.tabs(["Diagnóstico", "Modelo y simulador", "Recomendaciones", "Reporte y datos"])

# ──────────────────────────── Diagnóstico ────────────────────────────
with t_diag:
    C.tarjetas([
        ("Fuente con más emisiones", C.MINI[fuente_ppal],
         f"{por_fuente.iloc[0] / por_fuente.sum():.0%} de las toneladas, todos los contaminantes", "neutro"),
        ("PM2.5 frente al promedio estatal", f"{ratio_pm:.1f} veces",
         "Por encima del promedio de los municipios del estado" if ratio_pm > 1 else "Por debajo del promedio estatal",
         "malo" if ratio_pm > 1 else "bueno"),
        ("PM2.5 por km²", f"{C.fmt_num(real['pm25_t_km2'], 2)} t" if pd.notna(real["pm25_t_km2"]) else "—",
         "Toneladas al año por kilómetro cuadrado", "neutro"),
        ("Posición por habitante", f"{int(real['rank_hab']):,} de {TOT['rank_hab'].notna().sum():,}"
         if pd.notna(real["rank_hab"]) else "—", "Por kg de PM2.5 por persona", "neutro"),
    ])
    if pm_fuente.sum() and pm_ppal != fuente_ppal:
        C.aviso(f"En {mun}, la fuente que más toneladas emite ({C.MINI[fuente_ppal].lower()}) no es la principal "
                f"fuente de partículas finas ({C.MINI[pm_ppal].lower()}). Las medidas para reducir el PM2.5 deben "
                "atender ambas.")

    g3, g4 = st.columns(2, gap="large")
    with g3:
        largo = sub.melt(id_vars="Tipo_de_Fuente", value_vars=CONTAMINANTES, var_name="c", value_name="Toneladas")
        largo["Contaminante"] = largo["c"].map(C.CORTO)
        largo["Fuente"] = largo["Tipo_de_Fuente"].map(ETIQUETA_CORTA)
        fig = px.bar(largo, x="Contaminante", y="Toneladas", color="Fuente", color_discrete_map=C.COLORES_CORTOS,
                     title="Emisiones por contaminante y tipo de fuente (t/año)",
                     category_orders={"Fuente": list(C.COLORES_CORTOS)})
        fig.update_traces(marker_line_width=1, marker_line_color="rgba(255,255,255,.9)")
        fig.update_layout(legend=dict(orientation="h", y=-0.22, title=None))
        C.plot(fig, 420)
    with g4:
        comp = pd.DataFrame({
            "Contaminante": [C.CORTO[c] for c in CONTAMINANTES] * 2,
            "Toneladas": list(real[CONTAMINANTES]) + list(prom_est),
            "Serie": [mun] * 7 + [f"Promedio municipal de {estado}"] * 7,
        })
        fig = px.bar(comp, x="Contaminante", y="Toneladas", color="Serie", barmode="group", log_y=True,
                     title="Comparación con el promedio estatal (t/año, escala logarítmica)",
                     color_discrete_sequence=[C.COLORES["Fuentes de área"], C.GRIS])
        fig.update_layout(legend=dict(orientation="h", y=-0.22, title=None))
        C.plot(fig, 420)

    if isinstance(real["cvegeo"], str):
        est = del_estado.reset_index()
        est["Lugar"] = est["Municipio"]
        est["Situación"] = est["Municipio"].map(lambda m: "Municipio consultado" if m == mun else "Resto del estado")
        est["PM2.5 (t/año)"] = est["PM_2_5"].round(1)
        centro, zoom = C.centro_estado(TOT, estado)
        geo = C.geojson_de(C.cargar_geojson(), est["cvegeo"].dropna())
        C.mapa(est, "Situación", geo, ["PM2.5 (t/año)"], f"Ubicación en {estado}",
               discreto={"Municipio consultado": C.COLOR_NIVEL["Alto"], "Resto del estado": "#c9d1db"}, h=420,
               centro=centro, zoom=zoom, key="mapa_ubicacion")

# ──────────────────────────── Modelo y simulador ────────────────────────────
with t_sim:
    SIMULABLES = [f for f in FUENTES if f != "Fuentes naturales" and f in por_fuente_gas.index
                  and por_fuente_gas.loc[f, GASES].sum() > 0]
    izq, der = st.columns([1, 1.5], gap="large")
    with izq:
        st.subheader("Escenario")
        modo = st.segmented_control("Modificar", ["Por fuente", "Por gas"], default="Por fuente", key="modo",
                                    help="Por fuente: cambia en porcentaje todo lo que emite un tipo de fuente, "
                                         "como lo haría una política pública. Por gas: cambia cada gas por separado.")
        modo = modo or "Por fuente"
        valores, cambios = {}, {}
        if modo == "Por fuente":
            st.caption("Cambio porcentual en las emisiones de cada fuente. Las fuentes naturales no se modifican.")
            for f in SIMULABLES:
                ss.setdefault(f"src_{f}", 0)
                cambios[f] = st.slider(ETIQUETA_CORTA[f], -100, 100, step=5, key=f"src_{f}", format="%d%%")
            for c in GASES:
                valores[c] = float(sum(por_fuente_gas.loc[f, c] * (1 + cambios.get(f, 0) / 100)
                                       for f in por_fuente_gas.index))
            modificado = any(v != 0 for v in cambios.values())
        else:
            st.caption("Toneladas anuales de cada gas.")
            for c in GASES:
                tope = max(real[c] * 3, 10.0)
                mag = 10 ** math.floor(math.log10(tope))
                tope = float(math.ceil(tope / mag) * mag)
                ss.setdefault(f"in_{c}", float(round(real[c], 1)))
                ss[f"in_{c}"] = min(ss[f"in_{c}"], tope)
                valores[c] = st.slider(NOMBRES[c], 0.0, tope, step=max(round(tope / 300, 1), 0.1),
                                       key=f"in_{c}", format="%.1f")
            modificado = any(abs(valores[c] - round(real[c], 1)) > 1e-6 for c in GASES)
        if st.button("Restablecer valores reales", disabled=not modificado):
            ss["cargado_de"] = None
            st.rerun()

    if not modificado:
        escenario_txt = f"datos reales del inventario {ANIO}"
    elif modo == "Por fuente":
        escenario_txt = "escenario simulado: " + ", ".join(
            f"{ETIQUETA_CORTA[f]} {v:+d}%" for f, v in cambios.items() if v != 0)
    else:
        escenario_txt = "escenario simulado: " + ", ".join(
            f"{C.CORTO[c]} {(valores[c] / real[c] - 1):+.0%}" if real[c] else f"{C.CORTO[c]} {valores[c]:,.1f} t"
            for c in GASES if abs(valores[c] - round(real[c], 1)) > 1e-6)

    p_riesgo, p_fuente = C.predecir(paq, valores)
    nivel = max(p_riesgo, key=p_riesgo.get)
    fuente = max(p_fuente, key=p_fuente.get)
    fuera = C.fuera_de_rango(paq, valores)

    with der:
        st.subheader("Estimación del modelo")
        st.caption("Escenario simulado: " + escenario_txt.split(": ", 1)[-1] if modificado
                   else f"Calculado con los datos reales del inventario {ANIO}.")
        if fuera:
            C.aviso("Interprete este resultado con cautela: " + ", ".join(
                f"{C.CORTO[g]} queda {lado} del rango" for g, lado in fuera)
                + " de los municipios con los que se entrenó el modelo.")
        C.tarjetas([
            ("Nivel de riesgo por PM2.5", nivel, f"Probabilidad {p_riesgo[nivel]:.0%}", C.TONO_NIVEL[nivel], nivel),
            ("Fuente principal estimada", C.MINI[fuente], f"Probabilidad {p_fuente[fuente]:.0%}", "neutro"),
        ])
        b1, b2 = st.columns(2, gap="large")
        with b1:
            st.markdown("**Nivel de riesgo**")
            C.barras([(n, p_riesgo[n], C.COLOR_NIVEL[n]) for n in reversed(NIVELES)])
        with b2:
            st.markdown("**Fuente principal**")
            C.barras([(ETIQUETA_CORTA[f], p, C.COLORES[f]) for f, p in sorted(p_fuente.items(), key=lambda t: -t[1])])
        cp = paq["cortes_pm25"]
        st.caption(f"Niveles por tercios nacionales de toneladas de PM2.5: bajo hasta {cp[1]:,.0f} t, medio hasta "
                   f"{cp[2]:,.0f} t, alto por encima. El modelo de riesgo acierta el {MET['riesgo']['accuracy']:.1%} "
                   f"en municipios no vistos (validación cruzada {MET['riesgo'].get('cv_media', 0):.1%}); el de fuente, "
                   f"el {MET['fuente']['accuracy']:.1%}.")

    st.divider()
    st.subheader("Factores que explican la estimación")
    st.caption("Para cada gas se sustituye su valor por el del municipio típico del país (la mediana) y se mide el "
               "cambio en la probabilidad. Las barras positivas acercan al resultado; las negativas lo alejan.")
    tipico = TOT[GASES].median()
    e_r = C.explicar(paq["riesgo"], paq["features"], valores, nivel, tipico)
    e_f = C.explicar(paq["fuente"], paq["features"], valores, fuente, tipico)
    x1, x2 = st.columns(2, gap="large")
    for col, serie, titulo in [(x1, e_r, f"Hacia el nivel {nivel.lower()}"),
                               (x2, e_f, f"Hacia la fuente «{C.MINI[fuente]}»")]:
        with col:
            t = pd.DataFrame({"Gas": [C.CORTO[g] for g in serie.index], "Puntos": serie.values * 100})
            t["Efecto"] = t["Puntos"].map(lambda v: "A favor" if v >= 0 else "En contra")
            fig = px.bar(t.sort_values("Puntos"), x="Puntos", y="Gas", orientation="h", color="Efecto",
                         color_discrete_map={"A favor": C.COLORES["Fuentes de área"], "En contra": C.GRIS},
                         title=titulo, labels={"Puntos": "Puntos porcentuales de probabilidad", "Gas": ""})
            fig.update_layout(showlegend=False)
            fig.update_xaxes(zeroline=True, zerolinecolor="rgba(128,128,128,.5)")
            C.plot(fig, 300)

# ──────────────────────────── Recomendaciones ────────────────────────────
with t_reco:
    st.subheader("Recomendaciones de política pública")
    st.caption("Se generan con un modelo de lenguaje a partir de los datos del municipio y del escenario vigente en la "
               "pestaña «Modelo y simulador». Solo pueden citar normas oficiales mexicanas de una lista verificada.")
    publico = st.segmented_control("Dirigidas a", ia.PUBLICOS, default=ia.PUBLICOS[0], key="publico") or ia.PUBLICOS[0]
    api_key = ia.llave_groq()

    def _reparto(serie):
        s = serie[serie > 0]
        return "\n".join(f"- {ETIQUETA_CORTA[f]}: {v / s.sum():.0%}" for f, v in s.items()) or "- Sin datos"

    if not api_key:
        st.warning("No está configurada la llave `GROQ_API_KEY` (archivo `.streamlit/secrets.toml` o *Secrets* de "
                   "Streamlit Cloud).")
    elif st.button("Generar recomendaciones", type="primary"):
        ctx = {
            "anio": ANIO, "mun": mun, "estado": estado, "poblacion": C.fmt_pob(pob),
            "superficie": f"{C.fmt_num(area)} km²", "escenario": escenario_txt,
            "emisiones": "\n".join(f"- {NOMBRES[c]}: {valores[c]:,.1f} t/año" for c in GASES),
            "acc_riesgo": MET["riesgo"]["accuracy"], "acc_fuente": MET["fuente"]["accuracy"],
            "nivel": nivel, "p_riesgo": ", ".join(f"{n} {p_riesgo[n]:.0%}" for n in NIVELES),
            "fuente": ETIQUETA_CORTA[fuente],
            "p_fuente": ", ".join(f"{ETIQUETA_CORTA[f]} {p:.0%}"
                                  for f, p in sorted(p_fuente.items(), key=lambda t: -t[1])),
            "pm25": C.fmt_t(real["PM_2_5"]),
            "pm25_hab": f"{C.fmt_num(kg_hab, 1)} kg" if pd.notna(kg_hab) else "sin dato",
            "nivel_hab": n_hab or "sin dato", "ratio": ratio_pm, "rank": int(real["rank_pm25"]), "n": len(TOT),
            "reparto": _reparto(por_fuente), "reparto_pm": _reparto(pm_fuente), "publico": publico,
        }
        with st.spinner("Generando recomendaciones…"):
            try:
                texto, usado = ia.generar(api_key, ia.armar_prompt(ctx))
                ss["reco"] = (texto, usado, (estado, mun), publico)
            except Exception as e:  # noqa: BLE001
                st.error(f"No fue posible generar las recomendaciones: {e}")

    if ss.get("reco") and ss["reco"][2] == (estado, mun):
        texto, usado, de, para = ss["reco"]
        with st.container(border=True):
            st.markdown(texto)
        st.caption(f"Texto generado automáticamente con el modelo {usado} (Groq) para: {para}. Datos de {ANIO}. "
                   "Debe revisarse antes de utilizarse en una decisión.")
        ctx_reco = {
            "proyecto": C.PROYECTO, "fuentes": C.FUENTES_PDF, "mun": mun, "estado": estado, "publico": para,
            "texto": texto, "modelo": usado, "escenario": escenario_txt,
            "subtitulo": f"Inventario de emisiones {ANIO} (SEMARNAT) · Población {C.fmt_pob(pob)} (Censo 2020)",
            "resumen": [("Nivel de riesgo estimado", nivel, f"Probabilidad {p_riesgo[nivel]:.0%}"),
                        ("Fuente principal estimada", C.MINI[fuente], f"Probabilidad {p_fuente[fuente]:.0%}"),
                        ("PM2.5 emitido", C.fmt_t(real["PM_2_5"]), f"Nivel {n_real.lower()}"),
                        ("Origen del PM2.5", C.MINI[pm_ppal], "Datos del inventario")],
        }
        r1, _ = st.columns([1, 2])
        with r1:
            C.boton_pdf(lambda: pdfs.pdf_recomendaciones(ctx_reco), f"recomendaciones_{mun}_{estado}.pdf",
                        etiqueta="Exportar recomendaciones (PDF)", key="pdf_reco")

# ──────────────────────────── Reporte y datos ────────────────────────────
with t_rep:
    st.subheader("Reporte y datos")
    reco = ss.get("reco") if ss.get("reco") and ss["reco"][2] == (estado, mun) else None
    info_pdf = {
        "mun": mun, "estado": estado, "anio": ANIO, "poblacion": C.fmt_pob(pob),
        "superficie": f"{C.fmt_num(area)} km²",
        "indicadores": [
            ("PM2.5 emitido al año", C.fmt_t(real["PM_2_5"]), f"Nivel {n_real.lower()} (tercios nacionales)"),
            ("PM2.5 por habitante", f"{C.fmt_num(kg_hab, 1)} kg" if pd.notna(kg_hab) else "-",
             f"Nivel {n_hab.lower()} por habitante" if n_hab else "Sin dato de población"),
            ("PM2.5 por km²", f"{C.fmt_num(real['pm25_t_km2'], 2)} t" if pd.notna(real["pm25_t_km2"]) else "-",
             "Toneladas al año por km²"),
            ("Posición nacional de PM2.5", f"{int(real['rank_pm25']):,}", f"de {len(TOT):,} municipios"),
            ("PM2.5 frente al promedio estatal", f"{ratio_pm:.1f} veces", "Promedio municipal del estado"),
            ("Fuente con más emisiones", C.MINI[fuente_ppal],
             f"{por_fuente.iloc[0] / por_fuente.sum():.0%} de sus emisiones"),
            ("Origen principal del PM2.5", C.MINI[pm_ppal],
             f"{pm_fuente.iloc[0] / pm_fuente.sum():.0%} de su PM2.5" if pm_fuente.sum() else "-"),
        ],
        "nivel": nivel, "p_nivel": p_riesgo[nivel], "fuente": ETIQUETA_CORTA[fuente], "p_fuente": p_fuente[fuente],
        "acc_riesgo": MET["riesgo"]["accuracy"],
        "cv_riesgo": MET["riesgo"].get("cv_media", MET["riesgo"]["accuracy"]),
        "escenario": escenario_txt if modificado else None,
        "reparto": [(C.MINI[f], v / por_fuente.sum() * 100) for f, v in por_fuente.items() if v > 0],
        "reparto_pm": [(C.MINI[f], v / pm_fuente.sum() * 100) for f, v in pm_fuente.items() if v > 0]
        if pm_fuente.sum() else [],
        "emisiones": [(C.SIMPLE[c], float(real[c]), float(prom_est[c])) for c in CONTAMINANTES],
        "recomendaciones": reco[0] if reco else None, "modelo_ia": reco[1] if reco else None,
        "publico": reco[3] if reco else None, "autores": C.autores(),
    }
    st.markdown("El reporte en PDF reúne los indicadores, la estimación del modelo, el origen de las emisiones y, si ya "
                "se generaron, las recomendaciones.")
    d1, d2, _ = st.columns([1, 1, 1])
    with d1:
        st.download_button("Descargar reporte (PDF)", data=lambda: generar_pdf(info_pdf), type="primary", width="stretch",
                           on_click="ignore",
                           file_name=f"reporte_{mun}_{estado}.pdf".replace(" ", "_"), mime="application/pdf")
    with d2:
        tabla = sub[["Tipo_de_Fuente"] + CONTAMINANTES].rename(columns=C.SIMPLE)
        st.download_button("Descargar datos (CSV)", data=tabla.to_csv(index=False).encode("utf-8-sig"),
                           file_name=f"emisiones_{mun}_{estado}_{ANIO}.csv".replace(" ", "_"), mime="text/csv",
                           width="stretch")
    st.markdown("**Emisiones por tipo de fuente (t/año)**")
    st.dataframe(tabla.set_index("Tipo_de_Fuente").round(2), width="stretch")
    st.caption("Para compartir esta consulta, copie la dirección del navegador: incluye la entidad y el municipio.")

with caja_pdf:
    C.boton_pdf(lambda: generar_pdf(info_pdf), f"reporte_{mun}_{estado}.pdf", key="pdf_municipio")

C.pie_de_pagina()
