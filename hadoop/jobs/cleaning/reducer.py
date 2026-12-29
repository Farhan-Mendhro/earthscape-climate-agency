#!/usr/bin/env python3
"""Reducer for deduplicating cleaned EarthScape climate records.

Expects mapper output sorted by key.
Exact duplicates are emitted once. Conflicting values for the same key
are rejected with a warning instead of silently picking one.

Input format (TSV): source|location|date|variable|unit\tvalue
Output format (CSV): source,location,date,variable,value,unit
"""

import math
import sys


def count(name):
    sys.stderr.write(f"reporter:counter:EarthScape,{name},1\n")


def flush_key(key, values, first_text):
    """Emit one row if all values agree; reject if conflicting values exist."""
    if key is None or not values:
        return
    if len(values) > 1:
        count("CLEAN_DUPLICATE_CONFLICT")
        sys.stderr.write(
            f"WARNING: Conflicting values dropped for {key}: {sorted(values)}\n"
        )
        return

    parts = key.split("|")
    if len(parts) != 5:
        count("CLEAN_REDUCER_BAD_KEY")
        return

    source, location, date_str, variable, unit = parts
    print(f"{source},{location},{date_str},{variable},{first_text},{unit}")
    count("CLEAN_KEPT")


def main():
    current_key = None
    seen_values = set()
    first_text = None

    for line in sys.stdin:
        line = line.strip()
        if not line or "\t" not in line:
            count("CLEAN_REDUCER_BAD_LINE")
            continue

        key, value_str = line.split("\t", 1)
        try:
            value_num = float(value_str)
        except ValueError:
            count("CLEAN_REDUCER_BAD_VALUE")
            continue
        if not math.isfinite(value_num):
            count("CLEAN_REDUCER_BAD_VALUE")
            continue

        if current_key is None:
            current_key = key
            seen_values = {value_num}
            first_text = value_str
        elif key == current_key:
            if value_num in seen_values:
                count("CLEAN_EXACT_DUPLICATE")
            else:
                seen_values.add(value_num)
        else:
            flush_key(current_key, seen_values, first_text)
            current_key = key
            seen_values = {value_num}
            first_text = value_str

    flush_key(current_key, seen_values, first_text)


if __name__ == "__main__":
    main()
