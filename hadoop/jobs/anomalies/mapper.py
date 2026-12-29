#!/usr/bin/env python3
"""Mapper for EarthScape climate anomaly detection.

Reads CSV as a stream: source,location,date,variable,value,unit
Rejects missing (-999, blank, tokens), non-numeric, non-finite values,
and invalid ISO dates.
Emits key: source|location|variable|unit|month
Emits value: year,month,day,value
"""

import csv
import math
import sys
from datetime import datetime

MISSING_TOKENS = {"", "na", "n/a", "null", "none", "nan", "missing"}
MISSING_NUMBERS = {-999.0, -999.9, -9999.0}


def count(name):
    sys.stderr.write(f"reporter:counter:EarthScape,{name},1\n")


def parse_iso_date(date_str):
    """Return (year, month, day) strings if date_str is strict YYYY-MM-DD, else None."""
    if len(date_str) != 10:
        return None
    try:
        parsed = datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        return None
    return str(parsed.year), f"{parsed.month:02d}", f"{parsed.day:02d}"


def parse_value(raw_val):
    """Return finite float value or None if missing/invalid."""
    text = (raw_val or "").strip()
    if text.lower() in MISSING_TOKENS:
        count("ANOMALY_MISSING")
        return None
    try:
        num = float(text)
    except ValueError:
        count("ANOMALY_INVALID_VALUE")
        return None
    if not math.isfinite(num):
        count("ANOMALY_NON_FINITE")
        return None
    if num in MISSING_NUMBERS:
        count("ANOMALY_MISSING")
        return None
    return num


def main():
    reader = csv.reader(sys.stdin)
    for row in reader:
        if not row:
            continue
        if len(row) >= 6 and row[0].strip().lower() == "source" and row[2].strip().lower() == "date":
            continue
        if len(row) != 6:
            count("ANOMALY_BAD_COLUMN_COUNT")
            continue

        source = row[0].strip()
        location = row[1].strip()
        date_str = row[2].strip()
        variable = row[3].strip()
        unit = row[5].strip()

        if not source or not location or not variable or not unit:
            count("ANOMALY_EMPTY_FIELD")
            continue

        if any("|" in part or "\t" in part for part in (source, location, variable, unit)):
            count("ANOMALY_BAD_DELIMITER")
            continue

        parsed_date = parse_iso_date(date_str)
        if parsed_date is None:
            count("ANOMALY_INVALID_DATE")
            continue

        value = parse_value(row[4])
        if value is None:
            continue

        year, month, day = parsed_date
        key = f"{source}|{location}|{variable}|{unit}|{month}"
        print(f"{key}\t{year},{month},{day},{value}")
        count("ANOMALY_MAP_OK")


if __name__ == "__main__":
    main()
