"""Huella Química MX: riesgo por partículas finas y origen de la contaminación de cada municipio.

Datos: SEMARNAT, inventario de emisiones por municipio (datos.gob.mx, categoría Medio ambiente)
Modelos: dos RandomForestClassifier (scikit-learn)
  1. Nivel de riesgo por PM2.5 (Bajo / Medio / Alto) a partir de las emisiones de gases
  2. Fuente principal de la contaminación a partir de los mismos gases
IA: Groq API con detección dinámica del modelo activo

Ejecutar:  streamlit run app.py
"""
import json
import math
import os
from html import escape
from pathlib import Path

import joblib
import pandas as pd
import plotly.express as px
import streamlit as st

from features import (
    CONTAMINANTES, ETIQUETA_CORTA, GASES, NIVELES, NOMBRES,
    cargar_datos, construir_features, tabla_municipios,
)

BASE = Path(__file__).parent
st.set_page_config(page_title="Huella Química MX", page_icon="🌫️", layout="wide")

MUN_DEFAULT = ("Sinaloa", "Ahome")

COLORES = {
    "Fuentes fijas": "#a78bfa",
    "Fuentes de área": "#34d399",
    "Fuentes móviles carreteros": "#f87171",
    "Fuentes móviles que no circulan por carretera": "#fbbf24",
    "Fuentes naturales": "#94a3b8",
}
COLORES_CORTOS = {ETIQUETA_CORTA[k]: v for k, v in COLORES.items()}
ICONO = {
    "Fuentes fijas": "🏭",
    "Fuentes de área": "🏘️",
    "Fuentes móviles carreteros": "🚗",
    "Fuentes móviles que no circulan por carretera": "🚜",
    "Fuentes naturales": "🌳",
}
MINI = {
    "Fuentes fijas": "Industria",
    "Fuentes de área": "Área",
    "Fuentes móviles carreteros": "Vehículos",
    "Fuentes móviles que no circulan por carretera": "Maquinaria",
    "Fuentes naturales": "Naturales",
}
ICONO_NIVEL = {"Bajo": "🟢", "Medio": "🟡", "Alto": "🔴"}
TONO_NIVEL = {"Bajo": "bueno", "Medio": "medio", "Alto": "malo"}
CORTO = {"SO_2": "SO₂", "CO": "CO", "NOx": "NOx", "COV": "COV", "PM_010": "PM10", "PM_2_5": "PM2.5", "NH_3": "NH₃"}


# ──────────────────────────── Carga ────────────────────────────
@st.cache_data
def cargar():
    df = cargar_datos(BASE / "data" / "emisiones_municipio.csv")
    tot = tabla_municipios(df)
    tot["TOTAL"] = tot[CONTAMINANTES].sum(axis=1)
    return df, tot


@st.cache_resource
def cargar_modelos():
    return joblib.load(BASE / "model" / "modelo.pkl")


@st.cache_data
def cargar_metricas():
    return json.loads((BASE / "model" / "metricas.json").read_text())


df, TOT = cargar()
paq = cargar_modelos()
MET = cargar_metricas()
CORTES = paq["cortes_pm25"]


def nivel_real(pm25):
    return NIVELES[0] if pm25 <= CORTES[1] else NIVELES[1] if pm25 <= CORTES[2] else NIVELES[2]


def fmt_t(v):
    if v >= 1_000_000:
        return f"{v/1_000_000:,.1f} M t"
    return f"{v:,.0f} t" if v >= 10 else f"{v:,.2f} t"


def plot(fig, h=360):
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=50, b=10),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, width="stretch", theme="streamlit")


