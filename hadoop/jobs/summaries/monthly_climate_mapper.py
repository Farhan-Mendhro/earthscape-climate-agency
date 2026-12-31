#!/usr/bin/env python3
"""Hadoop Streaming mapper for EarthScape monthly climate summaries.

Input CSV columns, in this exact order:
    source,location,date,variable,value,unit

Output is tab-separated and grouped by source, location, year, month,
variable and unit. Missing and invalid values are counted, not changed to zero.
"""
import csv
import math
import sys
from datetime import datetime

COLUMNS = ("source", "location", "date", "variable", "value", "unit")
MISSING_TOKENS = {"", "na", "n/a", "nan", "null", "none", "missing"}
MISSING_NUMBERS = {-999.0, -999.9, -9999.0}
DATE_FORMATS = ("%Y-%m-%d", "%Y%m%d")


def clean(text):
    return " ".join(text.split())


def parse_date(text):
    day = text.replace("T", " ").split(" ")[0]
    if len(day) not in (8, 10):
        return None
    for date_format in DATE_FORMATS:
        try:
            parsed = datetime.strptime(day, date_format)
            return str(parsed.year), "%02d" % parsed.month
        except ValueError:
            continue
    return None


def parse_value(text):
    if text.lower() in MISSING_TOKENS:
        return "MISSING", "NA"
    try:
        number = float(text)
    except ValueError:
        return "INVALID", "NA"
    if not math.isfinite(number):
        return "INVALID", "NA"
    if number in MISSING_NUMBERS:
        return "MISSING", "NA"
    return "OK", repr(number)


def count(name):
    sys.stderr.write("reporter:counter:EarthScape,%s,1\n" % name)


def map_line(line):
    if not line.strip():
        return None
    try:
        fields = next(csv.reader([line], strict=True))
    except csv.Error:
        count("SKIPPED_MALFORMED_CSV")
        return None

    fields = [clean(field) for field in fields]
    if tuple(field.lower() for field in fields) == COLUMNS:
        return None
    if len(fields) != len(COLUMNS):
        count("SKIPPED_WRONG_COLUMN_COUNT")
        return None

    row = dict(zip(COLUMNS, fields))
    if not all(row[name] for name in ("source", "location", "variable", "unit")):
        count("SKIPPED_MISSING_KEY_FIELD")
        return None

    year_month = parse_date(row["date"])
    if year_month is None:
        count("SKIPPED_BAD_DATE")
        return None

    status, value = parse_value(row["value"])
    count("VALUES_" + status)
    return "\t".join((
        row["source"], row["location"], year_month[0], year_month[1],
        row["variable"], row["unit"], status, value,
    ))


def main():
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    for raw in sys.stdin.buffer:
        try:
            line = raw.decode("utf-8-sig").rstrip("\r\n")
        except UnicodeDecodeError:
            count("SKIPPED_BAD_ENCODING")
            continue
        output = map_line(line)
        if output is not None:
            print(output)


if __name__ == "__main__":
    main()
