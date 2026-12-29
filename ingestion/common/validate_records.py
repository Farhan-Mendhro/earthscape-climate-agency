"""Validation helpers for raw and normalized climate records."""

import math
from datetime import datetime

from ingestion.common.climate_schema import (
    MISSING_NUMBERS,
    MISSING_TOKENS,
    SCHEMA_COLUMNS,
)


def parse_finite_float(raw, field_name):
    """Parse a finite floating-point number or raise ValueError."""
    text = (raw or "").strip()
    try:
        number = float(text)
    except ValueError as exc:
        raise ValueError(f"Invalid {field_name}: {text!r}") from exc
    if not math.isfinite(number):
        raise ValueError(f"Non-finite {field_name}: {text!r}")
    return number


def parse_int(raw, field_name):
    """Parse a strict integer string or raise ValueError."""
    text = (raw or "").strip()
    try:
        return int(text)
    except ValueError as exc:
        raise ValueError(f"Invalid integer for {field_name}: {text!r}") from exc


def parse_climate_value(raw):
    """Classify a raw climate measurement.

    Returns (status, normalized_value) where status is one of:
    - "OK": valid finite number as text (original precision kept)
    - "MISSING": empty string "" (never converted to zero)
    - "INVALID": reason string describing why the value was rejected
    """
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
    """Check that latitude and longitude are in valid geographic bounds."""
    if not -90.0 <= lat <= 90.0:
        raise ValueError(f"Latitude out of range (-90 to 90): {lat}")
    if not -180.0 <= lon <= 180.0:
        raise ValueError(f"Longitude out of range (-180 to 180): {lon}")


def validate_normalized_row(row):
    """Verify a dict matches the common climate schema and basic rules."""
    for col in SCHEMA_COLUMNS:
        if col not in row:
            return False, f"missing_column:{col}"

    for col in ("source", "location", "date", "variable", "unit"):
        if not str(row[col]).strip():
            return False, f"empty_required_field:{col}"

    try:
        datetime.strptime(row["date"], "%Y-%m-%d")
    except ValueError:
        return False, f"invalid_date:{row['date']!r}"

    # Empty string is valid because missing measurements must be preserved
    if row["value"] != "":
        try:
            parse_finite_float(row["value"], "value")
        except ValueError as exc:
            return False, str(exc)

    return True, ""