# Tarjetas propias: misma altura en cada fila y textos que se acomodan en varias líneas en vez de cortarse.
st.markdown("""
<style>
.cards {display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 1rem; margin: .25rem 0 1.25rem;}
@media (max-width: 1100px) {.cards {grid-template-columns: repeat(2, minmax(0, 1fr));}}
.card {display: flex; flex-direction: column; gap: .3rem; padding: 1rem 1.15rem; border-radius: .75rem;
       border: 1px solid rgba(250, 250, 250, .12); background: rgba(255, 255, 255, .03);}
.card .lbl {font-size: .85rem; color: rgba(250, 250, 250, .6);}
.card .val {font-size: 1.7rem; font-weight: 600; line-height: 1.2; overflow-wrap: anywhere;}
.card .sub {margin-top: auto; padding-top: .2rem; font-size: .82rem; color: rgba(250, 250, 250, .55);}
.card .sub.malo {color: #f87171;}
.card .sub.medio {color: #fbbf24;}
.card .sub.bueno {color: #34d399;}
</style>
""", unsafe_allow_html=True)


def tarjetas(items):
    """items: lista de (etiqueta, valor, detalle, tono); tono = 'neutro' | 'bueno' | 'medio' | 'malo'."""
    html = "".join(
        f'<div class="card"><div class="lbl">{escape(str(l))}</div><div class="val">{escape(str(v))}</div>'
        f'<div class="sub {t}">{escape(str(d))}</div></div>'
        for l, v, d, t in items
    )
    st.markdown(f'<div class="cards">{html}</div>', unsafe_allow_html=True)


# ──────────────────────────── Barra lateral: controles ────────────────────────────
st.sidebar.title("🌫️ Huella Química MX")
st.sidebar.caption("Elige un municipio y mueve las emisiones para simular escenarios.")

estados = sorted(df["Entidad_federativa"].unique())

if st.sidebar.button("🎲 Municipio al azar", width="stretch"):
    e, m = TOT.sample(1).index[0]
    st.session_state.update(estado=e, mun=m)

st.sidebar.header("📍 Ubicación")
st.session_state.setdefault("estado", MUN_DEFAULT[0])
estado = st.sidebar.selectbox("Entidad federativa", estados, key="estado")

muns = sorted(df.loc[df["Entidad_federativa"] == estado, "Municipio"].unique())
if st.session_state.get("mun") not in muns:
    st.session_state["mun"] = MUN_DEFAULT[1] if MUN_DEFAULT[1] in muns else muns[0]
mun = st.sidebar.selectbox("Municipio", muns, key="mun")

real = TOT.loc[(estado, mun)]
sub = df[(df["Entidad_federativa"] == estado) & (df["Municipio"] == mun)]

st.sidebar.header("🧪 Emisiones anuales (toneladas)")
st.sidebar.caption("Inician con los datos reales del municipio. Súbelas o bájalas para ver cómo cambia la predicción.")
if st.sidebar.button("↺ Restablecer valores reales", width="stretch"):
    st.session_state["cargado_de"] = None

if st.session_state.get("cargado_de") != (estado, mun):
    for c in GASES:
        st.session_state[f"in_{c}"] = float(round(real[c], 1))
    st.session_state["cargado_de"] = (estado, mun)
    st.session_state.pop("reco", None)  # la recomendación anterior ya no aplica

valores = {}
for c in GASES:
    # El rango se adapta al municipio: hasta ~3 veces su valor real, redondeado a un número cómodo.
    tope = max(real[c] * 3, 10.0)
    mag = 10 ** math.floor(math.log10(tope))
    tope = float(math.ceil(tope / mag) * mag)
    st.session_state[f"in_{c}"] = min(st.session_state[f"in_{c}"], tope)
    valores[c] = st.sidebar.slider(NOMBRES[c], 0.0, tope, step=max(round(tope / 300, 1), 0.1),
                                   key=f"in_{c}", format="%.1f")

modificado = any(abs(valores[c] - round(real[c], 1)) > 1e-6 for c in GASES)

# ──────────────────────────── Predicción ────────────────────────────
X_in = construir_features(pd.DataFrame([valores]))[paq["features"]]
m_riesgo, m_fuente = paq["riesgo"], paq["fuente"]
p_riesgo = dict(zip(m_riesgo.classes_, m_riesgo.predict_proba(X_in)[0]))
p_fuente = dict(zip(m_fuente.classes_, m_fuente.predict_proba(X_in)[0]))
nivel = max(p_riesgo, key=p_riesgo.get)
fuente = max(p_fuente, key=p_fuente.get)

