"""Entrena los dos modelos del proyecto y los exporta en model/modelo.pkl.

1. Riesgo: nivel de PM2.5 del municipio (Bajo / Medio / Alto) a partir de sus emisiones de gases.
2. Fuente: de dónde viene principalmente la contaminación del municipio, a partir de los mismos gases.

Uso:  python train.py
"""
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

from features import NIVELES, cargar_datos, construir_features, tabla_municipios

BASE = Path(__file__).parent
DATA = BASE / "data" / "emisiones_municipio.csv"
OUT = BASE / "model"


def entrenar(nombre, X, y, clases):
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    modelo = RandomForestClassifier(n_estimators=400, min_samples_leaf=2, class_weight="balanced",
                                    random_state=42, n_jobs=-1)
    modelo.fit(X_tr, y_tr)
    pred = modelo.predict(X_te)
    acc = accuracy_score(y_te, pred)
    base = y_te.value_counts(normalize=True).max()
    print(f"\n=== {nombre} ===")
    print(f"accuracy_score: {acc:.4f}   (línea base, adivinar la clase más común: {base:.4f})")
    print(classification_report(y_te, pred, digits=3, zero_division=0))
    metricas = {
        "accuracy": round(float(acc), 4),
        "linea_base": round(float(base), 4),
        "n_train": int(len(X_tr)),
        "n_test": int(len(X_te)),
        "clases": clases,
        "matriz_confusion": confusion_matrix(y_te, pred, labels=clases).tolist(),
        "importancias": dict(sorted(zip(X.columns, map(float, modelo.feature_importances_)),
                                    key=lambda kv: kv[1], reverse=True)),
    }
    return modelo, metricas


def main():
    df = cargar_datos(DATA)
    mun = tabla_municipios(df)
    X = construir_features(mun)
    print(f"Municipios: {len(mun):,}")

    # Riesgo: terciles nacionales de PM2.5 (toneladas/año)
    riesgo, cortes = pd.qcut(mun["PM_2_5"], 3, labels=NIVELES, retbins=True)
    print("Cortes de PM2.5 (t/año):", [round(c, 1) for c in cortes])
    m_riesgo, met_riesgo = entrenar("Riesgo por PM2.5", X, riesgo.astype(str), NIVELES)

    fuentes = [f for f in mun["fuente_principal"].value_counts().index]
    m_fuente, met_fuente = entrenar("Fuente principal", X, mun["fuente_principal"], fuentes)

    OUT.mkdir(exist_ok=True)
    joblib.dump(
        {"riesgo": m_riesgo, "fuente": m_fuente, "features": list(X.columns),
         "cortes_pm25": [float(c) for c in cortes]},
        OUT / "modelo.pkl", compress=3,
    )
    (OUT / "metricas.json").write_text(json.dumps(
        {"riesgo": met_riesgo, "fuente": met_fuente, "cortes_pm25": [float(c) for c in cortes]},
        indent=2, ensure_ascii=False))
    print(f"\nModelos guardados en {OUT / 'modelo.pkl'}")


if __name__ == "__main__":
    main()
