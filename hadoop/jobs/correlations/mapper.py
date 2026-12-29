#!/usr/bin/env python3
"""Mapper for pairing climate variables on the same source, location, and date.

Reads CSV as a stream: source,location,date,variable,value,unit
Rejects missing (-999, blank, tokens), non-numeric, non-finite values,
and invalid ISO dates.

Output format (TSV, secondary sort on source|location then date):
    source|location\tdate\tvariable\tunit\tvalue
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
    """Return True if date_str is strict YYYY-MM-DD."""
    if len(date_str) != 10:
        return False
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def parse_value(raw_val):
    """Return finite float value or None if missing/invalid."""
    text = (raw_val or "").strip()
    if text.lower() in MISSING_TOKENS:
        count("CORR_MISSING")
        return None
    try:
        num = float(text)
    except ValueError:
        count("CORR_INVALID_VALUE")
        return None
    if not math.isfinite(num):
        count("CORR_NON_FINITE")
        return None
    if num in MISSING_NUMBERS:
        count("CORR_MISSING")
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
            count("CORR_BAD_COLUMN_COUNT")
            continue

        source = row[0].strip()
        location = row[1].strip()
        date_str = row[2].strip()
        variable = row[3].strip()
        unit = row[5].strip()

        if not source or not location or not variable or not unit:
            count("CORR_EMPTY_FIELD")
            continue

        if any("|" in part or "\t" in part for part in (source, location, date_str, variable, unit)):
            count("CORR_BAD_DELIMITER")
            continue

        if not is_valid_iso_date(date_str):
            count("CORR_INVALID_DATE")
            continue

        value = parse_value(row[4])
        if value is None:
            continue

        # Field 1 partitions all dates for the same source|location together;
        # field 2 sorts them chronologically inside the reducer.
        print(f"{source}|{location}\t{date_str}\t{variable}\t{unit}\t{value}")
        count("CORR_MAP_OK")


if __name__ == "__main__":
    main()
