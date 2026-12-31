"""Shared climate record schema and helper functions for EarthScape."""

import calendar
from datetime import date, timedelta


# Exact column order used throughout the project.
SCHEMA_COLUMNS = (
    "source",
    "location",
    "date",
    "variable",
    "value",
    "unit",
)


# Data source names.
NASA_POWER_SOURCE = "NASA_POWER"
NOAA_GHCN_DAILY_SOURCE = "NOAA_GHCN_DAILY"
SIMULATED_SOURCE = "SIMULATED"


# NASA POWER parameter units.
PARAMETER_UNITS = {
    "T2M": "C",
    "PRECTOTCORR": "mm/day",
    "RH2M": "%",
    "WS10M": "m/s",
}


# NOAA GHCN-Daily variable units.
NOAA_VARIABLE_UNITS = {
    "TMAX": "C",
    "TMIN": "C",
    "PRCP": "mm",
}


# Temperature variables used by the project.
TEMPERATURE_VARIABLES = {
    "T2M",
    "TMAX",
    "TMIN",
}


# Precipitation variables used by the project.
PRECIPITATION_VARIABLES = {
    "PRECTOTCORR",
    "PRCP",
    "PRECIPITATION",
}


# Text values treated as missing measurements.
MISSING_TOKENS = {
    "",
    "na",
    "n/a",
    "nan",
    "null",
    "none",
    "missing",
}


# Numeric values treated as missing measurements.
MISSING_NUMBERS = {
    -999.0,
    -999.9,
    -9999.0,
}


def format_location_id(lat, lon):
    """Create a stable location ID from latitude and longitude."""
    return f"lat_{lat:.3f}_lon_{lon:.3f}"


def year_doy_to_date(year, doy):
    """Convert year and day-of-year into a YYYY-MM-DD date."""
    max_doy = 366 if calendar.isleap(year) else 365

    if not 1 <= doy <= max_doy:
        raise ValueError(
            f"DOY {doy} is out of range for year {year}"
        )

    resolved = date(year, 1, 1) + timedelta(days=doy - 1)

    return resolved.isoformat()


def make_climate_row(source, location, date_str, variable, value, unit):
    """Create a climate record using the shared column names."""
    return {
        "source": source,
        "location": location,
        "date": date_str,
        "variable": variable,
        "value": value,
        "unit": unit,
    }