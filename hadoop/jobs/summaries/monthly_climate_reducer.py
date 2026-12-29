#!/usr/bin/env python3
"""Hadoop Streaming reducer for EarthScape monthly climate summaries.

Input: mapper output sorted by the first six tab-separated fields.
Output columns:
source, location, year, month, variable, unit, average, minimum, maximum,
monthly_total, valid_count, missing_count, invalid_count

monthly_total is calculated for precipitation variables only. It is NA for
variables such as temperature, humidity and wind speed.
"""
import math
import sys
from array import array
from itertools import groupby

KEY_FIELDS = 6
TOTAL_FIELDS = KEY_FIELDS + 2
PRECIPITATION_VARIABLES = {"PRECTOTCORR", "PRCP", "PRECIPITATION"}


def count(name):
    sys.stderr.write("reporter:counter:EarthScape,%s,1\n" % name)


def read_records(stream):
    for raw in stream:
        try:
            fields = raw.decode("utf-8").rstrip("\r\n").split("\t")
        except UnicodeDecodeError:
            count("REDUCER_BAD_LINE")
            continue
        if len(fields) != TOTAL_FIELDS:
            count("REDUCER_BAD_LINE")
            continue

        status, text = fields[KEY_FIELDS:]
        value = None
        if status == "OK":
            try:
                value = float(text)
            except ValueError:
                count("REDUCER_BAD_LINE")
                continue
            if not math.isfinite(value):
                count("REDUCER_BAD_LINE")
                continue
        elif status not in ("MISSING", "INVALID"):
            count("REDUCER_BAD_LINE")
            continue

        yield tuple(fields[:KEY_FIELDS]), status, value


def summarise(key, records):
    values = array("d")
    missing = 0
    invalid = 0

    for _, status, value in records:
        if status == "OK":
            values.append(value)
        elif status == "MISSING":
            missing += 1
        else:
            invalid += 1

    if values:
        average = repr(round(math.fsum(values) / len(values), 6))
        minimum = repr(min(values))
        maximum = repr(max(values))
    else:
        average = minimum = maximum = "NA"

    monthly_total = "NA"
    if key[4].upper() in PRECIPITATION_VARIABLES and values:
        monthly_total = repr(round(math.fsum(values), 6))

    return "\t".join(
        list(key) + [average, minimum, maximum, monthly_total,
                     str(len(values)), str(missing), str(invalid)]
    )


def main():
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    previous = None

    for key, records in groupby(
        read_records(sys.stdin.buffer), key=lambda record: record[0]
    ):
        if previous is not None and key < previous:
            sys.exit(
                "ERROR: input is not sorted by the first 6 fields. "
                "Configure Hadoop Streaming to use 6 key fields."
            )
        previous = key
        print(summarise(key, records))


if __name__ == "__main__":
    main()