# ──────────────────────────── Encabezado ────────────────────────────
st.title("🌫️ ¿Qué tan contaminado está el aire de tu municipio y de dónde viene?")
st.caption(
    "Machine Learning con el inventario oficial de emisiones de SEMARNAT para los 2,459 municipios de México "
    "• datos.gob.mx, categoría Medio ambiente"
)

st.subheader(f"🔮 Predicción • {mun}, {estado}")
if modificado:
    st.caption("🧪 Escenario simulado: modificaste las emisiones reales. Usa «Restablecer valores reales» para volver.")

tarjetas([
    ("Riesgo por partículas finas (PM2.5)", f"{ICONO_NIVEL[nivel]} {nivel}",
     f"probabilidad {p_riesgo[nivel]:.0%}", TONO_NIVEL[nivel]),
    ("Fuente principal de la contaminación", f"{ICONO[fuente]} {MINI[fuente]}",
     f"probabilidad {p_fuente[fuente]:.0%}", "neutro"),
    ("Precisión del modelo de riesgo", f"{MET['riesgo']['accuracy']:.1%}", "aciertos en datos de prueba", "neutro"),
    ("Precisión del modelo de fuente", f"{MET['fuente']['accuracy']:.1%}", "aciertos en datos de prueba", "neutro"),
])

g1, g2 = st.columns(2, gap="large")
with g1:
    st.markdown("**¿Qué nivel de riesgo tiene el municipio?**")
    st.caption(f"Bajo: hasta {CORTES[1]:,.0f} t de PM2.5 al año • Medio: hasta {CORTES[2]:,.0f} t • "
               "Alto: más que eso. Cada nivel agrupa a un tercio de los municipios del país.")
    for n in reversed(NIVELES):
        st.progress(float(p_riesgo[n]), text=f"{ICONO_NIVEL[n]} {n}: **{p_riesgo[n]:.0%}**")
with g2:
    st.markdown("**¿De dónde viene principalmente la contaminación?**")
    st.caption("Cada fuente deja una mezcla de gases distinta: los vehículos mucho CO, la industria mucho SO₂, "
               "el campo mucho NH₃ y la vegetación mucho COV.")
    for f, p in sorted(p_fuente.items(), key=lambda t: -t[1]):
        st.progress(float(p), text=f"{ICONO[f]} {ETIQUETA_CORTA[f]}: **{p:.0%}**")

# ──────────────────────────── 2. Municipio ────────────────────────────
st.divider()
st.subheader(f"📍 Perfil real de emisiones de {mun}")

del_estado = TOT.loc[estado]
prom_est = del_estado[CONTAMINANTES].mean()
rank_nal = int(TOT["PM_2_5"].rank(ascending=False).loc[(estado, mun)])
por_fuente = sub.set_index("Tipo_de_Fuente")[CONTAMINANTES].sum(axis=1).sort_values(ascending=False)
fuente_ppal = por_fuente.index[0]
ratio_pm = real["PM_2_5"] / prom_est["PM_2_5"] if prom_est["PM_2_5"] else 0
n_real = nivel_real(real["PM_2_5"])

tarjetas([
    ("PM2.5 emitido al año", fmt_t(real["PM_2_5"]), f"{ICONO_NIVEL[n_real]} nivel {n_real} según el inventario",
     TONO_NIVEL[n_real]),
    ("Fuente que más emite", f"{ICONO[fuente_ppal]} {MINI[fuente_ppal]}",
     f"{por_fuente.iloc[0] / por_fuente.sum():.0%} de todas sus emisiones", "neutro"),
    ("PM2.5 vs. promedio estatal", f"{ratio_pm:.1f}×",
     "▲ por encima del promedio" if ratio_pm > 1 else "▼ por debajo del promedio",
     "malo" if ratio_pm > 1 else "bueno"),
    ("Ranking nacional de PM2.5", f"#{rank_nal:,}", f"de {len(TOT):,} municipios", "neutro"),
])

