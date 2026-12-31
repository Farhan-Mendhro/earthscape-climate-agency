#!/usr/bin/env python3
"""Assemble the combined canonical EarthScape climate CSV via streaming.

Inputs (deterministic order, read-only):
    1. data/interim/nasa_power/normalized_climate.csv
    2. data/interim/noaa/normalized_climate.csv
    3. data/interim/simulated/normalized_climate.csv
    4. data/interim/sensors/normalized_climate.csv

Outputs (written atomically):
    - data/interim/combined/normalized_climate.csv
    - data/interim/combined/combined_dataset_report.json

NASA GIBS satellite imagery is NOT mixed into the climate CSV; its manifest
location and image counts are recorded separately in the JSON report.
"""

import argparse
import csv
import json
import os
import sqlite3
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.common.climate_schema import SCHEMA_COLUMNS
from ingestion.common.validate_records import (
    check_paths,
    validate_normalized_row,
)

DEFAULT_INPUTS = (
    ("nasa_power", PROJECT_ROOT / "data/interim/nasa_power/normalized_climate.csv"),
    ("noaa", PROJECT_ROOT / "data/interim/noaa/normalized_climate.csv"),
    ("simulated", PROJECT_ROOT / "data/interim/simulated/normalized_climate.csv"),
    ("sensors", PROJECT_ROOT / "data/interim/sensors/normalized_climate.csv"),
)

DEFAULT_OUTPUT = PROJECT_ROOT / "data/interim/combined/normalized_climate.csv"
DEFAULT_REPORT = PROJECT_ROOT / "data/interim/combined/combined_dataset_report.json"

GIBS_MANIFEST = PROJECT_ROOT / "data/interim/nasa_gibs/imagery_manifest.csv"
GIBS_REPORT = PROJECT_ROOT / "data/interim/nasa_gibs/collection_report.json"


def values_match(a, b):
    """Compare two normalized measurement strings accurately (missing or numeric)."""
    if a == b:
        return True
    if a == "" or b == "":
        return False
    try:
        return float(a) == float(b)
    except ValueError:
        return False


def load_gibs_summary():
    """Read GIBS imagery metadata without mixing images into the climate CSV."""
    info = {
        "included_in_csv": False,
        "note": "Satellite images are rendered visualizations kept separate from climate CSV rows.",
        "manifest_path": str(GIBS_MANIFEST.relative_to(PROJECT_ROOT)),
        "manifest_exists": GIBS_MANIFEST.exists(),
        "report_path": str(GIBS_REPORT.relative_to(PROJECT_ROOT)),
        "report_exists": GIBS_REPORT.exists(),
    }
    if GIBS_REPORT.exists():
        data = json.loads(GIBS_REPORT.read_text(encoding="utf-8"))
        info.update({
            "source": data.get("source"),
            "status": data.get("status"),
            "requested_images": data.get("requested_images"),
            "downloaded_images": data.get("downloaded_images"),
            "already_valid_images": data.get("already_valid_images"),
            "failed_images": data.get("failed_images"),
            "study_period": data.get("study_period"),
        })
    return info


