#!/usr/bin/env python3
"""Mapper for pairing climate variables on the same source, location, and date.

Input format (CSV): source,location,date,variable,value,unit
Output format (TSV): source|location|date\tvariable=value
"""

import csv
import io
import sys


def parse_value(raw_val):
    """Return float value or None if missing/invalid."""
    if raw_val is None:
        return None
    text = raw_val.strip().lower()
    if text in ("", "na", "n/a", "null", "none", "nan", "missing"):
        return None
    try:
        num = float(text)
    except ValueError:
        return None
    if num != num or num in (float("inf"), float("-inf")):
        return None
    return num


def main():
    reader = csv.reader(io.StringIO(sys.stdin.read()))
    for row in reader:
        if not row or len(row) != 6:
            continue
        if row[0].strip().lower() == "source" and row[2].strip().lower() == "date":
            continue

        source = row[0].strip()
        location = row[1].strip()
        date_str = row[2].strip()
        variable = row[3].strip()
        value = parse_value(row[4])

        if value is None or not source or not location or not date_str or not variable:
            continue

        key = f"{source}|{location}|{date_str}"
        print(f"{key}\t{variable}={value}")


if __name__ == "__main__":
    main()
