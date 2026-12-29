#!/usr/bin/env python3
"""Mapper for cleaning EarthScape climate records.

Input format (CSV): source,location,date,variable,value,unit
Missing measurements are skipped (never treated as zero).
Output format (TSV): source|location|date|variable|unit\tvalue
"""

import csv
import datetime
import io
import sys


def is_valid_date(date_str):
    """Return True if date_str matches YYYY-MM-DD."""
    try:
        datetime.datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def is_missing_or_invalid_value(value_str):
    """Return True if value_str is missing or not a finite float."""
    if value_str is None:
        return True
    cleaned = value_str.strip().lower()
    if cleaned in ("", "na", "n/a", "null", "none", "nan", "missing"):
        return True
    try:
        val = float(cleaned)
    except ValueError:
        return True
    # Reject NaN or infinite numbers
    if val != val or val in (float("inf"), float("-inf")):
        return True
    return False


def main():
    reader = csv.reader(io.StringIO(sys.stdin.read()))
    for row in reader:
        if not row:
            continue

        # Skip header row if present
        if len(row) >= 6 and row[0].strip().lower() == "source" and row[2].strip().lower() == "date":
            continue

        if len(row) != 6:
            continue

        source = row[0].strip()
        location = row[1].strip()
        date_str = row[2].strip()
        variable = row[3].strip()
        value_str = row[4].strip()
        unit = row[5].strip()

        if not source or not location or not variable or not unit:
            continue

        if not is_valid_date(date_str):
            continue

        if is_missing_or_invalid_value(value_str):
            continue

        value = float(value_str)
        key = f"{source}|{location}|{date_str}|{variable}|{unit}"
        print(f"{key}\t{value}")


if __name__ == "__main__":
    main()
