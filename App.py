from map_tab1 import dib_typolo
from map_tab2 import mostrar_mapa
from map_tab3 import maptab3
import streamlit as st
import pandas as pd

@st.cache_data
def cargar():
    data1 = pd.read_csv("./dat/COFOG_V1.zip", header=1, sep=";", encoding="utf-8", compression="zip")
    data2 = pd.read_csv("./dat/COFOG_V2.csv", header=1, sep=";", encoding="utf-8")

    for d in (data1, data2):
        d["%PIB"] = d["%PIB"].str.replace(",", ".", regex=False).astype(float)
        d["Millones euros"] = (
            d["Millones euros"].astype(str).str.replace(".", "", regex=False).astype(float)
        )
    return data1, data2

# ------------------------------------------------- Inici ------------------------
st.set_page_config(page_title="Tipologies HABITS", layout="wide")

pestanyes = st.tabs(
    ["💻 Intro", "📥 Tipologies", "🔍 GIS", "🧭 Impuestos"],
    key="pestanya_activa", on_change="rerun"
)
# ------------------------------- slider del temms compartit amb els TABS ----------
if pestanyes[3].open:
    min_l, max_l, default = 2014, 2024, 2020
    clau_slider = "slider_estret"
else:
    min_l, max_l, default = 2024, 2026, 2025
    clau_slider = "slider_ampli"

# Valor del slider inicial ---------------------------------------------------------
opcio = st.session_state.get(clau_slider, default)
st.session_state.opcio = opcio

# -------------------------------------------------------- Dades --------------------
data1, data2 = cargar()

data1_f = data1[(data1["Año"] == opcio) & (data1["ClasificaciónEconómica"] == "GASTO TOTAL")]
data11_f = data1_f[data1_f["CodClasificaciónFuncional"].str.contains("Total", na=False)]
data111_f = data11_f[~data11_f["Grupo funcional"].str.contains("Total", na=False)]

data2_f = data2[(data2["Año"] == opcio) & (data2["ClasificaciónEconómica"] == "GASTO TOTAL")
                & (data2["Grupo funcional"] != "Defensa")]
data22_f = data2_f[data2_f["CodClasificaciónFuncional"].str.contains("Total", na=False)]
data222_f = data22_f[~data22_f["Grupo funcional"].str.contains("Total", na=False)]

# ----------------------------------------------------- Pestanyes -------------------
with pestanyes[0]:
    st.title("Radiografía de la població espanyola en tipologies")
    st.image("tipolo.png", caption="Tipologies Habits", width=1000)

with pestanyes[1]:
    dib_typolo()

with pestanyes[2]:
    mostrar_mapa()

with pestanyes[3]:
    fig1, fig2 = maptab3(data111_f, data222_f)

    csv = data111_f.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")
    col1, col2 = st.columns([2, 1])
    with col1:
        st.subheader(f"Dades de las Administracions Públiques centrals any {opcio}")
    with col2:
        st.download_button("⬇️ Descarregar dades AAPP (.CSV)", data=csv,
                           file_name="Dades_AAPP.csv", mime="text/csv", key="dl_csv_tab3_1")
    st.plotly_chart(fig1, key="graf1")

    csv = data222_f.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")
    col1, col2 = st.columns([2, 1])
    with col1:
        st.subheader(f"Dades de les Comunitats Autonòmiques any {opcio}")
    with col2:
        st.download_button("⬇️ Descarregar dades CCAA (.CSV)", data=csv,
                           file_name="Dades_CCAA.csv", mime="text/csv", key="dl_csv_tab3_2")
    st.plotly_chart(fig2, key="graf2")

# ---- SLIDER (al final, per que quedi avall del sidebar) ----------------------------
st.sidebar.slider(
    "📌 Any:",
    min_value=min_l,
    max_value=max_l,
    value=default,
    key=clau_slider,
)
st.sidebar.caption(f" Rang anys: {min_l} – {max_l}")
