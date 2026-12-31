#!/usr/bin/env python3
"""Collect NOAA GHCN-Daily observations for the EarthScape study region."""

import argparse
import csv
import json
import os
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.common.climate_schema import (
    SCHEMA_COLUMNS,
    make_climate_row,
)
from ingestion.common.validate_records import validate_normalized_row


BASE_URL = "https://www.ncei.noaa.gov/pub/data/ghcn/daily"

SOURCE = "NOAA_GHCN_DAILY"

VARIABLE_UNITS = {
    "TMAX": "C",
    "TMIN": "C",
    "PRCP": "mm",
}

RAW_DIR = PROJECT_ROOT / "data" / "raw" / "noaa"
STATION_DIR = RAW_DIR / "stations"
OUT_DIR = PROJECT_ROOT / "data" / "interim" / "noaa"

STATIONS_URL = f"{BASE_URL}/ghcnd-stations.txt"
INVENTORY_URL = f"{BASE_URL}/ghcnd-inventory.txt"


def download_file(url, target, refresh=False, missing_ok=False):
    """Download a file safely, keeping a complete cached copy."""
    target.parent.mkdir(parents=True, exist_ok=True)

    if target.exists() and target.stat().st_size > 0 and not refresh:
        return True

    request = Request(
        url,
        headers={"User-Agent": "EarthScape-Climate-Agency/1.0"},
    )

    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=f".{target.name}.",
            suffix=".tmp",
            dir=target.parent,
            delete=False,
        ) as temporary:
            temp_path = Path(temporary.name)

            with urlopen(request, timeout=120) as response:
                shutil.copyfileobj(response, temporary)

        if temp_path.stat().st_size == 0:
            raise ValueError(f"Downloaded file is empty: {url}")

        os.replace(temp_path, target)
        return True

    except HTTPError as error:
        if temp_path and temp_path.exists():
            temp_path.unlink()

        if error.code == 404 and missing_ok:
            return False

        raise

    except Exception:
        if temp_path and temp_path.exists():
            temp_path.unlink()
        raise


def read_stations(path, min_lat, max_lat, min_lon, max_lon):
    """Read station IDs and coordinates inside the study region."""
    stations = {}

    with open(path, "r", encoding="ascii") as handle:
        for line in handle:
            station_id = line[0:11].strip()

            try:
                latitude = float(line[12:20])
                longitude = float(line[21:30])
            except ValueError:
                continue

            if not station_id:
                continue

            if min_lat <= latitude <= max_lat and min_lon <= longitude <= max_lon:
                stations[station_id] = {
                    "latitude": latitude,
                    "longitude": longitude,
                    "name": line[41:71].strip(),
                }

    return stations


def read_inventory(path, stations, start_year, end_year):
    """Keep stations with TMAX, TMIN or PRCP coverage overlapping our years."""
    selected = {}

    with open(path, "r", encoding="ascii") as handle:
        for line in handle:
            station_id = line[0:11].strip()
            element = line[31:35].strip()

            if station_id not in stations or element not in VARIABLE_UNITS:
                continue

            try:
                first_year = int(line[36:40])
                last_year = int(line[41:45])
            except ValueError:
                continue

            if first_year > end_year or last_year < start_year:
                continue

            selected.setdefault(station_id, set()).add(element)

    return selected


