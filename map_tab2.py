"""
Mapa de España (península + Baleares) con tres niveles: Nacional, CCAA y Provincia.

Uso dentro de tu app.py:
    from mapa_tab import mostrar_mapa
    tab_circulos, tab_mapa = st.tabs(["Círculos", "Mapa"])
    with tab_mapa:
        mostrar_mapa()

También se puede probar solo:  streamlit run mapa_tab.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# =============================== CONFIGURACIÓN ===============================
RUTA_CSV = Path("./dat/Habits_Provincia_2024_25_26.csv")
SEPARADOR = ";"
DECIMAL = ","            # pon "." si tu CSV usa punto decimal

# Nombres de las columnas "fijas" del CSV (el resto de columnas numéricas son las variables)
COL_NIVEL = "nivel"      # Nacional / CCAA / Provincia
COL_CODIGO = "codigo"    # ESP / CCAA_09 / PROV_08 ...
COL_ANIO = "anio"

NIVEL_NACIONAL, NIVEL_CCAA, NIVEL_PROVINCIA = "Nacional", "CCAA", "Provincia"
NIVELES = [NIVEL_NACIONAL, NIVEL_CCAA, NIVEL_PROVINCIA]

# GeoJSON generados con preparar_geojson.py (el nivel Nacional pinta todas las provincias)
RUTA_GEO = {
    NIVEL_NACIONAL: Path("geo/provincias.geojson"),
    NIVEL_CCAA: Path("geo/ccaa.geojson"),
    NIVEL_PROVINCIA: Path("geo/provincias.geojson"),
}

# Variables donde un valor BAJO es lo bueno (mínimo = verde, máximo = rojo)
INVERTIDAS = ["Paro","Pobreza"]

UMBRAL_NACIONAL = 0.5    # % de variación por debajo del cual se considera "estable"
N_TRAMOS = 5
DECIMALES = 2

# Rojo intenso -> naranja -> amarillo (central) -> verde claro -> verde intenso
COLORES = ["#d7191c", "#fdae61", "#efc319", "#a6d96a", "#1a9641"]
COLOR_SIN_DATO = "#eff2ed"

# Vista del mapa: "white-bg" = solo polígonos (sin internet). Con "carto-positron" aparece mapa de fondo.
ESTILO_MAPA = "white-bg"
CENTRO_MAPA = {"lat": 39.8, "lon": -2.5}
ZOOM_MAPA = 5
ALTO_MAPA = 650
# ============================================================================


# ------------------------------------------------------------------ utilidades
def formatear(valor, decimales=DECIMALES, signo=False):
    """1234.5 -> '1.234,50' (formato español)."""
    texto = f"{valor:+,.{decimales}f}" if signo else f"{valor:,.{decimales}f}"
    return texto.replace(",", "§").replace(".", ",").replace("§", ".")


def clasificar(valores, invertida, n=N_TRAMOS):
    """
    Reparte los valores en n tramos de igual amplitud entre el mínimo y el máximo.
    Devuelve (índice de color 0..n-1 donde 0 = rojo intenso y n-1 = verde intenso, bordes de los tramos).
    """
    vmin, vmax = float(valores.min()), float(valores.max())
    if vmax == vmin:  # todos iguales: color central
        idx = pd.Series(n // 2, index=valores.index)
        bordes = np.full(n + 1, vmin)
    else:
        bordes = np.linspace(vmin, vmax, n + 1)
        idx = np.floor((valores - vmin) / (vmax - vmin) * n).clip(upper=n - 1).astype(int)
    if invertida:
        idx = (n - 1) - idx
    return idx, bordes


def etiquetas_tramos(bordes, invertida, n=N_TRAMOS):
    """Etiqueta 'desde – hasta' de cada color, ordenadas de rojo a verde."""
    etiquetas = []
    for color in range(n):
        tramo = (n - 1 - color) if invertida else color
        etiquetas.append(f"{formatear(bordes[tramo])} – {formatear(bordes[tramo + 1])}")
    return etiquetas


def variacion_nacional(df, variable, anio):
    """Devuelve (valor, valor año anterior, variación %) o None en lo que no se pueda calcular."""
    sub = df[df[COL_NIVEL] == NIVEL_NACIONAL].set_index(COL_ANIO)[variable].dropna()
    sub = sub[~sub.index.duplicated(keep="last")]
    actual = sub.get(anio)
    previo = sub.get(anio - 1)
    if actual is None:
        return None, None, None
    if previo is None or previo == 0:
        return float(actual), None, None
    return float(actual), float(previo), float((actual - previo) / abs(previo) * 100)


# ------------------------------------------------------------------------ carga
@st.cache_data
def cargar_datos(ruta, marca_tiempo):
    df = pd.read_csv(ruta, sep=SEPARADOR, decimal=DECIMAL, dtype=str, keep_default_na=True)
    df.columns = df.columns.str.strip()
    falta = [c for c in (COL_NIVEL, COL_CODIGO, COL_ANIO) if c not in df.columns]
    if falta:
        raise ValueError(f"Faltan columnas en el CSV: {falta}. Columnas encontradas: {list(df.columns)}")
    df[COL_NIVEL] = df[COL_NIVEL].str.strip()
    df[COL_CODIGO] = df[COL_CODIGO].str.strip()
    df[COL_ANIO] = pd.to_numeric(df[COL_ANIO]).astype(int)
    for col in df.columns.difference([COL_NIVEL, COL_CODIGO, COL_ANIO]):
        # el texto se convierte a número respetando el decimal configurado
        serie = df[col].str.strip()
        if DECIMAL != ".":
            serie = serie.str.replace(DECIMAL, ".", regex=False)
        df[col] = pd.to_numeric(serie, errors="coerce")
    return df


@st.cache_data
def cargar_geo(ruta, marca_tiempo):
    with open(ruta, encoding="utf-8") as f:
        geo = json.load(f)
    nombres = {ft["properties"]["codigo"]: ft["properties"]["nombre"] for ft in geo["features"]}
    return geo, nombres


# ------------------------------------------------------------------------ mapa
def construir_figura(geo, tabla, colores, titulo):
    """
    tabla: columnas codigo, cat (0 = sin dato, 1..n = colores en orden), texto (hover).
    Una sola traza con escala de color "escalonada": cada categoría = un color fijo.
    """
    paleta = [COLOR_SIN_DATO] + list(colores)
    n = len(paleta)
    escala = []
    for k, color in enumerate(paleta):
        escala += [[k / n, color], [(k + 1) / n, color]]

    fig = go.Figure(go.Choroplethmap(
        geojson=geo,
        featureidkey="properties.codigo",
        locations=tabla["codigo"],
        z=tabla["cat"],
        zmin=-0.5,
        zmax=n - 0.5,
        colorscale=escala,
        showscale=False,
        text=tabla["texto"],
        hovertemplate="%{text}<extra></extra>",
        marker_line_color="white",
        marker_line_width=0.8,
    ))
    fig.update_layout(
        title=dict(text=titulo, x=0.5),
        map=dict(style=ESTILO_MAPA, center=CENTRO_MAPA, zoom=ZOOM_MAPA),
        margin=dict(l=0, r=0, t=50, b=0),
        height=ALTO_MAPA,
    )
    return fig


def mostrar_leyenda(items):
    """items: lista de (color, texto). Leyenda en una sola línea bajo el mapa."""
    casillas = "".join(
        f'<span style="display:inline-block;width:14px;height:14px;background:{color};'
        f'border:1px solid #888;margin:0 6px 0 18px;vertical-align:middle"></span>{texto}'
        for color, texto in items
    )
    st.markdown(f"<div style='text-align:center;font-size:0.9rem'>{casillas}</div>",
                unsafe_allow_html=True)


def dibujar(fig):
    try:
        st.plotly_chart(fig, width="stretch")
    except TypeError:  # versiones antiguas de Streamlit
        st.plotly_chart(fig, use_container_width=True)


def mapa_nacional(df, geo, nombres, variable, anio):
    invertida = variable in INVERTIDAS
    valor, previo, var = variacion_nacional(df, variable, anio)
    codigos = list(nombres)

    if valor is None:
        st.warning(f"No hay dato nacional de «{variable}» para {anio}.")
        return
    if var is None:
        cat, texto = 0, f"<b>España</b><br>{variable}: {formatear(valor)}<br>Sin dato de {anio - 1} para comparar"
        titulo = f"España · {variable} {anio}: {formatear(valor)} (sin año anterior)"
    else:
        sube = var > UMBRAL_NACIONAL
        baja = var < -UMBRAL_NACIONAL
        if not sube and not baja:
            cat = 2                                  # central
        else:
            cat = 3 if (sube != invertida) else 1    # verde si "mejora", rojo si "empeora"
        texto = (f"<b>España</b><br>{variable}: {formatear(valor)}<br>"
                 f"Variación vs {anio - 1}: {formatear(var, signo=True)} %")
        titulo = f"España · {variable} {anio}: {formatear(valor)} ({formatear(var, signo=True)} % vs {anio - 1})"

    tabla = pd.DataFrame({"codigo": codigos, "cat": cat, "texto": texto})
    colores = [COLORES[0], COLORES[2], COLORES[4]]
    dibujar(construir_figura(geo, tabla, colores, titulo))

    u = formatear(UMBRAL_NACIONAL, 1)
    etiqueta_baja, etiqueta_sube = f"Disminuye (más de −{u} %)", f"Crece (más de +{u} %)"
    items = [
        (COLORES[0], etiqueta_sube if invertida else etiqueta_baja),
        (COLORES[2], f"Estable (±{u} %)"),
        (COLORES[4], etiqueta_baja if invertida else etiqueta_sube),
    ]
    if cat == 0:
        items.append((COLOR_SIN_DATO, "Sin año anterior"))
    mostrar_leyenda(items)


def mapa_relativo(df, geo, nombres, nivel, variable, anio):
    invertida = variable in INVERTIDAS
    datos = (df[(df[COL_NIVEL] == nivel) & (df[COL_ANIO] == anio)]
             .drop_duplicates(COL_CODIGO, keep="last")
             .set_index(COL_CODIGO)[variable].dropna())
    datos = datos[datos.index.isin(nombres)]
    if datos.empty:
        st.warning(f"No hay datos de «{variable}» para {nivel} en {anio}.")
        return

    idx, bordes = clasificar(datos, invertida)

    tabla = pd.DataFrame({"codigo": list(nombres)})
    tabla["cat"] = tabla["codigo"].map(idx + 1).fillna(0).astype(int)   # 0 = sin dato
    tabla["texto"] = [
        f"<b>{nombres[c]}</b><br>{variable}: {formatear(datos[c])}" if c in datos.index
        else f"<b>{nombres[c]}</b><br>Sin dato"
        for c in tabla["codigo"]
    ]
    titulo = f"{nivel} · {variable} {anio}"
    dibujar(construir_figura(geo, tabla, COLORES, titulo))

    items = list(zip(COLORES, etiquetas_tramos(bordes, invertida)))
    if (tabla["cat"] == 0).any():
        items.append((COLOR_SIN_DATO, "Sin dato"))
    mostrar_leyenda(items)
    if invertida:
        st.caption(f"En «{variable}» el valor más bajo es el verde (menos es mejor).")


# ------------------------------------------------------------------- principal
def mostrar_mapa():
    if not RUTA_CSV.exists():
        st.error(f"No encuentro «{RUTA_CSV}». Columnas esperadas: {COL_NIVEL}, {COL_CODIGO}, {COL_ANIO} "
                 "y una columna numérica por variable.")
        return
    try:
        df = cargar_datos(str(RUTA_CSV), RUTA_CSV.stat().st_mtime)
    except ValueError as error:
        st.error(str(error))
        return

    variables = [c for c in df.columns if c not in (COL_NIVEL, COL_CODIGO, COL_ANIO)]
    sin_numeros = [c for c in variables if df[c].notna().sum() == 0]
    if sin_numeros:
        st.error(f"Estas columnas no se leen como números: {sin_numeros}. Revisa SEPARADOR y DECIMAL en mapa_tab.py.")
        return

    with st.sidebar:
        st.sidebar.image("esp.png")
        nivel = st.pills(" 🌐 Nivel geográfico", NIVELES, default=NIVEL_NACIONAL, key="mapa_nivel")
        variable = st.selectbox(" 🔑 Variable", variables, key="mapa_variable")
        anios = sorted(int(a) for a in df.loc[df[COL_NIVEL] == nivel, COL_ANIO].unique())
        if not anios:
            st.warning(f"El CSV no tiene filas del nivel «{nivel}».")
            return
        anio = st.session_state.opcio

    ruta_geo = RUTA_GEO[nivel]
    if not ruta_geo.exists():
        st.error(f"No encuentro «{ruta_geo}». Ejecuta antes:  python preparar_geojson.py")
        return
    geo, nombres = cargar_geo(str(ruta_geo), ruta_geo.stat().st_mtime)

    if nivel == NIVEL_NACIONAL:
        mapa_nacional(df, geo, nombres, variable, anio)
    else:
        mapa_relativo(df, geo, nombres, nivel, variable, anio)


if __name__ == "__main__":
    st.set_page_config(page_title="Mapa de España", layout="wide")
    #st.write("Mapa de España")
    mostrar_mapa()
