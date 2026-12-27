from flask import Flask, render_template, request, jsonify, send_file
from pathlib import Path
import pandas as pd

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
# BASE DIRECTORY
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

app = Flask(__name__)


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
# DASHBOARD
# ============================================================

@app.route("/")
def dashboard():
    return render_template("dashboard.html")


# ============================================================
# FILTER OPTIONS
# ============================================================

@app.route("/api/filters")
def filters():

    wilayah = sorted(
        permukiman["wilayah"]
        .dropna()
        .astype(str)
        .unique()
        .tolist()
    )

    return jsonify({
        "wilayah": wilayah,
        "radius": [
            500,
            1000,
            1500,
            2000
        ],
        "status": [
            "Semua",
            "Tidak Terlayani",
            "Cakupan Rendah",
            "Cakupan Sedang",
            "Cakupan Tinggi"
        ]
    })


# ============================================================
# FILTER + ANALYSIS
# ============================================================

def get_filtered_analysis():

    radius = int(
        request.args.get(
            "radius",
            1000
        )
    )

    wilayah = request.args.get(
        "wilayah",
        "Semua"
    )

    status = request.args.get(
        "status",
        "Semua"
    )

    min_frequency = float(
        request.args.get(
            "min_frequency",
            0
        )
    )

    # Jalankan analisis coverage
    result, kpi = run_coverage_analysis(
        halte=halte,
        routes=routes,
        populasi=populasi,
        permukiman=permukiman,
        radius=radius
    )

    # Filter wilayah
    if wilayah != "Semua":
        result = result[
            result["wilayah"] == wilayah
        ]

    # Filter status
    if status != "Semua":
        result = result[
            result["status"] == status
        ]

    # Filter frekuensi
    if "frekuensi" in result.columns:
        result = result[
            result["frekuensi"] >= min_frequency
        ]

    return result, kpi, radius


# ============================================================
# DASHBOARD API
# ============================================================

@app.route("/api/dashboard")
def dashboard_api():

    result, kpi, radius = get_filtered_analysis()

    # Hilangkan geometry untuk data tabel
    result_json = result.drop(
        columns=[
            "geometry",
            "geometry_coverage"
        ],
        errors="ignore"
    ).copy()

    return jsonify({

        "kpi": kpi,

        "radius": radius,

        "coverage": result_json.to_dict(
            orient="records"
        ),

        "geojson": result[
            [
                "wilayah",
                "persentase_cakupan",
                "status",
                "geometry"
            ]
        ].to_json(),

        "halte": halte[
            [
                "halte_id",
                "nama",
                "latitude",
                "longitude"
            ]
        ].to_dict(
            orient="records"
        ),

        "routes_geojson": build_route_geojson(
            routes
        )
    })


# ============================================================
# EXPORT CSV
# ============================================================

@app.route("/export/csv")
def export_csv():

    result, _, _ = get_filtered_analysis()

    output_dir = BASE_DIR / "exports"

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    output = (
        output_dir /
        "coverage_result.csv"
    )

    result.drop(
        columns=[
            "geometry",
            "geometry_coverage"
        ],
        errors="ignore"
    ).to_csv(
        output,
        index=False
    )

    return send_file(
        output,
        as_attachment=True,
        download_name="coverage_result.csv"
    )


# ============================================================
# EXPORT GEOJSON
# ============================================================

@app.route("/export/geojson")
def export_geojson():

    result, _, _ = get_filtered_analysis()

    output_dir = BASE_DIR / "exports"

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    output = (
        output_dir /
        "coverage_result.geojson"
    )

    result.to_file(
        output,
        driver="GeoJSON"
    )

    return send_file(
        output,
        as_attachment=True,
        download_name="coverage_result.geojson"
    )


# ============================================================
# RUN APPLICATION
# ============================================================

if __name__ == "__main__":
    app.run(
        debug=False,
        host="0.0.0.0",
        port=5000,
        use_reloader=False
    )
