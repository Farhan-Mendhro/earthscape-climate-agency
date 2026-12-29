#!/usr/bin/env python3
"""Reducer for calculating Pearson correlations between climate variable pairs.

Pairs readings from the same source, location, and date, then computes
Pearson correlation across all matching dates for each (var_a, var_b) pair.
"""

import math
import sys


def pearson_correlation(xs, ys):
    """Compute Pearson correlation coefficient r between two lists."""
    n = len(xs)
    if n < 2:
        return None

    mean_x = sum(xs) / n
    mean_y = sum(ys) / n

    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    den_x = math.sqrt(sum((x - mean_x) ** 2 for x in xs))
    den_y = math.sqrt(sum((y - mean_y) ** 2 for y in ys))

    if den_x == 0.0 or den_y == 0.0:
        return None

    return num / (den_x * den_y)


def main():
    # Map (source, location, var_a, var_b) -> list of (x, y) pairs
    pair_samples = {}

    current_key = None
    var_values = {}

    def flush_date(key, values_by_var):
        if key is None or len(values_by_var) < 2:
            return
        source, location, _date = key.split("|")
        variables = sorted(values_by_var.keys())
        for i in range(len(variables)):
            for j in range(i + 1, len(variables)):
                var_a = variables[i]
                var_b = variables[j]
                pair_key = (source, location, var_a, var_b)
                pair_samples.setdefault(pair_key, []).append(
                    (values_by_var[var_a], values_by_var[var_b])
                )

    for line in sys.stdin:
        line = line.strip()
        if not line or "\t" not in line:
            continue

        key, payload = line.split("\t", 1)
        if "=" not in payload:
            continue
        var_name, val_str = payload.split("=", 1)
        try:
            val = float(val_str)
        except ValueError:
            continue

        if current_key is None:
            current_key = key
            var_values = {var_name: val}
        elif key == current_key:
            var_values[var_name] = val
        else:
            flush_date(current_key, var_values)
            current_key = key
            var_values = {var_name: val}

    flush_date(current_key, var_values)

    for (source, location, var_a, var_b), samples in sorted(pair_samples.items()):
        xs = [s[0] for s in samples]
        ys = [s[1] for s in samples]
        r = pearson_correlation(xs, ys)
        if r is not None:
            print(f"{source},{location},{var_a},{var_b},{len(samples)},{r:.6f}")


if __name__ == "__main__":
    main()