def process_station_file(path, station_id, elements, start_date, end_date,
                         writer, counts):
    """Convert one NOAA station file into the shared six-column schema."""
    with open(path, "r", encoding="ascii") as handle:
        for line in handle:
            record = line.rstrip("\r\n")

            if len(record) < 269:
                counts["invalid_lines"] += 1
                continue

            if record[0:11].strip() != station_id:
                counts["invalid_lines"] += 1
                continue

            try:
                year = int(record[11:15])
                month = int(record[15:17])
            except ValueError:
                counts["invalid_lines"] += 1
                continue

            element = record[17:21].strip()

            if element not in elements:
                continue

            if year < start_date.year or year > end_date.year:
                continue

            if month < 1 or month > 12:
                counts["invalid_lines"] += 1
                continue

            for day in range(1, 32):
                offset = 21 + (day - 1) * 8

                try:
                    observation_date = date(year, month, day)
                except ValueError:
                    continue

                if observation_date < start_date or observation_date > end_date:
                    continue

                counts["records_seen"] += 1

                raw_value = record[offset:offset + 5].strip()
                measurement_flag = record[offset + 5:offset + 6].strip()
                quality_flag = record[offset + 6:offset + 7].strip()
                source_flag = record[offset + 7:offset + 8].strip()

                normalized_value = ""

                if raw_value == "-9999":
                    counts["missing_rows"] += 1

                elif quality_flag:
                    # NOAA marks non-blank quality flags as failed checks.
                    counts["quality_flagged_rows"] += 1
                    counts["missing_rows"] += 1

                elif not source_flag:
                    # NOAA documents a blank source flag as no source/data.
                    counts["no_source_rows"] += 1
                    counts["missing_rows"] += 1

                else:
                    try:
                        numeric_value = int(raw_value) / 10.0

                        if element == "PRCP" and numeric_value < 0:
                            raise ValueError("negative precipitation")

                        normalized_value = f"{numeric_value:.1f}"
                        counts["valid_rows"] += 1

                        if element == "PRCP" and measurement_flag == "T":
                            counts["trace_precipitation_rows"] += 1

                    except ValueError:
                        counts["invalid_values"] += 1
                        counts["missing_rows"] += 1

                row = make_climate_row(
                    source=SOURCE,
                    location=station_id,
                    date_str=observation_date.isoformat(),
                    variable=element,
                    value=normalized_value,
                    unit=VARIABLE_UNITS[element],
                )

                valid, reason = validate_normalized_row(row)

                if not valid:
                    counts["rejected_rows"] += 1
                    continue

                writer.writerow(row)
                counts["rows_written"] += 1


