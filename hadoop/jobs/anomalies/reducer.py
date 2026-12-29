#!/usr/bin/env python3
"""Reducer for EarthScape climate anomaly detection.

Uses previous-year records for the same month as a baseline.
Minimum baseline threshold: 3 prior years (MIN_BASELINE_YEARS = 3).
Anomaly threshold: |value - baseline_mean| >= 2.0 * baseline_std (when std > 0).
"""

import math
import sys

# Minimum number of prior years required to form a valid baseline
MIN_BASELINE_YEARS = 3

# Number of standard deviations from the baseline mean to flag as an anomaly
ANOMALY_STD_MULTIPLIER = 2.0


def compute_mean_and_std(values):
    """Return (mean, sample_std) for a list of floats."""
    n = len(values)
    mean = sum(values) / n
    if n < 2:
        return mean, 0.0
    variance = sum((x - mean) ** 2 for x in values) / (n - 1)
    return mean, math.sqrt(variance)


def process_group(key, records):
    """Evaluate records for one source|location|variable|unit group."""
    source, location, variable, unit = key.split("|")

    # Group historical values by (month, year)
    monthly_by_year = {}
    for year, month, day, val in records:
        monthly_by_year.setdefault((month, year), []).append(val)

    # Compute monthly mean per year
    year_month_means = {}
    for (month, year), vals in monthly_by_year.items():
        year_month_means[(month, year)] = sum(vals) / len(vals)

    # Check each record against prior years of the same month
    for year, month, day, val in records:
        prior_years = sorted(
            y for (m, y) in year_month_means if m == month and y < year
        )
        if len(prior_years) < MIN_BASELINE_YEARS:
            continue

        baseline_vals = [year_month_means[(month, y)] for y in prior_years]
        mean, std = compute_mean_and_std(baseline_vals)

        if std == 0.0:
            continue

        z_score = (val - mean) / std
        if abs(z_score) >= ANOMALY_STD_MULTIPLIER:
            date_str = f"{year}-{month}-{day}"
            print(
                f"{source},{location},{date_str},{variable},{val},{unit},"
                f"baseline_mean={mean:.4f},baseline_std={std:.4f},"
                f"baseline_years={len(prior_years)},z_score={z_score:.2f}"
            )


def main():
    current_key = None
    records = []

    for line in sys.stdin:
        line = line.strip()
        if not line or "\t" not in line:
            continue

        key, payload = line.split("\t", 1)
        parts = payload.split(",")
        if len(parts) != 4:
            continue

        year, month, day, val_str = parts
        try:
            val = float(val_str)
        except ValueError:
            continue

        record = (year, month, day, val)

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
