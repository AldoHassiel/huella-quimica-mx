"""Limpieza y construcción de variables compartidas por train.py y app.py."""
import numpy as np
import pandas as pd

# Metadatos del recurso en datos.gob.mx (se muestran en la app y en el README).
FUENTE_DATOS = {
    "anio": 2018,
    "titulo": "Inventario de emisiones de contaminantes atmosféricos por municipio y fuente, 2018",
    "institucion": "SEMARNAT",
    "url": "https://www.datos.gob.mx/dataset/calidad_aire_emisiones_contaminantes",
    "licencia": "Creative Commons Attribution 4.0",
    "actualizacion": "10 de mayo de 2025",
}
ANIO = FUENTE_DATOS["anio"]

CONTAMINANTES = ["SO_2", "CO", "NOx", "COV", "PM_010", "PM_2_5", "NH_3"]

# Entradas de los modelos: los gases. PM10 y PM2.5 se dejan fuera porque el riesgo se define con PM2.5.
GASES = ["SO_2", "CO", "NOx", "COV", "NH_3"]

NOMBRES = {
    "SO_2": "SO₂ (dióxido de azufre)",
    "CO": "CO (monóxido de carbono)",
    "NOx": "NOx (óxidos de nitrógeno)",
    "COV": "COV (compuestos orgánicos volátiles)",
    "PM_010": "PM10 (partículas < 10 µm)",
    "PM_2_5": "PM2.5 (partículas < 2.5 µm)",
    "NH_3": "NH₃ (amoniaco)",
}

FUENTES = [
    "Fuentes fijas",
    "Fuentes de área",
    "Fuentes móviles carreteros",
    "Fuentes móviles que no circulan por carretera",
    "Fuentes naturales",
]

ETIQUETA_CORTA = {
    "Fuentes fijas": "Industria (fijas)",
    "Fuentes de área": "Área (hogares, comercio, agro)",
    "Fuentes móviles carreteros": "Vehículos carreteros",
    "Fuentes móviles que no circulan por carretera": "Maquinaria / no carreteros",
    "Fuentes naturales": "Naturales (vegetación y suelos)",
}

NIVELES = ["Bajo", "Medio", "Alto"]


def cargar_datos(ruta) -> pd.DataFrame:
    """Lee el CSV oficial y aplica la limpieza básica."""
    df = pd.read_csv(ruta, encoding="utf-8")
    df = df.drop(columns=["Entidad"], errors="ignore")  # duplicada e inconsistente
    for col in ["Entidad_federativa", "Municipio", "Tipo_de_Fuente"]:
        df[col] = df[col].astype(str).str.strip()
    df[CONTAMINANTES] = df[CONTAMINANTES].apply(pd.to_numeric, errors="coerce")
    df[CONTAMINANTES] = df[CONTAMINANTES].fillna(0).clip(lower=0)
    return df.drop_duplicates()


def tabla_municipios(df: pd.DataFrame) -> pd.DataFrame:
    """Una fila por municipio: emisiones totales y la fuente que más emite."""
    tot = df.groupby(["Entidad_federativa", "Municipio"])[CONTAMINANTES].sum()
    por_fuente = (
        df.assign(_t=df[CONTAMINANTES].sum(axis=1))
        .groupby(["Entidad_federativa", "Municipio", "Tipo_de_Fuente"])["_t"].sum()
        .unstack(fill_value=0)
    )
    tot["fuente_principal"] = por_fuente.idxmax(axis=1)
    return tot


def construir_features(df: pd.DataFrame) -> pd.DataFrame:
    """Convierte las toneladas de cada gas en magnitud (log) y composición (% del total)."""
    x = df[GASES].astype(float).clip(lower=0)
    total = x.sum(axis=1).replace(0, np.nan)
    feats = pd.DataFrame(index=df.index)
    for c in GASES:
        feats[f"log_{c}"] = np.log1p(x[c])
    for c in GASES:
        feats[f"pct_{c}"] = (x[c] / total).fillna(0)
    feats["log_total"] = np.log1p(x.sum(axis=1))
    return feats