g3, g4 = st.columns(2)
with g3:
    largo = sub.melt(id_vars="Tipo_de_Fuente", value_vars=CONTAMINANTES, var_name="c", value_name="Toneladas")
    largo["Contaminante"] = largo["c"].map(CORTO)
    largo["Fuente"] = largo["Tipo_de_Fuente"].map(ETIQUETA_CORTA)
    fig = px.bar(largo, x="Contaminante", y="Toneladas", color="Fuente", color_discrete_map=COLORES_CORTOS,
                 title="¿Qué fuente emite cada contaminante? (t/año)")
    fig.update_layout(legend=dict(orientation="h", y=-0.2, title=None))
    plot(fig, 400)
with g4:
    comp = pd.DataFrame({
        "Contaminante": [CORTO[c] for c in CONTAMINANTES] * 2,
        "Toneladas": list(real[CONTAMINANTES]) + list(prom_est),
        "Serie": [mun] * 7 + [f"Promedio municipal de {estado}"] * 7,
    })
    fig = px.bar(comp, x="Contaminante", y="Toneladas", color="Serie", barmode="group", log_y=True,
                 title="Comparación con el promedio del estado (escala log)",
                 color_discrete_sequence=["#818cf8", "#475569"])
    fig.update_layout(legend=dict(orientation="h", y=-0.2, title=None))
    plot(fig, 400)

# ──────────────────────────── 3. Contexto nacional ────────────────────────────
st.divider()
h1, h2 = st.columns([3, 1])
h1.subheader("🇲🇽 Contexto nacional")
cont = h2.selectbox("Contaminante", CONTAMINANTES, index=CONTAMINANTES.index("PM_2_5"),
                    format_func=lambda c: NOMBRES[c], label_visibility="collapsed")

nac_fuente = df.groupby("Tipo_de_Fuente")[cont].sum()
nac_fuente = nac_fuente[nac_fuente > 0].sort_values(ascending=False)
nac_estado = df.groupby("Entidad_federativa")[cont].sum().sort_values(ascending=False)
top_mun = TOT[cont].sort_values(ascending=False)

tarjetas([
    (f"Total nacional de {CORTO[cont]}", fmt_t(nac_fuente.sum()), "toneladas al año", "neutro"),
    ("Fuente dominante en México", f"{ICONO[nac_fuente.index[0]]} {MINI[nac_fuente.index[0]]}",
     f"{nac_fuente.iloc[0] / nac_fuente.sum():.0%} del total", "neutro"),
    ("Estado con más emisión", nac_estado.index[0], f"{nac_estado.iloc[0] / nac_estado.sum():.1%} del país", "neutro"),
    ("Municipio con más emisión", top_mun.index[0][1], top_mun.index[0][0], "neutro"),
])

g5, g6 = st.columns([1, 1.5])
with g5:
    fig = px.pie(values=nac_fuente.values, names=[ETIQUETA_CORTA[i] for i in nac_fuente.index], hole=0.55,
                 color=[ETIQUETA_CORTA[i] for i in nac_fuente.index], color_discrete_map=COLORES_CORTOS,
                 title=f"Origen del {CORTO[cont]} en México")
    fig.update_layout(legend=dict(orientation="h", y=-0.1))
    plot(fig, 420)
with g6:
    top = top_mun.head(12).reset_index()
    top["Lugar"] = top["Municipio"] + ", " + top["Entidad_federativa"]
    top["Seleccionado"] = (top["Municipio"] == mun) & (top["Entidad_federativa"] == estado)
    fig = px.bar(top[::-1], x=cont, y="Lugar", orientation="h", title=f"Top 12 municipios por {CORTO[cont]} (t/año)",
                 color="Seleccionado", color_discrete_map={True: "#f87171", False: "#818cf8"})
    fig.update_layout(showlegend=False, yaxis_title=None, xaxis_title=None)
    plot(fig, 420)

# ──────────────────────────── 4. Groq ────────────────────────────
st.divider()
st.subheader("🤖 Recomendaciones estratégicas y de impacto social (Groq)")

EXCLUIR = ("whisper", "tts", "guard", "playai", "orpheus", "distil", "compound", "prompt", "embed")
PREFERENCIA = ("llama-3.3-70b", "gpt-oss-120b", "llama-4", "gpt-oss", "llama", "qwen")


