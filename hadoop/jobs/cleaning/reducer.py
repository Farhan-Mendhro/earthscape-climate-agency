#!/usr/bin/env python3
"""Reducer for deduplicating cleaned EarthScape climate records.

Input format (TSV): source|location|date|variable|unit\tvalue
Output format (CSV): source,location,date,variable,value,unit
"""

import sys


def main():
    seen_keys = set()

    for line in sys.stdin:
        line = line.strip()
        if not line or "\t" not in line:
            continue

        key, value_str = line.split("\t", 1)
        if key in seen_keys:
            # Duplicate record for the same source, location, date, variable, and unit
            continue

        seen_keys.add(key)
        parts = key.split("|")
        if len(parts) != 5:
            continue

        source, location, date_str, variable, unit = parts
        print(f"{source},{location},{date_str},{variable},{value_str},{unit}")


if __name__ == "__main__":
    main()
