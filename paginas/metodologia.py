"""Metodología: datos, indicadores, modelos, métricas honestas y limitaciones."""
import pandas as pd
import plotly.express as px
import streamlit as st

import core as C
import pdfs
from features import ANIO, FUENTE_DATOS

df, TOT, paq, MET = C.datos()
mr, mf = MET["riesgo"], MET["fuente"]

caja_pdf = C.encabezado("Metodología", "Metodología",
              "Origen de los datos, construcción de los indicadores, desempeño de los modelos y limitaciones.",
              con_pdf=True)

t1, t2, t3, t4, t5 = st.tabs(["Datos", "Indicadores", "Modelos", "Limitaciones", "Fuentes y licencias"])

# ──────────────────────────── Datos ────────────────────────────
with t1:
    st.markdown(f"""
#### Emisiones: {FUENTE_DATOS['institucion']}, inventario {ANIO}
*{FUENTE_DATOS['titulo']}*, publicado en [datos.gob.mx]({FUENTE_DATOS['url']}) (categoría Medio ambiente).
Última actualización de los datos: {FUENTE_DATOS['actualizacion']}.

- {len(df):,} filas: una por municipio y tipo de fuente, con 7 contaminantes en toneladas emitidas en {ANIO}.
- {len(TOT):,} municipios de las 32 entidades y 5 tipos de fuente: fijas (industria), de área (hogares,
  comercio, servicios y actividades agropecuarias), móviles carreteras (vehículos), móviles que no circulan por
  carretera (maquinaria, trenes, barcos, aviones) y naturales (vegetación y suelos).
- Es una estimación anual que SEMARNAT construye con factores de emisión y datos de actividad, no una medición
  de estaciones de monitoreo.

#### Población, superficie y límites: INEGI
- **Población:** {C.INEGI['estadistica']}.
- **Superficie y límites municipales:** {C.INEGI['vectorial']}, consultados en la API del Catálogo Único de Claves
  Geoestadísticas. Los límites se simplificaron (tolerancia de ~1 km) para que el mapa cargue rápido; la superficie
  se calculó antes de simplificar.
- El inventario no trae la clave de INEGI, así que los municipios se enlazaron por nombre, sin acentos ni signos.
  Se enlazaron los {TOT['cvegeo'].notna().sum():,} municipios; 8 de ellos (renombrados o escritos distinto, como
  Solidaridad → Playa del Carmen) se revisaron a mano. El proceso está en `preparar_inegi.py`.

#### Limpieza
- Se quita la columna `Entidad`, que repite a `Entidad_federativa` (solo cambia «Estado de México» por «México»).
- Los vacíos se toman como 0: las fuentes naturales solo reportan NOx y COV.
- Se agrupa por municipio: emisiones totales, la fuente que más toneladas emite y la que más PM2.5 emite.
""")

# ──────────────────────────── Indicadores ────────────────────────────
with t2:
    c = paq["cortes_pm25"]
    ch = C.cortes_por_habitante()
    st.markdown(f"""
| Indicador | Cómo se calcula | Para qué sirve |
|---|---|---|
| Nivel de riesgo por PM2.5 | Tercil nacional de las toneladas de PM2.5: Bajo ≤ {c[1]:,.0f} t, Medio ≤ {c[2]:,.0f} t, Alto > {c[2]:,.0f} t | Cuánto aporta el municipio al problema nacional |
| PM2.5 por habitante | Toneladas de PM2.5 × 1,000 ÷ población 2020 (kg por persona al año). Niveles por tercil: Bajo ≤ {ch[0]:.1f} kg, Medio ≤ {ch[1]:.1f} kg | Carga de emisiones por persona; compara municipios de distinto tamaño |
| PM2.5 por km² | Toneladas de PM2.5 ÷ superficie | Qué tan concentradas están las emisiones en el territorio |
| Fuente principal | Tipo de fuente con más toneladas sumando los 7 contaminantes | Quién emite más en general (suele dominar CO y COV) |
| Origen del PM2.5 | Tipo de fuente con más toneladas de PM2.5 | A quién dirigir las medidas contra partículas finas |

**Tres formas de medir.** Las toneladas totales favorecen que los municipios grandes ocupen los primeros lugares: las 10 ciudades más
pobladas salen en riesgo Alto por toneladas, pero en nivel Bajo por habitante. Ninguna medida es suficiente por sí
sola; por ello la plataforma presenta las tres.
""")

