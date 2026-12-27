import streamlit as st
from pathlib import Path
import pandas as pd
import json
import folium
from streamlit_folium import st_folium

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

try:

    # Membuat peta utama
    m = folium.Map(
        location=[-6.200000, 106.816666],
        zoom_start=10,
        tiles="CartoDB positron"
    )

    # --------------------------------------------------------
    # COVERAGE WILAYAH
    # --------------------------------------------------------

    if "geometry" in result.columns:

        coverage_data = result[
            [
                "wilayah",
                "persentase_cakupan",
                "status",
                "geometry"
            ]
        ].copy()

        coverage_geojson = json.loads(
            coverage_data.to_json()
        )

        folium.GeoJson(
            coverage_geojson,
            name="Cakupan Wilayah",
            tooltip=folium.GeoJsonTooltip(
                fields=[
                    "wilayah",
                    "persentase_cakupan",
                    "status"
                ],
                aliases=[
                    "Wilayah",
                    "Persentase Cakupan",
                    "Status"
                ],
                localize=True
            )
        ).add_to(m)

    # --------------------------------------------------------
    # HALTE
    # --------------------------------------------------------

    for _, row in halte.iterrows():

        try:

            folium.CircleMarker(
                location=[
                    float(row["latitude"]),
                    float(row["longitude"])
                ],
                radius=4,
                popup=str(row["nama"]),
                tooltip=str(row["nama"]),
                fill=True
            ).add_to(m)

        except Exception:
            continue

    # --------------------------------------------------------
    # RUTE
    # --------------------------------------------------------

    try:

        routes_geojson = build_route_geojson(
            routes
        )

        if isinstance(routes_geojson, str):

            routes_geojson = json.loads(
                routes_geojson
            )

        folium.GeoJson(
            routes_geojson,
            name="Rute Transportasi"
        ).add_to(m)

    except Exception as route_error:

        st.warning(
            f"Rute tidak dapat ditampilkan: {route_error}"
        )

    # --------------------------------------------------------
    # LAYER CONTROL
    # --------------------------------------------------------

    folium.LayerControl().add_to(m)

    # --------------------------------------------------------
    # TAMPILKAN PETA
    # --------------------------------------------------------

    st_folium(
        m,
        width=None,
        height=650
    )

except Exception as e:

    st.error(
        "Peta gagal ditampilkan."
    )

    st.exception(e)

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

    # Pastikan hasil memiliki geometry
     if "geometry" not in result.columns:

        st.warning(
            "Data hasil analisis tidak memiliki geometry."
        )

     else:

        geojson_data = result.to_json()

        st.download_button(
            label="⬇️ Download GeoJSON",
            data=geojson_data,
            file_name="coverage_result.geojson",
            mime="application/geo+json"
        )

    except Exception as e:

        st.error(
        "GeoJSON tidak dapat dibuat."
    )

    st.exception(e)
