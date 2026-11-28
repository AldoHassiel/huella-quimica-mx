# 🌫️ Huella Química MX: ¿qué tan contaminado está el aire de tu municipio y de dónde viene?

Proyecto final ISOF CLASS · Categoría **Medio ambiente** de [datos.gob.mx](https://www.datos.gob.mx/dataset/calidad_aire_emisiones_contaminantes).

## Problema

Las partículas finas (PM2.5) son el contaminante más dañino para la salud respiratoria y cardiovascular.
Cada municipio necesita saber **qué tan expuesto está** y **de dónde viene** su contaminación para elegir
la política correcta: verificación vehicular, inspección industrial, manejo agropecuario, etc.

## Dataset

`data/emisiones_municipio.csv`: inventario de emisiones de SEMARNAT, 10,521 filas, que cubre los 2,459
municipios de las 32 entidades, con 5 tipos de fuente y 7 contaminantes en toneladas por año.

Limpieza (`features.py`):
- Se elimina la columna `Entidad`, que duplica a `Entidad_federativa` y no coincide en 563 filas.
- Los vacíos se rellenan con 0; las fuentes naturales solo reportan NOx y COV.
- Se agrupa por municipio: una fila por municipio con sus emisiones totales y la fuente que más emite.

## Modelos

Los dos son `RandomForestClassifier` (400 árboles, `class_weight="balanced"`), validados 80/20
estratificado sobre los 2,459 municipios.

| | Riesgo por PM2.5 | Fuente principal |
|---|---|---|
| y | `Bajo` / `Medio` / `Alto`: terciles nacionales de PM2.5 (≤ 35 t, ≤ 148 t, > 148 t al año) | Tipo de fuente que más emite (5 clases) |
| X | 5 gases (SO₂, CO, NOx, COV, NH₃) convertidos en 11 variables: `log1p` de cada uno, su % de la mezcla y el total | Las mismas |
| **accuracy_score** | **87.6%** (al azar sería 33%) | **87.4%** (adivinar la clase más común: 63%) |

PM10 y PM2.5 **no** se usan como entrada para que el modelo de riesgo no haga trampa: estima las
partículas a partir de los gases, igual que AireNL estimaba PM10 con otros contaminantes.

Ambos se exportan en `model/modelo.pkl`, y las métricas en `model/metricas.json`.

## App (Streamlit + Groq)

Tema oscuro por defecto. Es una sola página con los controles en la barra lateral:

- **Barra lateral:** entidad y municipio (por defecto Ahome, Sinaloa), el botón «🎲 Municipio al azar»
  y 5 sliders de emisiones de gases. Los sliders inician con los datos reales y se pueden mover para
  simular escenarios.
1. **🔮 Predicción:** tarjetas con el nivel de riesgo, la fuente principal y la precisión de los dos
   modelos. Barras con la probabilidad de cada nivel de riesgo y de cada fuente.
2. **📍 Perfil real del municipio:** PM2.5 anual, fuente que más emite, comparación con el estado y
   ranking nacional, con 2 gráficas.
3. **🇲🇽 Contexto nacional:** selector de contaminante, origen por fuente y top 12 de municipios.
4. **🤖 Groq:** el usuario elige el público objetivo y genera un diagnóstico, recomendaciones
   estratégicas, el impacto social e indicadores.
5. **📊 Los modelos** (desplegable): aciertos y errores, y qué datos pesan más.

**Detección dinámica de Groq:** la app consulta `client.models.list()`, descarta los modelos que no
son de chat y los ordena por preferencia. Usa el mejor automáticamente y, si falla, prueba con el
siguiente. El usuario nunca elige el modelo.

## Ejecutar en local

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # y poner tu GROQ_API_KEY
python train.py        # reentrena y regenera model/modelo.pkl (opcional, ya viene incluido)
streamlit run app.py
```

## Desplegar en Streamlit Community Cloud

1. Sube el repositorio a GitHub, incluyendo `data/` y `model/`. `secrets.toml` queda fuera porque
   está en `.gitignore`.
2. En share.streamlit.io, crea una app nueva: elige el repo y el archivo `app.py`, y en
   *Advanced settings* selecciona Python 3.12.
3. En *Secrets*, pega: `GROQ_API_KEY = "gsk_..."`.

## Guion de la exposición (4 min)

1. **Categoría y dataset:** Medio ambiente; inventario de emisiones de SEMARNAT para 2,459 municipios.
2. **Variables y precisión:** 5 gases como entrada; dos modelos, de riesgo (87.6%) y de origen (87.4%).
3. **Propuesta de Groq:** recomendaciones dirigidas a la fuente principal y al público elegido.
4. **Demo en vivo:** Ahome, Sinaloa sale con riesgo Alto y vehículos como fuente principal. Bajar el CO
   (menos vehículos) cambia el origen y reduce el riesgo. Al final, generar recomendaciones.