# ──────────────────────────── Modelos ────────────────────────────
with t3:
    st.markdown(f"""
Dos bosques aleatorios (Random Forest) de scikit-learn, con 400 árboles y clases balanceadas. Usan como entrada
solo los 5 gases (SO₂, CO, NOx, COV y NH₃), convertidos en 11 variables: la cantidad de cada gas (en escala log),
su porcentaje de la mezcla y el total. PM10 y PM2.5 no se usan como entrada, para evitar que la variable que se
quiere estimar se filtre en los datos de entrada: el modelo estima el nivel de partículas a partir de los gases.

Se entrenaron con el 80% de los municipios y se evaluaron con el 20% restante, no utilizado en el entrenamiento. Además se repitió
el entrenamiento con validación cruzada de 5 particiones para verificar que el resultado no depende de una
partición particular.
""")
    def fila(m, nombre):
        rs = m.get("regla_simple", {})
        return {
            "Modelo": nombre,
            "Aciertos (prueba 20%)": f"{m['accuracy']:.1%}",
            "Validación cruzada": f"{m['cv_media']:.1%} ± {m['cv_std']:.1%}" if "cv_media" in m else "—",
            "Precisión balanceada": f"{m['balanced_accuracy']:.1%}" if "balanced_accuracy" in m else "—",
            "Adivinar la clase más común": f"{m['linea_base']:.1%}",
            "Regla simple (1 dato)": f"{rs['accuracy_cv']:.1%} con {rs['variable']}" if rs else "—",
        }
    st.dataframe(pd.DataFrame([fila(mr, "Riesgo por PM2.5"), fila(mf, "Fuente principal")]).set_index("Modelo").T,
                 width="stretch")
    if "regla_simple" in mr:
        st.info(f"**Interpretación:** un árbol de decisión de dos niveles que solo considera la cantidad de CO acierta el "
                f"{mr['regla_simple']['accuracy_cv']:.0%} del riesgo, porque los municipios que emiten mucho de un "
                f"contaminante suelen emitir mucho de todos. El bosque aleatorio suma unos "
                f"{(mr['cv_media'] - mr['regla_simple']['accuracy_cv']) * 100:.0f} puntos al combinar los 5 gases y "
                f"su mezcla. En el modelo de origen la ganancia es mayor "
                f"({mf['regla_simple']['accuracy_cv']:.0%} → {mf['cv_media']:.0%}).")

    if "por_clase" in mr:
        st.markdown("##### Resultados por clase (prueba 20%)")
        a, b = st.columns(2)
        for col, m, nombre, fmt in [(a, mr, "Riesgo", lambda k: k),
                                    (b, mf, "Fuente", lambda k: C.MINI[k])]:
            t = pd.DataFrame(m["por_clase"]).T
            t.index = [fmt(k) for k in t.index]
            t["en todo el país"] = [m["soporte_total"][k] for k in m["por_clase"]]
            t = t.rename(columns={"precision": "Precisión", "recall": "Cobertura", "f1-score": "F1",
                                  "support": "Municipios en prueba"})
            col.markdown(f"{nombre}")
            col.dataframe(t.style.format({"Precisión": "{:.0%}", "Cobertura": "{:.0%}", "F1": "{:.0%}",
                                          "Municipios en prueba": "{:.0f}"}), width="stretch")
        st.caption("Precisión: de los que el modelo puso en esa clase, cuántos sí eran. Cobertura: de los que eran de "
                   "esa clase, cuántos encontró. «Maquinaria» casi no aparece como fuente principal (pocos "
                   "municipios), así que el modelo no aprendió a reconocerla.")

    e1, e2 = st.columns(2)
    with e1:
        etq = list(mr["clases"])
        fig = px.imshow(mr["matriz_confusion"], x=etq, y=etq, text_auto=True, color_continuous_scale=C.AZULES,
                        title="Riesgo: aciertos y errores en la prueba",
                        labels=dict(x="Lo que predijo", y="Lo que era", color="Municipios"))
        C.plot(fig, 400)
    with e2:
        etq = [C.MINI[f] for f in mf["clases"]]
        fig = px.imshow(mf["matriz_confusion"], x=etq, y=etq, text_auto=True, color_continuous_scale=C.AZULES,
                        title="Origen: aciertos y errores en la prueba",
                        labels=dict(x="Lo que predijo", y="Lo que era", color="Municipios"))
        C.plot(fig, 400)

    def legible(v):
        if v == "log_total":
            return "Emisión total de gases"
        tipo, g = v.split("_", 1)
        return f"% de {C.CORTO[g]} en la mezcla" if tipo == "pct" else f"Cantidad de {C.CORTO[g]}"

    e3, e4 = st.columns(2)
    for col, m, titulo, color in [(e3, mr, "Riesgo: importancia de las variables", C.COLORES["Fuentes de área"]),
                                  (e4, mf, "Origen: importancia de las variables", C.COLORES["Fuentes de área"])]:
        with col:
            imp = pd.Series(m["importancias"]).head(8)[::-1]
            fig = px.bar(x=imp.values * 100, y=[legible(v) for v in imp.index], orientation="h", title=titulo,
                         labels={"x": "Importancia (%)", "y": ""}, color_discrete_sequence=[color])
            C.plot(fig, 380)

    st.markdown("""
##### Simulador y explicaciones
- **Simulador por fuente:** cambia en % todo lo que emite una fuente; los 5 gases de esa fuente se mueven juntos.
- **Simulador por gas:** modifica un gas a la vez. Sirve para explorar, aunque ninguna política real modifica un solo gas.
- **Factores que explican la estimación:** para cada gas se reemplaza su cantidad por la del municipio típico del país
  (la mediana) y se mide cuánto cambia la probabilidad.
- **Aviso de extrapolación:** si un gas queda fuera del rango de los municipios de entrenamiento (percentiles 1 a 99),
  la plataforma lo indica, porque en esa zona la estimación es menos confiable.
""")

