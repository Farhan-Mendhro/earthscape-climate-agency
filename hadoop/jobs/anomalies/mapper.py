#!/usr/bin/env python3
"""Mapper for EarthScape climate anomaly detection.

Reads 6-column records (source,location,date,variable,value,unit).
Skips missing or non-numeric values (never treated as zero).
Emits key: source|location|variable|unit
Emits value: year,month,day,value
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
        unit = row[5].strip()

        if value is None or len(date_str) < 10:
            continue

        date_parts = date_str.split("-")
        if len(date_parts) != 3:
            continue

        year, month, day = date_parts[0], date_parts[1], date_parts[2]
        key = f"{source}|{location}|{variable}|{unit}"
        print(f"{key}\t{year},{month},{day},{value}")


if __name__ == "__main__":
    main()
