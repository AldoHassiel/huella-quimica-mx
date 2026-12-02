"""Entrena los dos modelos del proyecto y los exporta en model/modelo.pkl.

1. Riesgo: nivel de PM2.5 del municipio (Bajo / Medio / Alto) a partir de sus emisiones de gases.
2. Fuente: de dónde viene principalmente la contaminación del municipio, a partir de los mismos gases.

Además de la precisión en la prueba 80/20, guarda métricas para juzgar el modelo con honestidad:
validación cruzada de 5 particiones, precisión balanceada, resultados por clase y una «regla simple»
(un árbol de 2 niveles con un solo dato) para comparar contra algo mejor que el azar.

Uso:  python train.py
"""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, classification_report,
                             confusion_matrix)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.tree import DecisionTreeClassifier

from features import ANIO, NIVELES, cargar_datos, construir_features, tabla_municipios

BASE = Path(__file__).parent
DATA = BASE / "data" / "emisiones_municipio.csv"
OUT = BASE / "model"
SEMILLA = 42


def nuevo_modelo():
    return RandomForestClassifier(n_estimators=400, min_samples_leaf=2, class_weight="balanced",
                                  random_state=SEMILLA, n_jobs=-1)


def regla_simple(X, y, cv):
    """Mejor árbol de 2 niveles que usa un solo dato: la vara con la que se mide al modelo."""
    mejor = max(
        ((c, cross_val_score(DecisionTreeClassifier(max_depth=2, random_state=SEMILLA), X[[c]], y, cv=cv).mean())
         for c in X.columns),
        key=lambda t: t[1],
    )
    return {"variable": mejor[0], "accuracy_cv": round(float(mejor[1]), 4)}


def entrenar(nombre, X, y, clases):
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=SEMILLA, stratify=y)
    modelo = nuevo_modelo().fit(X_tr, y_tr)
    pred = modelo.predict(X_te)
    acc = accuracy_score(y_te, pred)
    base = y_te.value_counts(normalize=True).max()

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEMILLA)
    cv_scores = cross_val_score(nuevo_modelo(), X, y, cv=cv)
    simple = regla_simple(X, y, cv)
    reporte = classification_report(y_te, pred, labels=clases, output_dict=True, zero_division=0)

    print(f"\n=== {nombre} ===")
    print(f"accuracy (prueba 20%): {acc:.4f}   línea base (clase más común): {base:.4f}")
    print(f"validación cruzada 5 particiones: {cv_scores.mean():.4f} ± {cv_scores.std():.4f}")
    print(f"regla simple ({simple['variable']}): {simple['accuracy_cv']:.4f}")
    print(classification_report(y_te, pred, labels=clases, digits=3, zero_division=0))

    metricas = {
        "accuracy": round(float(acc), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_te, pred)), 4),
        "linea_base": round(float(base), 4),
        "cv_media": round(float(cv_scores.mean()), 4),
        "cv_std": round(float(cv_scores.std()), 4),
        "cv_scores": [round(float(s), 4) for s in cv_scores],
        "regla_simple": simple,
        "n_train": int(len(X_tr)),
        "n_test": int(len(X_te)),
        "clases": clases,
        "soporte_total": {c: int((y == c).sum()) for c in clases},
        "por_clase": {c: {k: round(float(reporte[c][k]), 4) for k in ("precision", "recall", "f1-score", "support")}
                      for c in clases},
        "matriz_confusion": confusion_matrix(y_te, pred, labels=clases).tolist(),
        "importancias": dict(sorted(zip(X.columns, map(float, modelo.feature_importances_)),
                                    key=lambda kv: kv[1], reverse=True)),
    }
    return modelo, metricas, X_tr


def main():
    df = cargar_datos(DATA)
    mun = tabla_municipios(df)
    X = construir_features(mun)
    print(f"Municipios: {len(mun):,}  •  inventario {ANIO}")

    # Riesgo: terciles nacionales de PM2.5 (toneladas/año)
    riesgo, cortes = pd.qcut(mun["PM_2_5"], 3, labels=NIVELES, retbins=True)
    print("Cortes de PM2.5 (t/año):", [round(c, 1) for c in cortes])
    m_riesgo, met_riesgo, X_tr = entrenar("Riesgo por PM2.5", X, riesgo.astype(str), NIVELES)

    fuentes = list(mun["fuente_principal"].value_counts().index)
    m_fuente, met_fuente, _ = entrenar("Fuente principal", X, mun["fuente_principal"], fuentes)

    # Rango de lo que el modelo vio al entrenar: sirve para avisar cuando un escenario sale de ahí.
    rango = {c: [float(np.percentile(X_tr[c], 1)), float(np.percentile(X_tr[c], 99))] for c in X.columns}

    OUT.mkdir(exist_ok=True)
    joblib.dump(
        {"riesgo": m_riesgo, "fuente": m_fuente, "features": list(X.columns),
         "cortes_pm25": [float(c) for c in cortes], "rango_entrenamiento": rango, "anio_datos": ANIO},
        OUT / "modelo.pkl", compress=3,
    )
    (OUT / "metricas.json").write_text(json.dumps(
        {"anio_datos": ANIO, "riesgo": met_riesgo, "fuente": met_fuente,
         "cortes_pm25": [float(c) for c in cortes], "rango_entrenamiento": rango},
        indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nModelos guardados en {OUT / 'modelo.pkl'}")


if __name__ == "__main__":
    main()