# ──────────────────────────── Limitaciones ────────────────────────────
with t4:
    st.markdown(f"""
- Emisiones no son calidad del aire. La plataforma mide toneladas emitidas, no la concentración de PM2.5 que
  respira la gente. El viento, el relieve y el clima pueden llevar la contaminación de un municipio a otro.
  Las concentraciones medidas pueden consultarse en el [SINAICA](https://sinaica.inecc.gob.mx/).
- Datos de {ANIO}. El inventario es de {ANIO} y la población de 2020; no muestra tendencias ni cambios recientes.
- Municipios que faltan. El archivo publicado no incluye 4 municipios cuyo nombre contiene «Nacional» (por
  ejemplo, Dolores Hidalgo Cuna de la Independencia Nacional y Santiago Pinotepa Nacional), ni los creados después
  de {ANIO} (como Seybaplaya, Eldorado o Ñuu Savi).
- El riesgo es relativo. «Alto» significa estar en el tercio de municipios que más PM2.5 emite, no superar un
  límite de salud.
- El modelo aprende del tamaño. Los municipios que emiten mucho de un gas emiten mucho de todos; por eso una
  regla simple con CO ya acierta el {mr.get('regla_simple', {}).get('accuracy_cv', 0):.0%}.
- La IA puede equivocarse. Las recomendaciones generadas con Groq son un punto de partida y deben revisarse antes de utilizarse.
""")

