"""Recomendaciones con Groq: detección dinámica del modelo activo y armado del prompt."""
import os

import streamlit as st

EXCLUIR = ("whisper", "tts", "guard", "playai", "orpheus", "distil", "compound", "prompt", "embed")
PREFERENCIA = ("llama-3.3-70b", "gpt-oss-120b", "llama-4", "gpt-oss", "llama", "qwen")

# Normas que la IA puede citar. Darle la lista evita que invente claves de normas que no existen.
NORMAS = """- NOM-025-SSA1-2021: límites de PM10 y PM2.5 en el aire ambiente para proteger la salud.
- NOM-041-SEMARNAT-2015: emisiones de vehículos a gasolina (base de la verificación vehicular).
- NOM-045-SEMARNAT-2017: opacidad del humo de vehículos a diésel.
- NOM-043-SEMARNAT-1993: partículas sólidas de fuentes fijas (industria).
- NOM-085-SEMARNAT-2011: emisiones de equipos de combustión de calentamiento indirecto.
- Programas de Gestión para Mejorar la Calidad del Aire (ProAire) de SEMARNAT y los estados."""

SISTEMA = ("Eres especialista en calidad del aire, salud ambiental y políticas públicas en México. Respondes en "
           "español formal, en tono técnico e institucional, con Markdown y viñetas concisas. No uses emojis. Usa encabezados de nivel 4 (####), nunca # ni ##. "
           "Solo citas normas de la lista que te dan; si ninguna aplica, no cites normas. No inventas cifras "
           "de concentración en el aire ni datos que no estén en el mensaje.")

PUBLICOS = ["Gobierno municipal", "Salud pública", "Industria y empresas", "Ciudadanía"]


def llave_groq():
    try:
        return st.secrets.get("GROQ_API_KEY") or os.environ.get("GROQ_API_KEY")
    except Exception:
        return os.environ.get("GROQ_API_KEY")


@st.cache_data(ttl=3600, show_spinner=False)
def modelos_groq(api_key):
    """Consulta los modelos de chat activos en Groq y los ordena por preferencia."""
    from groq import Groq

    ids = [m.id for m in Groq(api_key=api_key).models.list().data
           if getattr(m, "active", True) and not any(e in m.id.lower() for e in EXCLUIR)]
    return sorted(ids, key=lambda i: next((n for n, p in enumerate(PREFERENCIA) if p in i), 99))


@st.cache_data(ttl=24 * 3600, show_spinner=False)
def generar(api_key, prompt):
    """Usa el mejor modelo activo; si falla, prueba con el siguiente. Guarda la respuesta 24 h por prompt."""
    from groq import Groq

    client = Groq(api_key=api_key)
    ultimo_error = None
    for modelo_id in modelos_groq(api_key)[:4]:
        try:
            r = client.chat.completions.create(
                model=modelo_id, temperature=0.4, max_tokens=1200,
                messages=[{"role": "system", "content": SISTEMA}, {"role": "user", "content": prompt}])
            return r.choices[0].message.content, modelo_id
        except Exception as e:  # noqa: BLE001 — se prueba el siguiente modelo
            ultimo_error = e
    raise RuntimeError(ultimo_error or "Groq no devolvió modelos de chat activos.")


def armar_prompt(ctx):
    """ctx: diccionario con los datos del municipio ya formateados (lo arma la página del municipio)."""
    return f"""Dos modelos de Machine Learning (Random Forest) entrenados con el inventario oficial de emisiones
de SEMARNAT (año {ctx['anio']}) analizan el municipio de {ctx['mun']}, {ctx['estado']}. Los datos son toneladas
emitidas al año, no concentraciones medidas en el aire.

Población (Censo 2020): {ctx['poblacion']}. Superficie: {ctx['superficie']}.

Emisiones de gases evaluadas ({ctx['escenario']}):
{ctx['emisiones']}

Modelo de riesgo (acierta {ctx['acc_riesgo']:.0%} en municipios que no vio): riesgo **{ctx['nivel']}** por PM2.5
(probabilidades: {ctx['p_riesgo']}).
Modelo de origen (acierta {ctx['acc_fuente']:.0%}): la contaminación viene principalmente de **{ctx['fuente']}**
(probabilidades: {ctx['p_fuente']}).

Datos reales del municipio: {ctx['pm25']} de PM2.5 al año, {ctx['pm25_hab']} por habitante (nivel por habitante:
{ctx['nivel_hab']}), {ctx['ratio']:.1f} veces el promedio municipal del estado, lugar #{ctx['rank']} de {ctx['n']}
en el país.
Reparto de todas sus emisiones por fuente:
{ctx['reparto']}
Reparto de sus partículas finas PM2.5 por fuente:
{ctx['reparto_pm']}

Normas que puedes citar:
{NORMAS}

Dirigido a: {ctx['publico']}.
Entrega:
1. **Diagnóstico** (2-3 líneas): qué significa este nivel de riesgo y su origen para la salud de la población.
2. **5 recomendaciones estratégicas** concretas y viables para este público. Prioriza las fuentes que más PM2.5
   aportan, sin olvidar la fuente principal.
3. **Impacto social**: población más vulnerable (niñas y niños, adultos mayores, personas con asma) y beneficio esperado.
4. **Indicadores**: una o dos métricas medibles para dar seguimiento."""
