"""Validation and CSV helpers for EarthScape climate records."""

import csv
import math
import os
import tempfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from ingestion.common.climate_schema import (
    MISSING_NUMBERS,
    MISSING_TOKENS,
    PRECIPITATION_VARIABLES,
    SCHEMA_COLUMNS,
)


# Used internally when two different readings exist for one date.
CONFLICT = object()


def parse_finite_float(raw, field_name):
    """Convert text into a finite number."""
    text = (raw or "").strip()

    try:
        number = float(text)
    except ValueError as exc:
        raise ValueError(
            f"Invalid {field_name}: {text!r}"
        ) from exc

    if not math.isfinite(number):
        raise ValueError(
            f"Non-finite {field_name}: {text!r}"
        )

    return number


def parse_int(raw, field_name):
    """Convert text into an integer."""
    text = (raw or "").strip()

    try:
        return int(text)
    except ValueError as exc:
        raise ValueError(
            f"Invalid integer for {field_name}: {text!r}"
        ) from exc


def parse_climate_value(raw):
    """Identify valid, missing and invalid climate measurements."""
    text = (raw or "").strip()

    if text.lower() in MISSING_TOKENS:
        return "MISSING", ""

    try:
        number = float(text)
    except ValueError:
        return "INVALID", f"non_numeric_value: {text!r}"

    if not math.isfinite(number):
        return "INVALID", f"non_finite_value: {text!r}"

    if number in MISSING_NUMBERS:
        return "MISSING", ""

    return "OK", text


def validate_lat_lon(lat, lon):
    """Check that latitude and longitude are within valid ranges."""
    if not -90.0 <= lat <= 90.0:
        raise ValueError(f"Latitude out of range: {lat}")

    if not -180.0 <= lon <= 180.0:
        raise ValueError(f"Longitude out of range: {lon}")


def valid_measurement(variable, value):
    """Check basic physical limits for selected climate variables."""
    if variable in PRECIPITATION_VARIABLES and value < 0:
        return False

    if variable == "RH2M" and not 0 <= value <= 100:
        return False

    if variable == "WS10M" and value < 0:
        return False

    return True


def validate_normalized_row(row):
    """Check whether a record follows the shared climate schema."""
    for column in SCHEMA_COLUMNS:
        if column not in row:
            return False, f"missing_column:{column}"

    for column in ("source", "location", "date", "variable", "unit"):
        value = row[column]

        if value is None or not str(value).strip():
            return False, f"empty_required_field:{column}"

    date_text = str(row["date"]).strip()

    try:
        parsed_date = date.fromisoformat(date_text)
    except ValueError:
        return False, f"invalid_date:{date_text!r}"

    if parsed_date.isoformat() != date_text:
        return False, f"invalid_date:{date_text!r}"

    raw_value = row["value"]

    # An empty value is the standard representation of missing data.
    if raw_value is None or str(raw_value).strip() == "":
        return True, ""

    status, result = parse_climate_value(raw_value)

    if status != "OK":
        return False, f"measurement_not_normalized:{result}"

    number = float(result)
    variable = str(row["variable"]).strip().upper()

    if not valid_measurement(variable, number):
        return False, f"invalid_measurement:{variable}"

    return True, ""


def check_paths(inputs, outputs, overwrite=False):
    """Check input and output paths before a script starts."""
    input_paths = [
        Path(path).expanduser()
        for path in inputs
        if path is not None and str(path).strip()
    ]

    output_paths = [
        Path(path).expanduser()
        for path in outputs
        if path is not None and str(path).strip()
    ]

    input_resolved = set()

    for path in input_paths:
        if not path.exists():
            raise FileNotFoundError(f"Input file does not exist: {path}")

        if not path.is_file():
            raise ValueError(f"Input path is not a file: {path}")

        input_resolved.add(path.resolve())

    output_resolved = set()

    for path in output_paths:
        resolved = path.resolve()

        if resolved in input_resolved:
            raise ValueError(
                f"Output cannot overwrite an input file: {path}"
            )

        if resolved in output_resolved:
            raise ValueError(f"Output paths must be different: {path}")

        output_resolved.add(resolved)

        if path.exists():
            if path.is_dir():
                raise ValueError(f"Output path is a directory: {path}")

            if not overwrite:
                raise FileExistsError(
                    f"Output already exists. Use --overwrite: {path}"
                )