# ──────────────────────────── Fuentes ────────────────────────────
with t5:
    st.markdown(f"""
| Dato | Fuente | Licencia |
|---|---|---|
| Emisiones por municipio y fuente, {ANIO} | {FUENTE_DATOS['institucion']}, [datos.gob.mx]({FUENTE_DATOS['url']}) | {FUENTE_DATOS['licencia']} |
| Población 2020 | {C.INEGI['estadistica']} | [Términos de libre uso de INEGI](https://www.inegi.org.mx/inegi/terminos.html) |
| Límites y superficie municipal | {C.INEGI['vectorial']}, [API del Catálogo Único]({C.INEGI['url']}) | [Términos de libre uso de INEGI](https://www.inegi.org.mx/inegi/terminos.html) |
| Mapa base | © OpenStreetMap contributors, © CARTO | ODbL / CARTO |
| Recomendaciones | Modelos de lenguaje en Groq, elegidos automáticamente | Según los términos de Groq |

**Cómo citar:** {C.PROYECTO['nombre']} ({C.autores()}), con datos de {FUENTE_DATOS['institucion']},
*{FUENTE_DATOS['titulo']}*, e INEGI, Censo de Población y Vivienda 2020.
""")

# ──────────────────────────── Exportar PDF ────────────────────────────
c, ch = paq["cortes_pm25"], C.cortes_por_habitante()
CM = 28.35


def _fila_pdf(m, nombre):
    rs = m.get("regla_simple", {})
    return [nombre, f"{m['accuracy']:.1%}", f"{m.get('cv_media', 0):.1%} ± {m.get('cv_std', 0):.1%}",
            f"{m.get('balanced_accuracy', 0):.1%}", f"{m['linea_base']:.1%}",
            f"{rs.get('accuracy_cv', 0):.1%} ({rs.get('variable', '—')})"]