@st.cache_data(ttl=3600, show_spinner=False)
def modelos_groq(api_key):
    """Detección dinámica: consulta los modelos de chat activos en Groq y los ordena por preferencia."""
    from groq import Groq

    ids = [m.id for m in Groq(api_key=api_key).models.list().data
           if getattr(m, "active", True) and not any(e in m.id.lower() for e in EXCLUIR)]
    return sorted(ids, key=lambda i: next((n for n, p in enumerate(PREFERENCIA) if p in i), 99))


def generar(api_key, prompt):
    """Usa el mejor modelo activo; si falla, prueba automáticamente con el siguiente."""
    from groq import Groq

    client = Groq(api_key=api_key)
    ultimo_error = None
    for modelo_id in modelos_groq(api_key)[:4]:
        try:
            r = client.chat.completions.create(
                model=modelo_id, temperature=0.5, max_tokens=1100,
                messages=[
                    {"role": "system", "content": "Eres especialista en calidad del aire, salud ambiental y "
                     "políticas públicas en México. Respondes en español, con Markdown y viñetas concisas. "
                     "Usa encabezados de nivel 4 (####), nunca # ni ##."},
                    {"role": "user", "content": prompt},
                ])
            return r.choices[0].message.content, modelo_id
        except Exception as e:
            ultimo_error = e
    raise RuntimeError(ultimo_error or "Groq no devolvió modelos de chat activos.")


try:
    api_key = st.secrets.get("GROQ_API_KEY") or os.environ.get("GROQ_API_KEY")
except Exception:
    api_key = os.environ.get("GROQ_API_KEY")

publico = st.radio(
    "¿A quién van dirigidas las recomendaciones?",
    ["🏛️ Gobierno municipal", "🏥 Salud pública", "🏭 Industria y empresas", "👨‍👩‍👧 Ciudadanía"],
    horizontal=True,
)

if not api_key:
    st.warning("Falta `GROQ_API_KEY` en `.streamlit/secrets.toml` (local) o en los *Secrets* de Streamlit Cloud.")
elif st.button("✨ Generar recomendaciones", type="primary"):
    emis = "\n".join(f"- {NOMBRES[c]}: {valores[c]:,.1f} t/año" for c in GASES)
    fuentes_txt = "\n".join(f"- {ETIQUETA_CORTA[f]}: {p:.0%}" for f, p in sorted(p_fuente.items(), key=lambda t: -t[1]))
    reparto = "\n".join(f"- {ETIQUETA_CORTA[f]}: {v / por_fuente.sum():.0%}" for f, v in por_fuente.items())
    prompt = f"""Dos modelos de Machine Learning (Random Forest) entrenados con el inventario oficial de emisiones
de SEMARNAT analizan el municipio de {mun}, {estado}.

Emisiones de gases evaluadas ({'escenario simulado' if modificado else 'datos reales del inventario'}):
{emis}

Resultado del modelo de riesgo (precisión {MET['riesgo']['accuracy']:.0%}): riesgo **{nivel}** por partículas finas PM2.5
(probabilidades: Bajo {p_riesgo['Bajo']:.0%}, Medio {p_riesgo['Medio']:.0%}, Alto {p_riesgo['Alto']:.0%}).

Resultado del modelo de origen (precisión {MET['fuente']['accuracy']:.0%}): la contaminación viene principalmente de
**{ETIQUETA_CORTA[fuente]}**. Probabilidades:
{fuentes_txt}

Datos reales del municipio: emite {real['PM_2_5']:,.0f} t de PM2.5 al año ({ratio_pm:.1f} veces el promedio municipal
del estado; lugar #{rank_nal} de {len(TOT)} en el país). Reparto real de sus emisiones por fuente:
{reparto}

Dirigido a: {publico.split(' ', 1)[1]}.
Entrega:
1. **Diagnóstico** (2-3 líneas): qué significa este nivel de riesgo y su origen para la salud de la población.
2. **5 recomendaciones estratégicas** concretas y viables para este público, enfocadas en la fuente principal,
   alineadas a normas mexicanas (NOM, ProAire) cuando aplique.
3. **Impacto social**: población más vulnerable (niñas y niños, adultos mayores, personas con asma) y beneficio esperado.
4. **Indicadores**: una métrica medible para dar seguimiento."""
    with st.spinner("Generando recomendaciones con IA…"):
        try:
            texto, usado = generar(api_key, prompt)
            st.session_state["reco"] = (texto, usado, (estado, mun), publico)
        except Exception as e:
            st.error(f"No se pudo generar con Groq: {e}")

