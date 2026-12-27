import streamlit as st
from pathlib import Path

from services.data_loader import (
    load_halte,
    load_routes,
    load_populasi,
    load_permukiman
)

from services.analysis import run_coverage_analysis


# ============================================================
# CONFIG
# ============================================================

st.set_page_config(
    page_title="Public Transport Coverage",
    page_icon="🚌",
    layout="wide"
)

BASE_DIR = Path(__file__).resolve().parent


# ============================================================
# LOAD DATA
# ============================================================

halte = load_halte(
    BASE_DIR / "data/halte.csv"
)

routes = load_routes(
    BASE_DIR / "data/rute.csv"
)

populasi = load_populasi(
    BASE_DIR / "data/populasi.csv"
)

permukiman = load_permukiman(
    BASE_DIR / "data/permukiman.geojson"
)


# ============================================================
# TITLE
# ============================================================

st.title("🚌 Public Transport Coverage")
st.caption(
    "Analisis cakupan transportasi publik DKI Jakarta"
)


# ============================================================
# SIDEBAR FILTER
# ============================================================

st.sidebar.header("Filter Analisis")

wilayah_list = sorted(
    permukiman["wilayah"]
    .dropna()
    .astype(str)
    .unique()
    .tolist()
)

wilayah = st.sidebar.selectbox(
    "Wilayah",
    ["Semua"] + wilayah_list
)

radius = st.sidebar.selectbox(
    "Radius Cakupan (meter)",
    [500, 1000, 1500, 2000],
    index=1
)

status = st.sidebar.selectbox(
    "Status Cakupan",
    [
        "Semua",
        "Tidak Terlayani",
        "Cakupan Rendah",
        "Cakupan Sedang",
        "Cakupan Tinggi"
    ]
)

min_frequency = st.sidebar.number_input(
    "Minimum Frekuensi",
    min_value=0.0,
    value=0.0
)


# ============================================================
# RUN ANALYSIS
# ============================================================

result, kpi = run_coverage_analysis(
    halte=halte,
    routes=routes,
    populasi=populasi,
    permukiman=permukiman,
    radius=radius
)


# ============================================================
# FILTER RESULT
# ============================================================

if wilayah != "Semua":
    result = result[
        result["wilayah"] == wilayah
    ]

if status != "Semua":
    result = result[
        result["status"] == status
    ]

if "frekuensi" in result.columns:
    result = result[
        result["frekuensi"] >= min_frequency
    ]


# ============================================================
# KPI
# ============================================================

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        "Total Wilayah",
        len(result)
    )

with col2:
    st.metric(
        "Radius",
        f"{radius} m"
    )

with col3:
    if "persentase_cakupan" in result.columns:
        st.metric(
            "Rata-rata Cakupan",
            f"{result['persentase_cakupan'].mean():.2f}%"
        )

with col4:
    if "frekuensi" in result.columns:
        st.metric(
            "Rata-rata Frekuensi",
            f"{result['frekuensi'].mean():.2f}"
        )


# ============================================================
# TABLE
# ============================================================

st.subheader("Hasil Analisis")

display_result = result.drop(
    columns=[
        "geometry",
        "geometry_coverage"
    ],
    errors="ignore"
)

st.dataframe(
    display_result,
    use_container_width=True
)
