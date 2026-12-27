
import streamlit as st
from pathlib import Path
import pandas as pd
import json

from services.data_loader import (
    load_halte,
    load_routes,
    load_populasi,
    load_permukiman
)

from services.analysis import (
    run_coverage_analysis,
    build_route_geojson
)


# ============================================================
# CONFIG
# ============================================================

st.set_page_config(
    page_title="Public Transport Coverage",
    page_icon="🚌",
    layout="wide"
)


# ============================================================
# BASE DIRECTORY
# ============================================================

BASE_DIR = Path(__file__).resolve().parent


# ============================================================
# LOAD DATA
# ============================================================

@st.cache_data
def load_all_data():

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

    return halte, routes, populasi, permukiman


try:

    halte, routes, populasi, permukiman = load_all_data()

except Exception as e:

    st.error("Gagal memuat data.")

    st.exception(e)

    st.stop()


# ============================================================
# HEADER
# ============================================================

st.title("🚌 Public Transport Coverage")

st.write(
    "Analisis cakupan transportasi publik berdasarkan "
    "radius pelayanan halte dan wilayah."
)


# ============================================================
# FILTER
# ============================================================

st.sidebar.header("Filter Analisis")


# Wilayah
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


# Radius
radius = st.sidebar.selectbox(
    "Radius Cakupan",
    [500, 1000, 1500, 2000],
    index=1,
    format_func=lambda x: f"{x:,} meter"
)


# Status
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


# Minimum frequency
min_frequency = st.sidebar.number_input(
    "Minimum Frekuensi",
    min_value=0.0,
    value=0.0,
    step=1.0
)


# ============================================================
# RUN ANALYSIS
# ============================================================

try:

    result, kpi = run_coverage_analysis(
        halte=halte,
        routes=routes,
        populasi=populasi,
        permukiman=permukiman,
        radius=radius
    )

except Exception as e:

    st.error("Gagal menjalankan analisis coverage.")

    st.exception(e)

    st.stop()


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

st.subheader("Ringkasan Analisis")


# Ambil KPI dari hasil analisis
# Jika struktur kpi berbeda, tetap tampilkan
# isi dictionary secara otomatis.

if isinstance(kpi, dict):

    kpi_items = list(kpi.items())

    columns = st.columns(
        min(len(kpi_items), 4)
    )

    for i, (key, value) in enumerate(kpi_items):

        with columns[i % 4]:

            label = str(key).replace(
                "_",
                " "
            ).title()

            st.metric(
                label,
                value
            )

else:

    col1, col2 = st.columns(2)

    with col1:
        st.metric(
            "Jumlah Wilayah",
            len(result)
        )

    with col2:
        st.metric(
            "Radius",
            f"{radius:,} m"
        )


# ============================================================
# COVERAGE MAP
# ============================================================

st.subheader("Peta Cakupan")


if "geometry" in result.columns:

    try:

        # Convert GeoDataFrame menjadi GeoJSON
        geojson_data = json.loads(
            result[
                [
                    "wilayah",
                    "persentase_cakupan",
                    "status",
                    "geometry"
                ]
            ].to_json()
        )

        st.map(
            result,
            latitude=None,
            longitude=None
        )

        st.write(
            "Data spasial coverage berhasil diproses."
        )

    except Exception:

        st.info(
            "Data geometry tersedia, tetapi "
            "peta membutuhkan konfigurasi geospasial."
        )


# ============================================================
# DATA COVERAGE
# ============================================================

st.subheader("Data Coverage")


result_display = result.drop(
    columns=[
        "geometry",
        "geometry_coverage"
    ],
    errors="ignore"
).copy()


st.dataframe(
    result_display,
    use_container_width=True,
    hide_index=True
)


# ============================================================
# HALTE
# ============================================================

st.subheader("Data Halte")


halte_display = halte[
    [
        "halte_id",
        "nama",
        "latitude",
        "longitude"
    ]
].copy()


st.dataframe(
    halte_display,
    use_container_width=True,
    hide_index=True
)


# ============================================================
# ROUTES
# ============================================================

st.subheader("Rute Transportasi")


try:

    routes_geojson = build_route_geojson(
        routes
    )

    if isinstance(routes_geojson, str):

        routes_geojson = json.loads(
            routes_geojson
        )

    st.json(routes_geojson)

except Exception as e:

    st.warning(
        "Data rute berhasil dimuat, "
        "tetapi GeoJSON tidak dapat ditampilkan."
    )

    st.exception(e)


# ============================================================
# EXPORT
# ============================================================

st.subheader("Export Data")


col1, col2 = st.columns(2)


# ------------------------------------------------------------
# CSV
# ------------------------------------------------------------

with col1:

    csv_data = result_display.to_csv(
        index=False
    ).encode("utf-8")

    st.download_button(
        label="⬇️ Download CSV",
        data=csv_data,
        file_name="coverage_result.csv",
        mime="text/csv"
    )


# ------------------------------------------------------------
# GEOJSON
# ------------------------------------------------------------

with col2:

    try:

        geojson_bytes = result.to_json().encode(
            "utf-8"
        )

        st.download_button(
            label="⬇️ Download GeoJSON",
            data=geojson_bytes,
            file_name="coverage_result.geojson",
            mime="application/geo+json"
        )

    except Exception as e:

        st.warning(
            "GeoJSON tidak dapat dibuat."
        )
