"""Une el inventario de emisiones (SEMARNAT 2018) con los datos de INEGI de cada municipio.

Entrada:  data/inegi_municipios.json  (API gaia.inegi.org.mx: Censo 2020 y Marco Geoestadístico)
Salidas:  data/municipios_inegi.csv   (clave, población, superficie y centro de cada municipio del inventario)
          data/municipios.geojson     (límites simplificados para el mapa)

El inventario no trae la clave de INEGI, así que se empata por nombre de estado y de municipio,
sin acentos ni signos. Los pocos que no empatan quedan sin población y la app lo indica.

Uso:  python preparar_inegi.py
"""
import json
import re
import unicodedata
from pathlib import Path

import pandas as pd

from features import cargar_datos

BASE = Path(__file__).parent
DATA = BASE / "data"

# Nombres del inventario que no coinciden con el nombre oficial de INEGI.
ESTADOS = {"Coahuila": "Coahuila de Zaragoza", "Michoacán": "Michoacán de Ocampo",
           "Veracruz": "Veracruz de Ignacio de la Llave"}

# Municipios renombrados o escritos distinto, revisados a mano contra el catálogo de INEGI.
MANUAL = {
    ("Guanajuato", "San José Iturbide"): "11032",                     # San José de Iturbide
    ("Oaxaca", "Magdalena Apasco"): "20045",                          # Magdalena Apazco
    ("Oaxaca", "San Juan Mixtepec - Distrito 08 -"): "20208",
    ("Oaxaca", "San Juan Mixtepec - Distrito 26 -"): "20209",
    ("Oaxaca", "San Pedro Mixtepec - Distrito 22 -"): "20318",
    ("Oaxaca", "San Pedro Mixtepec - Distrito 26 -"): "20319",
    ("Quintana Roo", "Solidaridad"): "23008",                         # hoy Playa del Carmen
    ("Yucatán", "Tixpéhual"): "31095",                                # Tixpéual
}


def clave(texto: str) -> str:
    """Texto en minúsculas, sin acentos, signos ni espacios dobles, para comparar nombres."""
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z0-9 ]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def sin_articulos(texto: str) -> str:
    return re.sub(r"\b(de|del|la|las|los|el|y)\b", " ", texto).replace("  ", " ").strip()


def decodificar(cadena: str, factor: float = 1000.0):
    """Decodifica un anillo en formato polyline (lat, lon) a una lista de [lon, lat]."""
    puntos, i, lat, lon = [], 0, 0, 0
    while i < len(cadena):
        for eje in (0, 1):
            resultado, desplazamiento = 0, 0
            while True:
                b = ord(cadena[i]) - 63
                i += 1
                resultado |= (b & 0x1F) << desplazamiento
                desplazamiento += 5
                if b < 0x20:
                    break
            delta = ~(resultado >> 1) if resultado & 1 else resultado >> 1
            if eje == 0:
                lat += delta
            else:
                lon += delta
        puntos.append([round(lon / factor, 3), round(lat / factor, 3)])
    if puntos and puntos[0] != puntos[-1]:
        puntos.append(puntos[0])
    return puntos


def horario(anillo):
    area = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(anillo, anillo[1:]))
    return anillo[::-1] if area > 0 else anillo


def main():
    crudo = json.loads((DATA / "inegi_municipios.json").read_text(encoding="utf-8"))
    nombre_ent = {cve: nom for cve, nom, _ in crudo["entidades"]}
    inegi = pd.DataFrame([m[:6] for m in crudo["municipios"]],
                         columns=["cvegeo", "mun_inegi", "poblacion_2020", "superficie_km2", "lon", "lat"])
    inegi["estado_inegi"] = inegi["cvegeo"].str[:2].map(nombre_ent)
    inegi["k_est"] = inegi["estado_inegi"].map(clave)
    inegi["k_mun"] = inegi["mun_inegi"].map(clave)
    inegi["k_mun2"] = inegi["k_mun"].map(sin_articulos)

    emis = cargar_datos(DATA / "emisiones_municipio.csv")[["Entidad_federativa", "Municipio"]].drop_duplicates()
    emis["k_est"] = emis["Entidad_federativa"].replace(ESTADOS).map(clave)
    emis["k_mun"] = emis["Municipio"].map(clave)
    emis["k_mun2"] = emis["k_mun"].map(sin_articulos)

    # 1) nombre exacto normalizado; 2) sin artículos; 3) uno contiene al otro dentro del mismo estado.
    union = emis.merge(inegi, on=["k_est", "k_mun"], how="left", suffixes=("", "_i"))
    faltan = union["cvegeo"].isna()
    if faltan.any():
        segunda = emis[faltan.values].merge(inegi.drop(columns="k_mun"), on=["k_est", "k_mun2"], how="left")
        union.loc[faltan, segunda.columns.intersection(union.columns)] = segunda[
            segunda.columns.intersection(union.columns)].values
    usados = set(union["cvegeo"].dropna())
    for i in union.index[union["cvegeo"].isna()]:
        fila = union.loc[i]
        cand = inegi[(inegi["k_est"] == fila["k_est"]) & ~inegi["cvegeo"].isin(usados)
                     & inegi["k_mun2"].map(lambda k: k in fila["k_mun2"] or fila["k_mun2"] in k)]
        if len(cand) == 1:
            for c in ["cvegeo", "mun_inegi", "poblacion_2020", "superficie_km2", "lon", "lat"]:
                union.at[i, c] = cand.iloc[0][c]
            usados.add(cand.iloc[0]["cvegeo"])

    por_clave = inegi.set_index("cvegeo")
    for (est, mun), cve in MANUAL.items():
        i = union.index[(union["Entidad_federativa"] == est) & (union["Municipio"] == mun)]
        if len(i) and cve in por_clave.index:
            union.loc[i, "cvegeo"] = cve
            for c in ["mun_inegi", "poblacion_2020", "superficie_km2", "lon", "lat"]:
                union.loc[i, c] = por_clave.at[cve, c]

    sal = union[["Entidad_federativa", "Municipio", "cvegeo", "mun_inegi", "poblacion_2020", "superficie_km2",
                 "lon", "lat"]].copy()
    sal = sal.drop_duplicates(["Entidad_federativa", "Municipio"])
    sal.to_csv(DATA / "municipios_inegi.csv", index=False, encoding="utf-8")

    sin = sal[sal["cvegeo"].isna()]
    print(f"Empatados: {sal['cvegeo'].notna().sum():,} de {len(sal):,} municipios del inventario.")
    if len(sin):
        print("Sin empatar:", "; ".join(f"{m} ({e})" for e, m in sin[["Entidad_federativa", "Municipio"]].values))

    feats = []
    for m in crudo["municipios"]:
        cve, anillos = m[0], m[6]
        # Anillos en sentido horario: así los dibujan bien tanto el mapa con mosaicos como el mapa
        # geográfico de Plotly (d3), que interpreta el sentido contrario como «todo el mundo menos esto».
        poligonos = [[horario(decodificar(a))] for a in anillos]
        poligonos = [p for p in poligonos if len(p[0]) >= 4]
        feats.append({"type": "Feature", "properties": {"cvegeo": cve},
                      "geometry": {"type": "MultiPolygon", "coordinates": poligonos}})
    (DATA / "municipios.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")), encoding="utf-8")
    print(f"Mapa: {len(feats):,} municipios en data/municipios.geojson")


if __name__ == "__main__":
    main()
