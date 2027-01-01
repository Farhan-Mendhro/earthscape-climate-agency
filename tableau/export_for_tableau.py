#!/usr/bin/env python3
"""Build Tableau-ready CSV exports in tableau/exports/.

EarthScape Climate Agency - Tableau export helper.

What this script does:
1. Copies the analytics results (see analytics/README.md) from
   data/interim/analytics/ into tableau/exports/ with Tableau-friendly names.
2. Builds climate_summary.csv (temp and rain) from the combined
   normalized climate table, one row per source and month, so values
   from different sources or different units are never mixed.

It uses only the Python standard library (csv and pathlib). No packages to install.

Run it from anywhere:
    python3 tableau/export_for_tableau.py
"""

import csv
from pathlib import Path

# The repo root is one folder above this script (this file lives in tableau/).
REPO_ROOT = Path(__file__).resolve().parent.parent

# Where the analytics scripts write their results (see analytics/README.md).
ANALYTICS_DIR = REPO_ROOT / "data" / "interim" / "analytics"

# Where this script writes its CSV exports.
EXPORT_DIR = REPO_ROOT / "tableau" / "exports"

# The combined, normalized climate table. Six columns:
# source,location,date,variable,value,unit
COMBINED_CSV = REPO_ROOT / "data" / "interim" / "combined" / "normalized_climate.csv"

# Analytics outputs and the Tableau-friendly name they get in exports/.
# Each entry: (file the analytics script writes, exported file name).
ANALYTICS_EXPORTS = [
    ("trends.csv", "climate_trends.csv"),
    ("anomaly_results.csv", "anomalies.csv"),
    ("correlation_results.csv", "correlations.csv"),
    ("predictions.csv", "predictions.csv"),
    ("t2m_eval.csv", "model_evaluation.csv"),
]

# Text tokens that mean "missing measurement" in the project's CSVs.
MISSING_TOKENS = {"", "na", "null", "none", "missing"}
# Sentinel numbers the project uses for missing measurements.
MISSING_NUMBERS = {-999.0, -999.9, -9999.0}


def clean_number(text):
    """Return a float for a readable number, or None for missing/sentinel values."""
    if text.strip().lower() in MISSING_TOKENS:
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    if number in MISSING_NUMBERS:
        return None
    return number


def copy_analytics_exports():
    """Copy each existing analytics output into tableau/exports/."""
    exported = []
    missing = []
    for source_name, export_name in ANALYTICS_EXPORTS:
        source = ANALYTICS_DIR / source_name
        if source.exists():
            destination = EXPORT_DIR / export_name
            destination.write_bytes(source.read_bytes())
            exported.append(source_name + " -> " + export_name)
        else:
            missing.append(source_name)
    return exported, missing


def build_climate_summary():
    """Write climate_summary.csv (temp and rain) from the combined CSV.

    One row per source and month, with source as the first column, so
    NASA POWER, NOAA GHCN-Daily and SIMULATED values are never mixed in
    one row. Columns:
    - temp / temp_unit: mean T2M temperature (deg C) for that source.
    - rain_rate / rain_rate_unit: mean daily precipitation rate from
      PRECTOTCORR (mm/day).
    - rain_mm / rain_mm_unit: mean daily precipitation total from PRCP
      (mm).

    Every variable keeps its own column and unit; values with different
    units are never averaged or added together. A source that does not
    measure a variable (NOAA has no T2M or PRECTOTCORR) simply leaves
    that cell empty. Missing and sentinel values are skipped.
    """
    if not COMBINED_CSV.exists():
        return None

    # Running totals per (source, month), so memory stays small even
    # for a huge CSV.
    temp_sums = {}
    temp_counts = {}
    rate_sums = {}
    rate_counts = {}
    mm_sums = {}
    mm_counts = {}

    with COMBINED_CSV.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            source = row["source"]
            month = row["date"][:7]  # dates look like 2020-01-01; keep 2020-01
            key = (source, month)
            variable = row["variable"]
            value = clean_number(row["value"])
            if value is None:
                continue
            if variable == "T2M":
                temp_sums[key] = temp_sums.get(key, 0.0) + value
                temp_counts[key] = temp_counts.get(key, 0) + 1
            elif variable == "PRECTOTCORR":
                # Daily precipitation rate (mm/day). Kept apart from PRCP.
                rate_sums[key] = rate_sums.get(key, 0.0) + value
                rate_counts[key] = rate_counts.get(key, 0) + 1
            elif variable == "PRCP":
                # Daily precipitation total (mm). Kept apart from PRECTOTCORR.
                mm_sums[key] = mm_sums.get(key, 0.0) + value
                mm_counts[key] = mm_counts.get(key, 0) + 1

    keys = sorted(set(temp_counts) | set(rate_counts) | set(mm_counts))
    destination = EXPORT_DIR / "climate_summary.csv"
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["source", "month", "temp", "temp_unit",
                         "rain_rate", "rain_rate_unit",
                         "rain_mm", "rain_mm_unit"])
        for source, month in keys:
            temp = ""
            if temp_counts.get((source, month)):
                temp = round(temp_sums[(source, month)] / temp_counts[(source, month)], 2)
            rain_rate = ""
            if rate_counts.get((source, month)):
                rain_rate = round(rate_sums[(source, month)] / rate_counts[(source, month)], 2)
            rain_mm = ""
            if mm_counts.get((source, month)):
                rain_mm = round(mm_sums[(source, month)] / mm_counts[(source, month)], 2)
            writer.writerow([source, month, temp, "C",
                             rain_rate, "mm/day",
                             rain_mm, "mm"])
    return destination


def main():
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)

    exported, missing = copy_analytics_exports()
    summary = build_climate_summary()

    print("Tableau exports written to:", EXPORT_DIR)
    for line in exported:
        print("  copied analytics output:", line)
    if summary is not None:
        print("  built monthly summary:", summary.name)
    for name in missing:
        print("  not found yet (run the analytics scripts first):", name)
    if not exported and summary is None:
        print("Nothing to export: no analytics outputs and no combined CSV found.")


if __name__ == "__main__":
    main()