"""Matriz de círculos en Streamlit + Plotly.

Cada columna del CSV (A, B, C...) se dibuja como un círculo cuya ÁREA es
proporcional al valor de la fila elegida en el sidebar (INI, TOT, P1, P2, ...).

Ejecutar:  streamlit run app.py
"""
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ----------------------------------------------------------------------
# PARÁMETROS EDITABLES
# ----------------------------------------------------------------------

N_COLS = 6              # círculos por fila de la matriz
MAX_DIAMETER = 160      # diámetro (px) del círculo con el valor máximo
CELL_PAD = 50           # espacio libre (px) entre círculos máximos contiguos
ZERO_RING_DIAMETER = 16  # diámetro (px) del anillo que representa el valor 0
LABEL_MARGIN = 40       # alto (px) de las franjas de etiquetas (arriba y abajo)
LABEL_FONT_SIZE = 16

# El tamaño de las celdas se calcula a partir de MAX_DIAMETER, de modo que
# al agrandar los círculos la matriz crece con ellos y nada se recorta.
CELL_W = MAX_DIAMETER + CELL_PAD
CELL_H = MAX_DIAMETER + CELL_PAD

# 12 colores fijos y armónicos (uno por variable, en orden A -> L).
# Si hay más variables que colores, se reutilizan cíclicamente.
COLORS = [
    "#4F6FCB", "#8559C4", "#9D52B8", "#3B7FC4",
    "#C04C8C", "#CC5A5A", "#2FA3A0", "#3AA17E",
    "#6A62CC", "#2B8FB0", "#B14DA5", "#C85273",
]
# ------------------------Dades----------------------------------------------
@st.cache_data
def load_data() -> pd.DataFrame:
    df_all = pd.read_csv("./dat/Habits2026_1.csv", sep=";", decimal=",", encoding="utf-8")
    df = df_all.iloc[:, 7:19].copy()
    df.index = df_all["H00.03.01.00.00"]
    df.index.name = "option"
    mapeo = {
       "H02.03.01.00.01": "A",
       "H02.05.01.00.01": "B",
       "H02.05.02.00.01": "C",
       "H02.03.02.00.01": "D",
       "H02.07.01.00.01": "E",
       "H02.08.02.00.01": "F",
       "H02.02.01.00.01": "G",
       "H02.01.01.00.01": "H",
       "H02.04.01.00.01": "I", 
       "H02.02.02.00.01": "J", 
       "H02.06.01.00.01": "K", 
       "H02.08.01.00.01": "L", 
       }
    df = df.rename(columns=mapeo)
    df.loc["INI"] = 0.0833
    df.index = df.index.astype(str).str.strip()
    df.columns = df.columns.astype(str).str.strip()
    return df.apply(pd.to_numeric, errors="coerce")

# ---------------------Figura-------------------------------------------------
def build_figure(values: pd.Series) -> go.Figure:
    """Una sola figura con una cuadrícula de círculos alineados."""
    n = len(values)
    n_cols = min(N_COLS, n)
    n_rows = math.ceil(n / N_COLS)

    vmax = values.max(skipna=True)
    vmax = 0 if pd.isna(vmax) else vmax

    # Franjas de etiquetas: arriba siempre; abajo solo si hay más de una fila
    top_margin = LABEL_MARGIN
    bottom_margin = LABEL_MARGIN if n_rows > 1 else 0

    xs, ys, sizes, fills, line_colors, line_widths, custom = [], [], [], [], [], [], []
    annotations = []

    for i, (name, value) in enumerate(values.items()):
        row, col = divmod(i, N_COLS)
        x, y = col, (n_rows - 1) - row      # la fila 0 se dibuja arriba
        color = COLORS[i % len(COLORS)]

        # Etiqueta (siempre se dibuja, aunque el valor falte). Va en el margen
        # de la figura, alineada con su columna: la fila superior arriba y la
        # inferior abajo, con independencia del tamaño de los círculos.
        label = dict(
            x=x, xref="x", text=f"Holaggggggggggggggggggggggggggggggggggggggggggggggg<b>{name}</b>%{customdata[1]}", showarrow=False,
            font=dict(size=LABEL_FONT_SIZE, color=color),
        )
        if row == 0:                        # franja superior
            label.update(y=1, yref="paper", yanchor="bottom", yshift=8)
        elif row == n_rows - 1:             # franja inferior
            label.update(y=0, yref="paper", yanchor="top", yshift=-8)
        else:                               # filas intermedias (si hubiera más de 2)
            label.update(y=y, yref="y", yshift=-(MAX_DIAMETER / 2 + 12))
        annotations.append(label)

        if pd.isna(value):
            continue                        # sin dato: no se dibuja el círculo

        xs.append(x)
        ys.append(y)
        custom.append([name, value])

        if value <= 0 or vmax <= 0:
            # Valor 0 -> anillo hueco pequeño de tamaño fijo
            sizes.append(ZERO_RING_DIAMETER)
            fills.append("rgba(0,0,0,0)")
            line_colors.append(color)
            line_widths.append(2)
        else:
            # Área proporcional al valor  =>  diámetro ~ raíz cuadrada
            sizes.append(MAX_DIAMETER * math.sqrt(value / vmax))
            fills.append(color)
            line_colors.append(color)
            line_widths.append(0)

    fig = go.Figure(go.Scatter(
        x=xs, y=ys, mode="markers", customdata=custom,
        marker=dict(
            size=sizes, sizemode="diameter", color=fills,
            line=dict(color=line_colors, width=line_widths),
        ),
        hovertemplate="<b>%{customdata[0]}</b><br>Valor: %{customdata[1]}<extra></extra>",
        hoverlabel=dict(font_size=14),
    ))

    fig.update_layout(
        width=n_cols * CELL_W,
        height=n_rows * CELL_H + top_margin + bottom_margin,
        margin=dict(l=0, r=0, t=top_margin, b=bottom_margin),
        showlegend=False,
        annotations=annotations,
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        dragmode=False,
        xaxis=dict(range=[-0.5, n_cols - 0.5], visible=False, fixedrange=True),
        yaxis=dict(range=[-0.5, n_rows - 0.5], visible=False, fixedrange=True),
    )
    return fig

# --------------------------Mapa--------------------------------------------
def dib_typolo() -> None:
    
    df = load_data()

    st.sidebar.title("Projecte CIFO: Habits")
    st.sidebar.image("tipolo.png")
    option = st.sidebar.selectbox(" ✏️ Territorio", df.index.tolist(), index=71)

    col1, col2, col3 = st.columns([1,4,1])  # proporciones ajustables
    with col2:
        st.subheader(f"Tipologies de les families espanyoles per {option} any 2026 ")
    st.plotly_chart(
        build_figure(df.loc[option]),
        use_container_width=False,
        config={"displayModeBar": False},
        ) 
    st.text("Llegenda:  A->DINK joven,     B->Nido pequeños,     C->Nido Jóvenes,     D->DINK adultos,     E->Abuelos en casa,     F->Pareja jubilados,     G->Single joven,     H->Roommates,     I->Monoparental,   J->Single adulto,     K->Multinuclear,     L->Jubilado solo")
    csv = df.loc[option].to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")
    cola, colb, colc = st.columns([1,3,2])  # proporciones ajustables
    with colc:
        st.download_button(
            label="⬇️ Descarregar dades tipologies (CSV)",
            data=csv,
            file_name=f"Dades_tipolo_{option}.csv",
            mime="text/csv",
            key="dl_csv_tab1",
            )

if __name__ == "__main__":
    st.set_page_config(page_title="Matriz de círculos", layout="wide")
    dib_typolo()