def measured(days):
    """Return only valid numeric measurements from a group of days."""
    values = []

    for value in days:
        if value is None:
            continue

        try:
            number = float(value)
        except (TypeError, ValueError):
            continue

        if math.isfinite(number):
            values.append(number)

    return values


def load_daily(path, keep=None):
    """Read daily climate records and group them by month.

    Each key has this format:
    source, location, variable, unit, year, month

    Missing days are retained as None.
    Identical duplicates are counted once.
    Conflicting duplicates are rejected.
    """
    months_by_day = defaultdict(dict)
    counts = Counter()

    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)

        if tuple(reader.fieldnames or ()) != SCHEMA_COLUMNS:
            raise ValueError(
                "Input CSV must use the standard six-column climate schema."
            )

        for row in reader:
            counts["rows_seen"] += 1

            if any(value is None for value in row.values()):
                counts["invalid_rows"] += 1
                continue

            source = (row["source"] or "").strip()
            location = (row["location"] or "").strip()
            variable = (row["variable"] or "").strip().upper()
            unit = (row["unit"] or "").strip()
            date_text = (row["date"] or "").strip()

            if not source or not location or not variable or not unit:
                counts["invalid_rows"] += 1
                continue

            if keep is not None and not keep(source, location, variable):
                counts["filtered_rows"] += 1
                continue

            try:
                parsed_date = date.fromisoformat(date_text)
            except ValueError:
                counts["invalid_rows"] += 1
                continue

            if parsed_date.isoformat() != date_text:
                counts["invalid_rows"] += 1
                continue

            raw_value = row["value"] or ""
            status, result = parse_climate_value(raw_value)

            if status == "OK":
                number = float(result)

                if not valid_measurement(variable, number):
                    status = "INVALID"

            if status == "OK":
                identity = ("OK", number)
                daily_value = number
                counts["valid_rows"] += 1

            elif status == "MISSING":
                identity = ("MISSING", None)
                daily_value = None
                counts["missing_rows"] += 1

            else:
                identity = ("INVALID", raw_value.strip())
                daily_value = None
                counts["invalid_rows"] += 1

            key = (
                source,
                location,
                variable,
                unit,
                parsed_date.year,
                parsed_date.month,
            )

            daily_records = months_by_day[key]
            day_key = date_text

            if day_key not in daily_records:
                daily_records[day_key] = (identity, daily_value)

            else:
                previous = daily_records[day_key]

                if previous is CONFLICT:
                    continue

                previous_identity, _ = previous

                if previous_identity == identity:
                    counts["exact_duplicates"] += 1
                else:
                    daily_records[day_key] = CONFLICT
                    counts["conflicting_duplicates"] += 1

    months = {}

    for key, daily_records in months_by_day.items():
        values = []

        for identity in daily_records.values():
            if identity is CONFLICT:
                values.append(None)
            else:
                values.append(identity[1])

        months[key] = values

    return months, counts


def report_skipped(counts):
    """Print a small report of accepted and rejected records."""
    print(f"Rows read: {counts['rows_seen']:,}")
    print(f"Valid readings: {counts['valid_rows']:,}")
    print(f"Missing readings: {counts['missing_rows']:,}")
    print(f"Invalid readings: {counts['invalid_rows']:,}")
    print(f"Exact duplicates: {counts['exact_duplicates']:,}")
    print(f"Conflicting duplicates: {counts['conflicting_duplicates']:,}")

    if counts["filtered_rows"]:
        print(f"Filtered readings: {counts['filtered_rows']:,}")


def write_rows(path, fieldnames, rows):
    """Write CSV rows safely without leaving a partial output file."""
    target = Path(path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)

    file_descriptor, temporary_path = tempfile.mkstemp(
        prefix=".earthscape_",
        suffix=".tmp",
        dir=target.parent,
    )

    try:
        with os.fdopen(
            file_descriptor,
            "w",
            encoding="utf-8",
            newline="",
        ) as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=fieldnames,
                extrasaction="ignore",
                lineterminator="\n",
            )

            writer.writeheader()
            writer.writerows(rows)

        os.replace(temporary_path, target)

    except Exception:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)

        raise