def write_json_atomic(path, payload):
    """Write a JSON report without leaving a partial file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            prefix=f".{path.name}.",
            suffix=".tmp",
            dir=path.parent,
            delete=False,
        ) as temporary:
            temp_path = Path(temporary.name)
            json.dump(payload, temporary, indent=2)
            temporary.write("\n")
            temporary.flush()
            os.fsync(temporary.fileno())

        os.replace(temp_path, path)

    except Exception:
        if temp_path and temp_path.exists():
            temp_path.unlink()
        raise


def main():
    parser = argparse.ArgumentParser(
        description="Collect NOAA GHCN-Daily climate data for EarthScape."
    )

    parser.add_argument("--start-year", type=int, default=2020)
    parser.add_argument("--end-year", type=int, default=2025)

    parser.add_argument("--min-lat", type=float, default=10.0)
    parser.add_argument("--max-lat", type=float, default=20.0)
    parser.add_argument("--min-lon", type=float, default=97.0)
    parser.add_argument("--max-lon", type=float, default=107.0)

    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--refresh", action="store_true")

    args = parser.parse_args()

    output_csv = OUT_DIR / "normalized_climate.csv"
    report_json = OUT_DIR / "collection_report.json"

    try:
        if args.start_year > args.end_year:
            raise ValueError("start year cannot be after end year")

        if not (-90 <= args.min_lat <= args.max_lat <= 90):
            raise ValueError("invalid latitude range")

        if not (-180 <= args.min_lon <= args.max_lon <= 180):
            raise ValueError("invalid longitude range")

        if not args.overwrite and (output_csv.exists() or report_json.exists()):
            raise FileExistsError(
                "NOAA output already exists; use --overwrite to replace it"
            )

        start_date = date(args.start_year, 1, 1)
        end_date = date(args.end_year, 12, 31)

        RAW_DIR.mkdir(parents=True, exist_ok=True)
        STATION_DIR.mkdir(parents=True, exist_ok=True)
        OUT_DIR.mkdir(parents=True, exist_ok=True)

        stations_file = RAW_DIR / "ghcnd-stations.txt"
        inventory_file = RAW_DIR / "ghcnd-inventory.txt"

        print("Downloading NOAA station metadata...")

        download_file(STATIONS_URL, stations_file, args.refresh)
        download_file(INVENTORY_URL, inventory_file, args.refresh)

        stations = read_stations(
            stations_file,
            args.min_lat,
            args.max_lat,
            args.min_lon,
            args.max_lon,
        )

        selected = read_inventory(
            inventory_file,
            stations,
            args.start_year,
            args.end_year,
        )

        if not selected:
            raise ValueError(
                "No NOAA stations with TMAX, TMIN or PRCP coverage "
                "were found inside the selected region and years."
            )

        print(f"Selected NOAA stations: {len(selected)}")
        print("Downloading and preparing station records...")

        counts = {
            "stations_selected": len(selected),
            "station_files_available": 0,
            "station_files_missing": 0,
            "records_seen": 0,
            "rows_written": 0,
            "valid_rows": 0,
            "missing_rows": 0,
            "quality_flagged_rows": 0,
            "no_source_rows": 0,
            "invalid_values": 0,
            "invalid_lines": 0,
            "rejected_rows": 0,
            "trace_precipitation_rows": 0,
        }

        fd, temp_csv = tempfile.mkstemp(
            prefix=".noaa_normalized_",
            suffix=".tmp",
            dir=OUT_DIR,
        )

        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(
                    handle,
                    fieldnames=SCHEMA_COLUMNS,
                    lineterminator="\n",
                )
                writer.writeheader()

                for station_id in sorted(selected):
                    station_path = STATION_DIR / f"{station_id}.dly"
                    station_url = f"{BASE_URL}/all/{station_id}.dly"

                    available = download_file(
                        station_url,
                        station_path,
                        args.refresh,
                        missing_ok=True,
                    )

                    if not available:
                        counts["station_files_missing"] += 1
                        continue

                    counts["station_files_available"] += 1

                    process_station_file(
                        station_path,
                        station_id,
                        selected[station_id],
                        start_date,
                        end_date,
                        writer,
                        counts,
                    )

                handle.flush()
                os.fsync(handle.fileno())

            if counts["valid_rows"] == 0:
                raise ValueError("NOAA collection produced no valid measurements")

            os.replace(temp_csv, output_csv)

        except Exception:
            if os.path.exists(temp_csv):
                os.unlink(temp_csv)
            raise

        report = {
            "source": SOURCE,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "region": {
                "min_latitude": args.min_lat,
                "max_latitude": args.max_lat,
                "min_longitude": args.min_lon,
                "max_longitude": args.max_lon,
            },
            "variables": VARIABLE_UNITS,
            "schema": list(SCHEMA_COLUMNS),
            "output_csv": str(output_csv.relative_to(PROJECT_ROOT)),
            "counts": counts,
            "stations": [
                {
                    "station_id": station_id,
                    "name": stations[station_id]["name"],
                    "latitude": stations[station_id]["latitude"],
                    "longitude": stations[station_id]["longitude"],
                    "available_elements": sorted(selected[station_id]),
                }
                for station_id in sorted(selected)
            ],
        }

        write_json_atomic(report_json, report)

        print("\nNOAA collection completed.")
        print(f"Stations selected: {counts['stations_selected']}")
        print(f"Station files available: {counts['station_files_available']}")
        print(f"Rows written: {counts['rows_written']:,}")
        print(f"Valid measurements: {counts['valid_rows']:,}")
        print(f"Missing rows: {counts['missing_rows']:,}")
        print(f"Quality-flagged rows: {counts['quality_flagged_rows']:,}")
        print(f"CSV: {output_csv.relative_to(PROJECT_ROOT)}")
        print(f"Report: {report_json.relative_to(PROJECT_ROOT)}")

    except (OSError, ValueError, HTTPError) as error:
        sys.exit(f"NOAA collection failed: {error}")


if __name__ == "__main__":
    main()