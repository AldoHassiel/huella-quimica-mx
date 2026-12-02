# Huella Química MX: emisiones contaminantes por municipio en México

Proyecto final ISOF CLASS · Categoría **Medio ambiente** de [datos.gob.mx](https://www.datos.gob.mx/dataset/calidad_aire_emisiones_contaminantes).

Plataforma web que diagnostica los 2,459 municipios de México con datos oficiales: cuánto PM2.5 emiten (en total,
por habitante y por km²), de dónde viene, qué pasaría con distintas políticas y qué recomienda la IA para cada
público.

## Problema

Las partículas finas (PM2.5) son el contaminante más dañino para la salud respiratoria y cardiovascular.
Cada municipio necesita saber **cuánto emite** y **de dónde viene** su contaminación para elegir la política
correcta: verificación vehicular, inspección industrial, manejo agropecuario, etc.

## Datos

| Archivo | Contenido | Fuente |
|---|---|---|
| `data/emisiones_municipio.csv` | 10,521 filas: 2,459 municipios × 5 tipos de fuente, 7 contaminantes en toneladas emitidas en **2018** | SEMARNAT, *Inventario de emisiones de contaminantes atmosféricos por municipio y fuente, 2018*, datos.gob.mx (CC BY 4.0), actualizado el 10 de mayo de 2025 |
| `data/inegi_municipios.json` | Población 2020, superficie, centro y límites simplificados de 2,478 municipios | INEGI, Censo de Población y Vivienda 2020 y Marco Geoestadístico (dic. 2025), [API del Catálogo Único](https://www.inegi.org.mx/servicios/catalogounico/) |
| `data/municipios_inegi.csv` | Une cada municipio del inventario con su clave, población, superficie y centro | Generado por `preparar_inegi.py` |
| `data/municipios.geojson` | Límites municipales para el mapa | Generado por `preparar_inegi.py` |

- Se usa el CSV descargado (Base completa → CSV) y no el API de datos.gob.mx, para que la app y el modelo trabajen
  siempre con los mismos datos y no dependan de que el portal esté en línea.
- El inventario no trae la clave de INEGI: los municipios se enlazan **por nombre** (sin acentos ni signos) y 8
  casos se revisaron a mano. Se enlazan los 2,459 (125.6 millones de habitantes).
- El archivo publicado no incluye 4 municipios cuyo nombre contiene «Nacional» ni los creados después de 2018.

Limpieza (`features.py`): se quita la columna `Entidad` (repite a `Entidad_federativa`), los vacíos se toman como 0
(las fuentes naturales solo reportan NOx y COV) y se agrupa por municipio.

## Indicadores

| Indicador | Cálculo |
|---|---|
| Nivel de riesgo por PM2.5 | Tercil nacional de toneladas: Bajo ≤ 35 t, Medio ≤ 148 t, Alto > 148 t |
| PM2.5 por habitante | t × 1,000 ÷ población 2020 (kg/persona); niveles por tercil: Bajo ≤ 4.5 kg, Medio ≤ 7.0 kg |
| PM2.5 por km² | t ÷ superficie |
| Fuente principal / origen del PM2.5 | Tipo de fuente con más toneladas (todos los gases / solo PM2.5) |

## Modelos

Dos `RandomForestClassifier` (400 árboles, `class_weight="balanced"`). Entrada: 5 gases (SO₂, CO, NOx, COV, NH₃)
convertidos en 11 variables (`log1p` de cada uno, su % de la mezcla y el total). PM10 y PM2.5 **no** se usan como
entrada para que el modelo de riesgo no haga trampa.

| | Riesgo por PM2.5 | Fuente principal |
|---|---|---|
| Aciertos (prueba 20%) | **87.6%** | **87.4%** |
| Validación cruzada (5 particiones) | 87.0% ± 2.2% | 87.3% ± 0.9% |
| Adivinar la clase más común | 33.3% | 63.0% |
| Regla simple (árbol de 2 niveles, 1 dato) | 84.1% (CO) | 77.9% (% de COV) |

`train.py` guarda en `model/metricas.json` estas métricas, los resultados por clase, la matriz de confusión, las
importancias y el rango de entrenamiento (para avisar cuando el simulador extrapola).

## Plataforma (Streamlit + Groq)

Diseño claro e institucional: tipografía Inter, sin emojis, tono formal y una paleta de colores validada para
personas con daltonismo (`.streamlit/config.toml` y `core.py`). Menú superior con seis secciones; la consulta
queda en la URL (`?estado=…&municipio=…`) para compartirla.

| Sección | Contenido |
|---|---|
| **Inicio** | Buscador de municipio, cifras nacionales y mapa municipal (nivel de riesgo, total, por habitante, por km² y origen) |
| **Consulta por municipio** | Cuatro pestañas: *Diagnóstico* (indicadores, gráficas y ubicación), *Modelo y simulador* (escenarios por fuente o por gas, estimación, factores que la explican y aviso de extrapolación), *Recomendaciones* (Groq) y *Reporte y datos* (PDF y CSV) |
| **Comparación** | Hasta cuatro municipios lado a lado, con descarga |
| **Clasificación** | Orden por cualquier contaminante, por habitante o por km²; filtro por entidad y descarga |
| **Metodología** | Datos, indicadores, desempeño de los modelos, limitaciones, fuentes y licencias |
| **Acerca del proyecto** | Equipo, docente, contacto y créditos |

**Recomendaciones (Groq):** se elige automáticamente el mejor modelo de chat activo y, si falla, el siguiente. El
modelo recibe una lista de normas mexicanas verificadas para no inventar claves, responde en tono formal y sin
emojis, y cada respuesta se guarda 24 h. El texto se identifica siempre como generado automáticamente.

## Estructura

```
app.py              entrada: configuración, logo y menú
core.py             datos, predicción, explicación, mapas y componentes compartidos
features.py         limpieza y variables del modelo; año y fuente de los datos
ia.py               Groq: modelos, prompt y normas
reporte.py          reporte PDF (ReportLab)
paginas/            una página por archivo
train.py            entrena y guarda los modelos y métricas
preparar_inegi.py   une el inventario con INEGI y genera el mapa
assets/             logo e ícono
```

**Para completar:** llena `PROYECTO` en `core.py` (equipo, integrantes, contacto y repositorio).

## Ejecutar en local

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .streamlit\secrets.toml.example .streamlit\secrets.toml   # y poner tu GROQ_API_KEY
python train.py            # opcional: reentrena y regenera model/
python preparar_inegi.py   # opcional: regenera los datos de INEGI y el mapa
streamlit run app.py
```

Linux / Mac:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # y poner tu GROQ_API_KEY
python train.py && python preparar_inegi.py                  # opcional
streamlit run app.py
```

## Desplegar en Streamlit Community Cloud

1. Sube el repositorio a GitHub, incluyendo `data/`, `model/`, `assets/` y `paginas/`. `secrets.toml` queda fuera
   porque está en `.gitignore`.
2. En share.streamlit.io, crea una app nueva: elige el repo y el archivo `app.py`, y en *Advanced settings*
   selecciona Python 3.12.
3. En *Secrets*, pega: `GROQ_API_KEY = "gsk_..."`.

## Guion de la exposición (4 min)

1. **Categoría y dataset:** Medio ambiente; inventario de emisiones 2018 de SEMARNAT + población y mapa de INEGI.
2. **Mapa nacional:** cambiar el indicador de «toneladas» a «por habitante»: las grandes ciudades bajan y suben municipios
   pequeños con industria o quema de leña.
3. **Variables y precisión:** 5 gases como entrada; riesgo 87.6% y origen 87.4%, confirmados con validación cruzada.
4. **Demo en vivo:** Ahome, Sinaloa: riesgo Alto, vehículos como fuente principal, pero su PM2.5 viene sobre todo de
   fuentes de área. En la pestaña «Modelo y simulador», modo «Por fuente», quitar el 100% de los vehículos cambia el origen a industria y el
   riesgo sigue Alto: una sola medida no alcanza. Generar recomendaciones y descargar el reporte PDF.
