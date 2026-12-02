"""Selector de tema claro / oscuro.

Streamlit no ofrece una función para cambiar el tema desde el código. Su menú guarda la elección en el
navegador (localStorage, clave «stActiveTheme-<ruta>-v2», valores "Light" / "Dark" / "System") y la lee al cargar
la página. Este botón escribe ese mismo valor para todas las páginas de la app y recarga, así que el cambio es
equivalente a elegirlo en el menú y se conserva entre visitas. Los dos temas se definen en .streamlit/config.toml.
"""
import json

import streamlit as st

PAGINAS = ["", "municipio", "comparar", "ranking", "metodologia", "acerca"]

CSS_OSCURO = """
<style>
.card .sub.malo {color: #eb6263;}
.card .sub.medio {color: #fbb315;}
.card .sub.bueno {color: #53c556;}
.kicker {color: #6aabf1;}
.aviso {background: rgba(242, 166, 0, .12);}
</style>
"""


def oscuro():
    try:
        return st.context.theme.type == "dark"
    except Exception:  # noqa: BLE001 — versiones sin st.context.theme
        return False


def _script(valor):
    paginas = json.dumps(PAGINAS)
    return f"""<script>
(function () {{
  const p = window.parent;
  const v = JSON.stringify({json.dumps(valor)});
  const actual = p.location.pathname;
  const pags = {paginas};
  const base = actual.replace(new RegExp("/(" + pags.filter(Boolean).join("|") + ")/?$"), "/").replace(/\\/?$/, "/");
  const rutas = new Set([actual]);
  pags.forEach(function (s) {{ rutas.add(base + s); }});
  rutas.forEach(function (r) {{ p.localStorage.setItem("stActiveTheme-" + r + "-v2", v); }});
  p.location.reload();
}})();
</script>"""


def selector():
    """Control «Claro | Oscuro» alineado a la derecha, arriba de cada página."""
    actual = "Oscuro" if oscuro() else "Claro"
    if actual == "Oscuro":
        st.markdown(CSS_OSCURO, unsafe_allow_html=True)
    _, col = st.columns([6, 1.2])
    eleccion = col.segmented_control("Tema", ["Claro", "Oscuro"], default=actual, key=f"tema_{actual}",
                                     label_visibility="collapsed")
    if eleccion and eleccion != actual:
        html = _script("Dark" if eleccion == "Oscuro" else "Light")
        if hasattr(st, "iframe"):
            st.iframe(html, height=1)
        else:  # versiones anteriores de Streamlit
            import streamlit.components.v1 as components
            components.html(html, height=0)