ctx_met = {
    "proyecto": C.PROYECTO, "fuentes": C.FUENTES_PDF,
    "subtitulo": f"Inventario de emisiones {ANIO} (SEMARNAT) · Censo 2020 y Marco Geoestadístico (INEGI)",
    "secciones": [
        ("Datos", [
            f"<b>Emisiones.</b> {FUENTE_DATOS['institucion']}, {FUENTE_DATOS['titulo']}, publicado en datos.gob.mx "
            f"(categoría Medio ambiente). Última actualización de los datos: {FUENTE_DATOS['actualizacion']}.",
            f"- {len(df):,} filas: una por municipio y tipo de fuente, con 7 contaminantes en toneladas emitidas en {ANIO}.",
            f"- {len(TOT):,} municipios de las 32 entidades y 5 tipos de fuente: fijas, de área, móviles carreteras, "
            "móviles que no circulan por carretera y naturales.",
            "- Es una estimación anual construida con factores de emisión y datos de actividad, no una medición de "
            "estaciones de monitoreo.",
            f"<b>Población, superficie y límites.</b> {C.INEGI['estadistica']}; {C.INEGI['vectorial']}. Los municipios "
            f"se enlazaron por nombre ({TOT['cvegeo'].notna().sum():,} de {len(TOT):,}); 8 casos se revisaron a mano.",
            "<b>Limpieza.</b> Se elimina la columna Entidad (duplicada), los vacíos se toman como 0 y se agrupa por "
            "municipio.",
        ]),
        ("Indicadores", [
            ("tabla", [["Indicador", "Cálculo"],
                       ["Nivel de riesgo por PM2.5", f"Tercil nacional de toneladas: bajo hasta {c[1]:,.0f} t, medio "
                                                     f"hasta {c[2]:,.0f} t, alto por encima"],
                       ["PM2.5 por habitante", f"t × 1,000 ÷ población 2020; niveles por tercil: bajo hasta "
                                               f"{ch[0]:.1f} kg, medio hasta {ch[1]:.1f} kg"],
                       ["PM2.5 por km²", "Toneladas de PM2.5 ÷ superficie municipal"],
                       ["Fuente principal", "Tipo de fuente con más toneladas, sumando los 7 contaminantes"],
                       ["Origen del PM2.5", "Tipo de fuente con más toneladas de PM2.5"]],
             [4.5 * CM, 13.1 * CM]),
            "Las toneladas totales favorecen que los municipios grandes ocupen los primeros lugares: las 10 ciudades "
            "más pobladas tienen nivel alto por toneladas y nivel bajo por habitante. Por ello se presentan las tres "
            "medidas.",
        ]),
        ("Modelos", [
            "Dos bosques aleatorios (Random Forest, 400 árboles, clases balanceadas). Entradas: SO2, CO, NOx, COV y NH3 "
            "convertidos en 11 variables (cantidad en escala logarítmica, porcentaje de la mezcla y total). PM10 y "
            "PM2.5 no se usan como entrada. Evaluación con 20% de municipios no utilizados en el entrenamiento y "
            "validación cruzada de 5 particiones.",
            ("tabla", [["Modelo", "Prueba 20%", "Validación cruzada", "Precisión balanceada", "Clase más común",
                        "Regla simple"], _fila_pdf(mr, "Riesgo por PM2.5"), _fila_pdf(mf, "Fuente principal")],
             [3.4 * CM, 2.2 * CM, 3.2 * CM, 2.8 * CM, 2.6 * CM, 3.4 * CM], 1),
            f"Un árbol de decisión de dos niveles que solo considera el CO acierta el "
            f"{mr.get('regla_simple', {}).get('accuracy_cv', 0):.0%} del riesgo; el bosque aleatorio agrega unos "
            f"{(mr.get('cv_media', 0) - mr.get('regla_simple', {}).get('accuracy_cv', 0)) * 100:.0f} puntos.",
            ("tabla", [["Clase (riesgo)", "Precisión", "Cobertura", "F1"]] +
             [[k, f"{v['precision']:.0%}", f"{v['recall']:.0%}", f"{v['f1-score']:.0%}"]
              for k, v in mr.get("por_clase", {}).items()], [5 * CM, 4 * CM, 4 * CM, 4.6 * CM], 1),
            ("tabla", [["Clase (fuente)", "Precisión", "Cobertura", "F1"]] +
             [[C.MINI[k], f"{v['precision']:.0%}", f"{v['recall']:.0%}", f"{v['f1-score']:.0%}"]
              for k, v in mf.get("por_clase", {}).items()], [5 * CM, 4 * CM, 4 * CM, 4.6 * CM], 1),
            "- Simulador por fuente: cambia en porcentaje todo lo que emite una fuente.",
            "- Simulador por gas: modifica un gas a la vez.",
            "- Factores que explican la estimación: cambio en la probabilidad al sustituir cada gas por la mediana "
            "nacional.",
            "- Aviso de extrapolación: se muestra cuando un gas queda fuera de los percentiles 1 a 99 del entrenamiento.",
        ]),
        ("Limitaciones", [
            "- Emisiones no equivalen a calidad del aire: se miden toneladas emitidas, no concentraciones. Las "
            "concentraciones medidas se publican en el SINAICA.",
            f"- El inventario corresponde a {ANIO} y la población a 2020; no hay tendencias.",
            "- El archivo publicado no incluye 4 municipios cuyo nombre contiene «Nacional» ni los creados después "
            f"de {ANIO}.",
            "- El nivel de riesgo es relativo al resto del país; no indica que se supere un límite de salud.",
            "- El modelo aprende en buena medida del tamaño del municipio.",
            "- Las recomendaciones generadas con IA deben revisarse antes de utilizarse.",
        ]),
        ("Fuentes y licencias", [
            ("tabla", [["Dato", "Fuente", "Licencia"],
                       [f"Emisiones {ANIO}", f"{FUENTE_DATOS['institucion']}, datos.gob.mx", FUENTE_DATOS["licencia"]],
                       ["Población 2020", C.INEGI["estadistica"], "Términos de libre uso de INEGI"],
                       ["Límites municipales", C.INEGI["vectorial"], "Términos de libre uso de INEGI"],
                       ["Mapa base (en línea)", "OpenStreetMap, CARTO", "ODbL / CARTO"]],
             [4 * CM, 8.6 * CM, 5 * CM]),
            f"<b>Cómo citar:</b> {C.PROYECTO['nombre']} ({C.autores()}), con datos de {FUENTE_DATOS['institucion']}, "
            f"{FUENTE_DATOS['titulo']}, e INEGI, Censo de Población y Vivienda 2020.",
        ]),
    ],
}
with caja_pdf:
    C.boton_pdf(lambda: pdfs.pdf_metodologia(ctx_met), "metodologia_huella_quimica.pdf", key="pdf_metodologia")

C.pie_de_pagina()