def write_json_atomic(path, payload):
    """Write JSON atomically via temp file + fsync + os.replace."""
    target = Path(path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".combined_report_", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, target)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def assemble(inputs, output_path, report_path, overwrite=False):
    """Stream all input CSVs into one validated, deduplicated combined CSV."""
    input_paths = [path for _label, path in inputs]
    check_paths(input_paths, [output_path, report_path], overwrite=overwrite)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Temporary on-disk SQLite index keeps RAM usage small across 3M+ rows
    db_fd, db_path = tempfile.mkstemp(prefix=".earthscape_keys_", suffix=".sqlite3", dir=output_path.parent)
    os.close(db_fd)
    csv_fd, tmp_csv = tempfile.mkstemp(prefix=".combined_climate_", suffix=".tmp", dir=output_path.parent)

    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA journal_mode = OFF")
        conn.execute("PRAGMA synchronous = OFF")
        conn.execute(
            """
            CREATE TABLE seen_keys (
                source TEXT NOT NULL,
                location TEXT NOT NULL,
                date TEXT NOT NULL,
                variable TEXT NOT NULL,
                unit TEXT NOT NULL,
                value TEXT NOT NULL,
                PRIMARY KEY (source, location, date, variable, unit)
            ) WITHOUT ROWID
            """
        )

        source_reports = []
        rows_by_source_label = Counter()
        rejection_reasons = Counter()
        totals = {
            "inputs_processed": 0,
            "rows_seen": 0,
            "rows_written": 0,
            "valid_rows": 0,
            "missing_rows": 0,
            "exact_duplicates": 0,
            "conflicting_duplicates": 0,
            "rejected_rows": 0,
        }
        date_min = None
        date_max = None

        with os.fdopen(csv_fd, "w", encoding="utf-8", newline="") as out_handle:
            writer = csv.writer(out_handle, lineterminator="\n")
            writer.writerow(SCHEMA_COLUMNS)

            for label, path in inputs:
                stats = {
                    "dataset": label,
                    "path": str(path.relative_to(PROJECT_ROOT)) if path.is_relative_to(PROJECT_ROOT) else str(path),
                    "rows_seen": 0,
                    "rows_written": 0,
                    "valid_rows": 0,
                    "missing_rows": 0,
                    "exact_duplicates": 0,
                    "rejected_rows": 0,
                    "date_min": None,
                    "date_max": None,
                }

                with open(path, "r", encoding="utf-8-sig", newline="") as in_handle:
                    reader = csv.DictReader(in_handle, strict=True)
                    if tuple(reader.fieldnames or ()) != SCHEMA_COLUMNS:
                        raise ValueError(
                            f"{path}: unexpected header {reader.fieldnames!r}; "
                            f"expected {list(SCHEMA_COLUMNS)}"
                        )

                    for row in reader:
                        stats["rows_seen"] += 1
                        totals["rows_seen"] += 1

                        if any(v is None for v in row.values()):
                            stats["rejected_rows"] += 1
                            totals["rejected_rows"] += 1
                            rejection_reasons["wrong_column_count"] += 1
                            continue

                        ok, err = validate_normalized_row(row)
                        if not ok:
                            stats["rejected_rows"] += 1
                            totals["rejected_rows"] += 1
                            rejection_reasons[err.split(":")[0]] += 1
                            continue

                        # Keep source, location, date, variable, unit, value unchanged
                        source = row["source"]
                        location = row["location"]
                        date_str = row["date"]
                        variable = row["variable"]
                        value = row["value"]
                        unit = row["unit"]

                        existing = conn.execute(
                            """
                            SELECT value FROM seen_keys
                            WHERE source=? AND location=? AND date=? AND variable=? AND unit=?
                            """,
                            (source, location, date_str, variable, unit),
                        ).fetchone()

                        if existing is not None:
                            prev_value = existing[0]
                            if values_match(prev_value, value):
                                stats["exact_duplicates"] += 1
                                totals["exact_duplicates"] += 1
                                continue
                            totals["conflicting_duplicates"] += 1
                            raise ValueError(
                                "Conflicting duplicate climate key detected: "
                                f"({source}, {location}, {date_str}, {variable}, {unit}) "
                                f"has values {prev_value!r} and {value!r}"
                            )

                        conn.execute(
                            """
                            INSERT INTO seen_keys (source, location, date, variable, unit, value)
                            VALUES (?, ?, ?, ?, ?, ?)
                            """,
                            (source, location, date_str, variable, unit, value),
                        )

                        writer.writerow((source, location, date_str, variable, value, unit))
                        stats["rows_written"] += 1
                        totals["rows_written"] += 1
                        rows_by_source_label[source] += 1

                        if value == "":
                            stats["missing_rows"] += 1
                            totals["missing_rows"] += 1
                        else:
                            stats["valid_rows"] += 1
                            totals["valid_rows"] += 1

                        if stats["date_min"] is None or date_str < stats["date_min"]:
                            stats["date_min"] = date_str
                        if stats["date_max"] is None or date_str > stats["date_max"]:
                            stats["date_max"] = date_str
                        if date_min is None or date_str < date_min:
                            date_min = date_str
                        if date_max is None or date_str > date_max:
                            date_max = date_str

                conn.commit()
                totals["inputs_processed"] += 1
                source_reports.append(stats)

            out_handle.flush()
            os.fsync(out_handle.fileno())

        os.replace(tmp_csv, output_path)
    except Exception:
        if os.path.exists(tmp_csv):
            os.unlink(tmp_csv)
        raise
    finally:
        conn.close()
        if os.path.exists(db_path):
            os.unlink(db_path)

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "schema": list(SCHEMA_COLUMNS),
        "output_csv": str(output_path.relative_to(PROJECT_ROOT)) if output_path.is_relative_to(PROJECT_ROOT) else str(output_path),
        "output_size_bytes": output_path.stat().st_size,
        "date_min": date_min,
        "date_max": date_max,
        "totals": totals,
        "rows_by_source": dict(sorted(rows_by_source_label.items())),
        "rejection_reasons": dict(sorted(rejection_reasons.items())),
        "inputs": source_reports,
        "nasa_gibs": load_gibs_summary(),
    }
    write_json_atomic(report_path, report)
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Assemble the combined EarthScape normalized climate CSV."
    )
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    try:
        report = assemble(
            DEFAULT_INPUTS,
            Path(args.output).expanduser(),
            Path(args.report).expanduser(),
            overwrite=args.overwrite,
        )
    except (OSError, ValueError, csv.Error, sqlite3.Error) as error:
        sys.exit(f"Error: {error}")

    t = report["totals"]
    print(
        f"Assembled {t['inputs_processed']} datasets: "
        f"{t['rows_written']:,} rows written "
        f"({t['valid_rows']:,} valid, {t['missing_rows']:,} missing, "
        f"{t['exact_duplicates']:,} exact duplicates, {t['rejected_rows']:,} rejected)."
    )
    print(f"Date range: {report['date_min']} to {report['date_max']}")
    print(f"Output: {report['output_csv']} ({report['output_size_bytes']:,} bytes)")
    print(f"Report: {args.report}")


if __name__ == "__main__":
    main()