if st.session_state.get("reco"):
    texto, usado, de, para = st.session_state["reco"]
    with st.container(border=True):
        st.markdown(texto)
        st.caption(f"Generado automáticamente con {usado} (modelo activo detectado en Groq) • "
                   f"{de[1]}, {de[0]} • {para}")

# ──────────────────────────── 5. Modelos ────────────────────────────
st.divider()


def legible(v):
    if v == "log_total":
        return "Emisión total de gases"
    tipo, c = v.split("_", 1)
    return f"% de {CORTO[c]} en la mezcla" if tipo == "pct" else f"Cantidad de {CORTO[c]}"


with st.expander("📊 ¿Cómo funcionan los modelos?"):
    mr, mf = MET["riesgo"], MET["fuente"]
    st.markdown(f"""
Ambos modelos son **bosques aleatorios (Random Forest)** entrenados con los {mr['n_train'] + mr['n_test']:,} municipios
del país. Se entrenaron con el 80% y se evaluaron con el 20% restante, que nunca vieron.

- **Qué usan para decidir:** las emisiones anuales de 5 gases (SO₂, CO, NOx, COV y NH₃): cuánto se emite de cada uno
  y qué porcentaje representa de la mezcla. Las partículas (PM10 y PM2.5) no se usan como entrada.
- **Modelo de riesgo:** estima si el municipio está en el tercio de **menor**, **medio** o **mayor** emisión de PM2.5
  del país. Acierta el **{mr['accuracy']:.1%}** de las veces (adivinando al azar sería 33%).
- **Modelo de origen:** estima qué tipo de fuente emite más en el municipio. Acierta el **{mf['accuracy']:.1%}**
  de las veces (adivinando siempre la fuente más común sería {mf['linea_base']:.0%}).
""")
    e1, e2 = st.columns(2)
    with e1:
        etq = [f"{ICONO_NIVEL[n]} {n}" for n in mr["clases"]]
        fig = px.imshow(mr["matriz_confusion"], x=etq, y=etq, text_auto=True, color_continuous_scale="Purples",
                        title="Riesgo: aciertos y errores en la prueba",
                        labels=dict(x="Lo que predijo", y="Lo que era", color="Municipios"))
        plot(fig, 400)
    with e2:
        imp = pd.Series(mr["importancias"]).head(8)[::-1]
        fig = px.bar(x=imp.values * 100, y=[legible(v) for v in imp.index], orientation="h",
                     title="Riesgo: ¿qué datos pesan más?",
                     labels={"x": "Importancia (%)", "y": ""}, color_discrete_sequence=["#818cf8"])
        plot(fig, 400)
    e3, e4 = st.columns(2)
    with e3:
        etq = [MINI[f] for f in mf["clases"]]
        fig = px.imshow(mf["matriz_confusion"], x=etq, y=etq, text_auto=True, color_continuous_scale="Purples",
                        title="Origen: aciertos y errores en la prueba",
                        labels=dict(x="Lo que predijo", y="Lo que era", color="Municipios"))
        plot(fig, 400)
    with e4:
        imp = pd.Series(mf["importancias"]).head(8)[::-1]
        fig = px.bar(x=imp.values * 100, y=[legible(v) for v in imp.index], orientation="h",
                     title="Origen: ¿qué datos pesan más?",
                     labels={"x": "Importancia (%)", "y": ""}, color_discrete_sequence=["#34d399"])
        plot(fig, 400)

st.caption("Fuente: SEMARNAT, Inventario de emisiones contaminantes por municipio • datos.gob.mx • "
           "Proyecto Final ISOF CLASS")
