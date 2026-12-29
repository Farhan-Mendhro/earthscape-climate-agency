#!/usr/bin/env python3
"""Prepare raw NASA POWER CSV files into the shared EarthScape schema.

Reads all 24 raw CSV files in data/raw/nasa_power/ without modifying them,
detects the real CSV header after NASA metadata, validates every row, and
writes atomically to:
- data/interim/nasa_power/normalized_climate.csv
- data/interim/nasa_power/preparation_report.json
"""

import csv
import json
import os
import re
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

# Allow running directly as: python3 ingestion/collectors/nasa_power/prepare_nasa_power.py
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.common.climate_schema import (
    NASA_POWER_SOURCE,
    PARAMETER_UNITS,
    SCHEMA_COLUMNS,
    format_location_id,
    make_climate_row,
    year_doy_to_date,
)
from ingestion.common.validate_records import (
    parse_climate_value,
    parse_finite_float,
    parse_int,
    validate_lat_lon,
    validate_normalized_row,
)

RAW_DIR = PROJECT_ROOT / "data" / "raw" / "nasa_power"
OUT_DIR = PROJECT_ROOT / "data" / "interim" / "nasa_power"
OUTPUT_CSV = OUT_DIR / "normalized_climate.csv"
REPORT_JSON = OUT_DIR / "preparation_report.json"

FILENAME_RE = re.compile(r"^nasa_power_([a-z0-9]+)_(\d{4})\.csv$", re.IGNORECASE)
EXPECTED_PREFIX = ("LAT", "LON", "YEAR", "DOY")


def parse_filename_meta(path):
    """Extract expected (parameter, year) from a NASA POWER filename."""
    match = FILENAME_RE.match(path.name)
    if not match:
        raise ValueError(f"Unexpected NASA POWER filename format: {path.name}")
    param = match.group(1).upper()
    year = int(match.group(2))
    if param not in PARAMETER_UNITS:
        raise ValueError(f"Unsupported parameter {param!r} in {path.name}")
    return param, year


def find_csv_header(handle, expected_param, filename):
    """Scan past NASA metadata lines to find the real LAT,LON,YEAR,DOY,<PARAM> header."""
    for line_no, raw_line in enumerate(handle, start=1):
        stripped = raw_line.strip()
        if not stripped:
            continue
        fields = [col.strip().upper() for col in next(csv.reader([stripped]))]
        if len(fields) == 5 and tuple(fields[:4]) == EXPECTED_PREFIX:
            header_param = fields[4]
            if header_param != expected_param:
                raise ValueError(
                    f"{filename}: header parameter {header_param!r} does not match "
                    f"filename parameter {expected_param!r}"
                )
            return line_no, header_param
    raise ValueError(f"{filename}: could not find CSV header row LAT,LON,YEAR,DOY,<PARAM>")


def process_file(path, writer, reasons):
    """Read and validate one raw NASA POWER CSV, writing normalized rows."""
    expected_param, expected_year = parse_filename_meta(path)
    unit = PARAMETER_UNITS[expected_param]

    stats = {
        "file": path.name,
        "parameter": expected_param,
        "year": expected_year,
        "unit": unit,
        "header_line": 0,
        "rows_seen": 0,
        "valid_rows": 0,
        "missing_rows": 0,
        "rejected_rows": 0,
        "date_min": None,
        "date_max": None,
        "locations": set(),
    }

    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        header_line, header_param = find_csv_header(handle, expected_param, path.name)
        stats["header_line"] = header_line

        reader = csv.reader(handle)
        for row_fields in reader:
            if not row_fields or not any(field.strip() for field in row_fields):
                continue

            stats["rows_seen"] += 1
            if len(row_fields) != 5:
                stats["rejected_rows"] += 1
                reasons["wrong_column_count"] += 1
                continue

            raw_lat, raw_lon, raw_year, raw_doy, raw_value = row_fields

            try:
                lat = parse_finite_float(raw_lat, "LAT")
                lon = parse_finite_float(raw_lon, "LON")
                validate_lat_lon(lat, lon)
                row_year = parse_int(raw_year, "YEAR")
                if row_year != expected_year:
                    raise ValueError(f"year_mismatch_file:{row_year}!={expected_year}")
                doy = parse_int(raw_doy, "DOY")
                date_str = year_doy_to_date(row_year, doy)
            except ValueError as exc:
                stats["rejected_rows"] += 1
                reasons[str(exc).split(":")[0]] += 1
                continue

            status, normalized_value = parse_climate_value(raw_value)
            if status == "INVALID":
                stats["rejected_rows"] += 1
                reasons[normalized_value.split(":")[0]] += 1
                continue

            location = format_location_id(lat, lon)
            out_row = make_climate_row(
                source=NASA_POWER_SOURCE,
                location=location,
                date_str=date_str,
                variable=header_param,
                value=normalized_value,
                unit=unit,
            )

            ok, err = validate_normalized_row(out_row)
            if not ok:
                stats["rejected_rows"] += 1
                reasons[err.split(":")[0]] += 1
                continue

            writer.writerow([out_row[col] for col in SCHEMA_COLUMNS])

            if status == "MISSING":
                stats["missing_rows"] += 1
            else:
                stats["valid_rows"] += 1

            stats["locations"].add(location)
            if stats["date_min"] is None or date_str < stats["date_min"]:
                stats["date_min"] = date_str
            if stats["date_max"] is None or date_str > stats["date_max"]:
                stats["date_max"] = date_str

    return stats


