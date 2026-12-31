#!/usr/bin/env python3
"""Normalize timestamped SIMULATED sensor events into the shared 6-column schema.

Input CSV format (from run_sensor_feed.py):
    timestamp_utc,source,sensor_id,location,temperature_c,humidity_pct,precipitation_mm

Output CSV format (shared EarthScape schema):
    source,location,date,variable,value,unit

Daily aggregation per (sensor_id, location, UTC date):
    - temperature_c -> T2M (daily average, unit: C)
    - humidity_pct  -> RH2M (daily average, unit: %)
    - precipitation_mm -> PRECTOTCORR (daily sum, unit: mm/day)
"""

import argparse
import csv
import json
import os
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.common.climate_schema import (
    PARAMETER_UNITS,
    SCHEMA_COLUMNS,
    SIMULATED_SOURCE,
    make_climate_row,
)
from ingestion.common.validate_records import (
    check_paths,
    parse_climate_value,
    valid_measurement,
    validate_normalized_row,
    write_rows,
)

EXPECTED_INPUT_FIELDS = (
    "timestamp_utc",
    "source",
    "sensor_id",
    "location",
    "temperature_c",
    "humidity_pct",
    "precipitation_mm",
)

# Maps raw sensor event column -> (target variable, aggregation method, decimals)
VARIABLE_MAP = (
    ("temperature_c", "T2M", "mean", 2),
    ("humidity_pct", "RH2M", "mean", 2),
    ("precipitation_mm", "PRECTOTCORR", "sum", 3),
)

DEFAULT_INPUT = PROJECT_ROOT / "data" / "raw" / "sensors" / "sensor_events.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "interim" / "sensors" / "normalized_climate.csv"
DEFAULT_REPORT = PROJECT_ROOT / "data" / "interim" / "sensors" / "sensor_preparation_report.json"


def parse_utc_date(raw_timestamp):
    """Parse an ISO-8601 timestamp and return its UTC calendar date (YYYY-MM-DD)."""
    text = (raw_timestamp or "").strip()
    if not text:
        raise ValueError("empty_timestamp")
    normalized = text[:-1] + "+00:00" if text.endswith(("Z", "z")) else text
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError("invalid_timestamp") from exc
    if parsed.tzinfo is None:
        raise ValueError("missing_timezone")
    return parsed.astimezone(timezone.utc).date().isoformat()


def format_sensor_location_id(location, sensor_id):
    """Create a stable location ID that preserves sensor identity."""
    return f"{location}__{sensor_id}"


def clean_id(text):
    """Validate identifier fields used in CSV output and keys."""
    value = (text or "").strip()
    if not value:
        return None
    if any(ch in value for ch in (",\t\n\r|\"")):
        return None
    return value


