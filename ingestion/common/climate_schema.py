"""Shared climate record schema and helper functions for EarthScape ingestion."""

import calendar
from datetime import date, timedelta

# Exact column order expected by Hadoop Streaming jobs and analytics scripts
SCHEMA_COLUMNS = ("source", "location", "date", "variable", "value", "unit")

NASA_POWER_SOURCE = "NASA_POWER"

# Standard units for the supported NASA POWER variables
PARAMETER_UNITS = {
    "T2M": "C",
    "PRECTOTCORR": "mm/day",
    "RH2M": "%",
    "WS10M": "m/s",
}

# Values treated as missing (preserved as empty string in normalized CSV)
MISSING_TOKENS = {"", "na", "n/a", "nan", "null", "none"}
MISSING_NUMBERS = {-999.0}


def format_location_id(lat, lon):
    """Build a stable, readable location ID from latitude and longitude."""
    return f"lat_{lat:.3f}_lon_{lon:.3f}"


def year_doy_to_date(year, doy):
    """Convert YEAR and day-of-year (DOY) to YYYY-MM-DD, validating leap years."""
    max_doy = 366 if calendar.isleap(year) else 365
    if not 1 <= doy <= max_doy:
        raise ValueError(f"DOY {doy} is out of range for year {year} (1-{max_doy})")
    resolved = date(year, 1, 1) + timedelta(days=doy - 1)
    return resolved.isoformat()


def make_climate_row(source, location, date_str, variable, value, unit):
    """Return a dict matching SCHEMA_COLUMNS."""
    return {
        "source": source,
        "location": location,
        "date": date_str,
        "variable": variable,
        "value": value,
        "unit": unit,
    }