def atomic_write_json(target_path, payload):
    """Write JSON to a temp file in the target folder, then replace atomically."""
    fd, tmp_name = tempfile.mkstemp(prefix=".report_", suffix=".tmp", dir=target_path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, target_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def main():
    raw_files = sorted(RAW_DIR.glob("nasa_power_*.csv"))
    if not raw_files:
        raise SystemExit(f"No NASA POWER CSV files found in {RAW_DIR}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    reasons = Counter()
    all_locations = set()
    file_reports = []
    totals = {
        "files_processed": 0,
        "rows_seen": 0,
        "valid_rows": 0,
        "missing_rows": 0,
        "rejected_rows": 0,
        "output_rows": 0,
    }
    date_min = None
    date_max = None

    # Write CSV to a temporary file first so failures never leave a partial output CSV
    fd, tmp_csv = tempfile.mkstemp(prefix=".normalized_", suffix=".tmp", dir=OUT_DIR)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as out_handle:
            writer = csv.writer(out_handle, lineterminator="\n")
            writer.writerow(SCHEMA_COLUMNS)

            for path in raw_files:
                stats = process_file(path, writer, reasons)
                totals["files_processed"] += 1
                totals["rows_seen"] += stats["rows_seen"]
                totals["valid_rows"] += stats["valid_rows"]
                totals["missing_rows"] += stats["missing_rows"]
                totals["rejected_rows"] += stats["rejected_rows"]
                all_locations.update(stats["locations"])

                if stats["date_min"] and (date_min is None or stats["date_min"] < date_min):
                    date_min = stats["date_min"]
                if stats["date_max"] and (date_max is None or stats["date_max"] > date_max):
                    date_max = stats["date_max"]

                file_reports.append({
                    "file": stats["file"],
                    "parameter": stats["parameter"],
                    "year": stats["year"],
                    "unit": stats["unit"],
                    "header_line": stats["header_line"],
                    "rows_seen": stats["rows_seen"],
                    "valid_rows": stats["valid_rows"],
                    "missing_rows": stats["missing_rows"],
                    "rejected_rows": stats["rejected_rows"],
                    "unique_locations": len(stats["locations"]),
                    "date_min": stats["date_min"],
                    "date_max": stats["date_max"],
                })

            out_handle.flush()
            os.fsync(out_handle.fileno())

        os.replace(tmp_csv, OUTPUT_CSV)
    except Exception:
        if os.path.exists(tmp_csv):
            os.unlink(tmp_csv)
        raise

    totals["output_rows"] = totals["valid_rows"] + totals["missing_rows"]

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": NASA_POWER_SOURCE,
        "schema": list(SCHEMA_COLUMNS),
        "raw_directory": str(RAW_DIR.relative_to(PROJECT_ROOT)),
        "output_csv": str(OUTPUT_CSV.relative_to(PROJECT_ROOT)),
        "date_min": date_min,
        "date_max": date_max,
        "unique_locations": len(all_locations),
        "totals": totals,
        "rejection_reasons": dict(sorted(reasons.items())),
        "files": file_reports,
    }
    atomic_write_json(REPORT_JSON, report)

    print(
        f"Prepared {totals['files_processed']} files: "
        f"{totals['output_rows']:,} rows written "
        f"({totals['valid_rows']:,} valid, {totals['missing_rows']:,} missing, "
        f"{totals['rejected_rows']:,} rejected)."
    )
    print(f"CSV:    {OUTPUT_CSV.relative_to(PROJECT_ROOT)}")
    print(f"Report: {REPORT_JSON.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