def write_json_atomic(path, payload):
    """Write JSON safely via temp file + atomic replace."""
    target = Path(path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".sensor_report_", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
    except Exception:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


def normalize_events(input_path):
    """Read, validate, and aggregate sensor events by (sensor, location, UTC day)."""
    buckets = defaultdict(lambda: {var: [] for _, var, _, _ in VARIABLE_MAP})
    seen_buckets = set()
    sensors_seen = set()
    reasons = Counter()
    reading_counts = {
        "valid": 0,
        "missing": 0,
        "invalid": 0,
        "by_variable": {
            var: {"valid": 0, "missing": 0, "invalid": 0}
            for _, var, _, _ in VARIABLE_MAP
        },
    }

    input_rows = 0
    valid_event_rows = 0
    rejected_event_rows = 0

    with open(input_path, "r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if tuple(reader.fieldnames or ()) != EXPECTED_INPUT_FIELDS:
            raise ValueError(
                f"Unexpected sensor event CSV header: {reader.fieldnames!r}. "
                f"Expected: {list(EXPECTED_INPUT_FIELDS)}"
            )

        for row in reader:
            input_rows += 1
            if any(value is None for value in row.values()):
                rejected_event_rows += 1
                reasons["wrong_column_count"] += 1
                continue

            source = (row["source"] or "").strip()
            if source != SIMULATED_SOURCE:
                rejected_event_rows += 1
                reasons["invalid_source"] += 1
                continue

            sensor_id = clean_id(row["sensor_id"])
            if sensor_id is None:
                rejected_event_rows += 1
                reasons["invalid_sensor_id"] += 1
                continue

            location = clean_id(row["location"])
            if location is None:
                rejected_event_rows += 1
                reasons["invalid_location"] += 1
                continue

            try:
                utc_date = parse_utc_date(row["timestamp_utc"])
            except ValueError as exc:
                rejected_event_rows += 1
                reasons[str(exc)] += 1
                continue

            valid_event_rows += 1
            sensors_seen.add(sensor_id)

            loc_id = format_sensor_location_id(location, sensor_id)
            bucket_key = (loc_id, utc_date)
            seen_buckets.add(bucket_key)

            for raw_col, var_name, _agg, _decimals in VARIABLE_MAP:
                status, result = parse_climate_value(row[raw_col])
                if status == "MISSING":
                    reading_counts["missing"] += 1
                    reading_counts["by_variable"][var_name]["missing"] += 1
                elif status == "INVALID":
                    reading_counts["invalid"] += 1
                    reading_counts["by_variable"][var_name]["invalid"] += 1
                    reasons[f"invalid_{var_name}"] += 1
                else:
                    number = float(result)
                    if not valid_measurement(var_name, number):
                        reading_counts["invalid"] += 1
                        reading_counts["by_variable"][var_name]["invalid"] += 1
                        reasons[f"out_of_range_{var_name}"] += 1
                    else:
                        reading_counts["valid"] += 1
                        reading_counts["by_variable"][var_name]["valid"] += 1
                        buckets[bucket_key][var_name].append(number)

    output_rows = []
    output_valid_rows = 0
    output_missing_rows = 0
    rejected_output_rows = 0
    date_min = None
    date_max = None

    for loc_id, utc_date in sorted(seen_buckets):
        for _raw_col, var_name, agg, decimals in VARIABLE_MAP:
            values = buckets[(loc_id, utc_date)][var_name]
            if not values:
                out_value = ""
            elif agg == "mean":
                out_value = f"{sum(values) / len(values):.{decimals}f}"
            else:
                out_value = f"{sum(values):.{decimals}f}"

            out_row = make_climate_row(
                source=SIMULATED_SOURCE,
                location=loc_id,
                date_str=utc_date,
                variable=var_name,
                value=out_value,
                unit=PARAMETER_UNITS[var_name],
            )

            ok, err = validate_normalized_row(out_row)
            if not ok:
                rejected_output_rows += 1
                reasons[err.split(":")[0]] += 1
                continue

            output_rows.append(out_row)
            if out_value == "":
                output_missing_rows += 1
            else:
                output_valid_rows += 1

            if date_min is None or utc_date < date_min:
                date_min = utc_date
            if date_max is None or utc_date > date_max:
                date_max = utc_date

    report = {
        "source": SIMULATED_SOURCE,
        "schema": list(SCHEMA_COLUMNS),
        "input_csv": str(input_path),
        "date_min": date_min,
        "date_max": date_max,
        "sensors_seen": sorted(sensors_seen),
        "input_rows": input_rows,
        "valid_event_rows": valid_event_rows,
        "rejected_event_rows": rejected_event_rows,
        "valid_readings": reading_counts["valid"],
        "missing_readings": reading_counts["missing"],
        "invalid_readings": reading_counts["invalid"],
        "readings_by_variable": reading_counts["by_variable"],
        "output_rows": len(output_rows),
        "output_valid_rows": output_valid_rows,
        "output_missing_rows": output_missing_rows,
        "rejected_output_rows": rejected_output_rows,
        "rejection_reasons": dict(sorted(reasons.items())),
    }

    return output_rows, report


def main():
    parser = argparse.ArgumentParser(
        description="Normalize SIMULATED sensor events into the shared 6-column climate CSV."
    )
    parser.add_argument("--input", default=str(DEFAULT_INPUT))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    try:
        check_paths([args.input], [args.output, args.report], overwrite=args.overwrite)
        rows, report = normalize_events(Path(args.input).expanduser())
        report["output_csv"] = str(args.output)
        report["report_json"] = str(args.report)
        write_rows(args.output, SCHEMA_COLUMNS, rows)
        write_json_atomic(args.report, report)
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"Error: {error}")

    print(
        f"Normalized {report['valid_event_rows']} valid events "
        f"({report['rejected_event_rows']} rejected) -> {report['output_rows']} daily rows "
        f"({report['output_valid_rows']} valid, {report['output_missing_rows']} missing)."
    )
    print(f"CSV:    {args.output}")
    print(f"Report: {args.report}")


if __name__ == "__main__":
    main()
