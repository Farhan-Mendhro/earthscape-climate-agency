#!/usr/bin/env python3
"""Mapper for cleaning EarthScape climate records.

Reads CSV as a stream (never loads all of stdin into memory).
Input format (CSV): source,location,date,variable,value,unit
Missing (-999, blank, tokens) and invalid values are rejected.
Output format (TSV): source|location|date|variable|unit\tvalue
"""

import csv
import math
import sys
from datetime import datetime

MISSING_TOKENS = {"", "na", "n/a", "null", "none", "nan", "missing"}
MISSING_NUMBERS = {-999.0, -999.9, -9999.0}


def count(name):
    sys.stderr.write(f"reporter:counter:EarthScape,{name},1\n")


def is_valid_iso_date(date_str):
    """Return True if date_str is a valid strict YYYY-MM-DD ISO date."""
    if len(date_str) != 10:
        return False
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def parse_valid_value(value_str):
    """Return normalized finite float string, or None if missing/invalid."""
    cleaned = value_str.strip()
    if cleaned.lower() in MISSING_TOKENS:
        count("CLEAN_MISSING")
        return None
    try:
        val = float(cleaned)
    except ValueError:
        count("CLEAN_INVALID_VALUE")
        return None
    if not math.isfinite(val):
        count("CLEAN_NON_FINITE")
        return None
    if val in MISSING_NUMBERS:
        count("CLEAN_MISSING")
        return None
    return cleaned


def main():
    # Stream rows one at a time directly from sys.stdin
    reader = csv.reader(sys.stdin)
    for row in reader:
        if not row:
            continue

        # Skip header row if present
        if len(row) >= 6 and row[0].strip().lower() == "source" and row[2].strip().lower() == "date":
            continue

        if len(row) != 6:
            count("CLEAN_BAD_COLUMN_COUNT")
            continue

        source = row[0].strip()
        location = row[1].strip()
        date_str = row[2].strip()
        variable = row[3].strip()
        value_raw = row[4]
        unit = row[5].strip()

        if not source or not location or not variable or not unit:
            count("CLEAN_EMPTY_FIELD")
            continue

        if any("|" in part or "\t" in part for part in (source, location, date_str, variable, unit)):
            count("CLEAN_BAD_DELIMITER")
            continue

        if not is_valid_iso_date(date_str):
            count("CLEAN_INVALID_DATE")
            continue

        value_str = parse_valid_value(value_raw)
        if value_str is None:
            continue

        key = f"{source}|{location}|{date_str}|{variable}|{unit}"
        print(f"{key}\t{value_str}")
        count("CLEAN_MAP_OK")


if __name__ == "__main__":
    main()
