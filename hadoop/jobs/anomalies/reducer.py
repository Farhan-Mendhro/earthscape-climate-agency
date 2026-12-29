#!/usr/bin/env python3
"""Reducer for EarthScape climate anomaly detection.

Matches the standalone analytics script's robust median/MAD method:
- Uses individual previous-year readings from the SAME calendar month
  (never compares daily readings against annual monthly averages).
- Removes exact duplicates and drops conflicting duplicate dates.
- Baseline requires MIN_BASELINE_YEARS prior years and MIN_BASELINE_RECORDS readings.
- Modified z-score: 0.6745 * (value - median) / MAD
  (falls back to mean absolute deviation when MAD is 0 and baseline varies).
"""

import math
import statistics
import sys
from collections import defaultdict

MIN_BASELINE_YEARS = 3
MIN_BASELINE_RECORDS = 10
ANOMALY_THRESHOLD = 3.5


def count(name):
    sys.stderr.write(f"reporter:counter:EarthScape,{name},1\n")


def deduplicate(records):
    """Collapse exact duplicates and drop conflicting values on the same date."""
    by_date = defaultdict(list)
    for rec in records:
        year, month, day, val = rec
        by_date[(year, month, day)].append(val)

    clean = []
    for (year, month, day), vals in sorted(by_date.items()):
        unique_vals = set(vals)
        if len(unique_vals) > 1:
            count("ANOMALY_DUPLICATE_CONFLICT")
            continue
        if len(vals) > 1:
            count("ANOMALY_EXACT_DUPLICATE")
        clean.append((year, month, day, vals[0]))
    return clean


def process_group(key, raw_records):
    """Evaluate records for one source|location|variable|unit|month group."""
    parts = key.split("|")
    if len(parts) != 5:
        count("ANOMALY_BAD_KEY")
        return
    source, location, variable, unit, _month = parts

    records = deduplicate(raw_records)

    # Group clean readings by integer year for fast prior-year lookups
    readings_by_year = defaultdict(list)
    for year, _month_s, _day, val in records:
        readings_by_year[year].append(val)

    # Evaluate each reading against all prior-year readings from the same month
    for year, month, day, val in records:
        prior_years = [y for y in readings_by_year if y < year]
        if len(prior_years) < MIN_BASELINE_YEARS:
            continue

        baseline_vals = []
        for y in prior_years:
            baseline_vals.extend(readings_by_year[y])

        if len(baseline_vals) < MIN_BASELINE_RECORDS:
            continue

        median = statistics.median(baseline_vals)
        deviations = [abs(x - median) for x in baseline_vals]
        mad = statistics.median(deviations)
        difference = val - median

        if mad > 0:
            score = 0.6745 * difference / mad
        elif any(deviations):
            mean_dev = statistics.fmean(deviations)
            score = difference / (1.253314 * mean_dev)
        else:
            count("ANOMALY_NO_VARIABILITY")
            continue

        if abs(score) > ANOMALY_THRESHOLD:
            date_str = f"{year}-{month}-{day}"
            print(
                f"{source},{location},{date_str},{variable},{val},{unit},"
                f"baseline_median={median:.4f},baseline_mad={mad:.4f},"
                f"baseline_years={len(prior_years)},baseline_n={len(baseline_vals)},"
                f"score={score:.3f}"
            )
            count("ANOMALY_FLAGGED")


def main():
    current_key = None
    records = []

    for line in sys.stdin:
        line = line.strip()
        if not line or "\t" not in line:
            count("ANOMALY_REDUCER_BAD_LINE")
            continue

        key, payload = line.split("\t", 1)
        parts = payload.split(",")
        if len(parts) != 4:
            count("ANOMALY_REDUCER_BAD_PAYLOAD")
            continue

        year_str, month_str, day_str, val_str = parts
        try:
            year = int(year_str)
            val = float(val_str)
        except ValueError:
            count("ANOMALY_REDUCER_BAD_VALUE")
            continue
        if not math.isfinite(val):
            count("ANOMALY_REDUCER_BAD_VALUE")
            continue

        record = (year, month_str, day_str, val)

        if current_key is None:
            current_key = key
            records = [record]
        elif key == current_key:
            records.append(record)
        else:
            process_group(current_key, records)
            current_key = key
            records = [record]

    if current_key is not None:
        process_group(current_key, records)


if __name__ == "__main__":
    main()
