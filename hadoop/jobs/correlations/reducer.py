#!/usr/bin/env python3
"""Reducer for streaming Pearson correlations between climate variable pairs.

Expects mapper output partitioned by source|location and sorted by (source|location, date):
    source|location\tdate\tvariable\tunit\tvalue

Guarantees:
- Only readings from the same source, location, and date are paired.
- Measurement units are included in the output.
- Duplicate variables with conflicting values or mixed units are rejected
  instead of silently producing wrong correlations.
- Uses Welford's online algorithm so NO observation pairs are kept in memory
  (O(1) memory per variable pair).

Output format (CSV):
    source,location,variable_a,unit_a,variable_b,unit_b,paired_count,pearson_r
"""

import math
import sys


def count(name):
    sys.stderr.write(f"reporter:counter:EarthScape,{name},1\n")


class OnlineCorrelation:
    """Numerically stable streaming Pearson correlation (O(1) memory)."""

    __slots__ = ("n", "mean_x", "mean_y", "m2_x", "m2_y", "c_xy")

    def __init__(self):
        self.n = 0
        self.mean_x = 0.0
        self.mean_y = 0.0
        self.m2_x = 0.0
        self.m2_y = 0.0
        self.c_xy = 0.0

    def add(self, x, y):
        self.n += 1
        dx = x - self.mean_x
        dy = y - self.mean_y
        self.mean_x += dx / self.n
        self.mean_y += dy / self.n
        self.c_xy += dx * (y - self.mean_y)
        self.m2_x += dx * (x - self.mean_x)
        self.m2_y += dy * (y - self.mean_y)

    def value(self):
        if self.n < 2 or self.m2_x <= 0.0 or self.m2_y <= 0.0:
            return None
        r = self.c_xy / math.sqrt(self.m2_x * self.m2_y)
        # Clamp tiny floating-point rounding drift to [-1, 1]
        return max(-1.0, min(1.0, r))


def flush_date(day_entries, stats, canonical_units, bad_vars):
    """Pair all valid, non-conflicting variables for one (source, location, date)."""
    clean_vars = {}
    for var_name, entries in day_entries.items():
        if var_name in bad_vars:
            continue
        units = {u for u, _v in entries}
        values = {v for _u, v in entries}
        if len(units) > 1:
            count("CORR_UNIT_CONFLICT")
            bad_vars.add(var_name)
            sys.stderr.write(f"WARNING: Mixed units for {var_name}: {sorted(units)}\n")
            continue
        unit = next(iter(units))
        if var_name in canonical_units and canonical_units[var_name] != unit:
            count("CORR_MIXED_UNIT")
            bad_vars.add(var_name)
            sys.stderr.write(
                f"WARNING: Mixed units across dates for {var_name}: "
                f"{canonical_units[var_name]} vs {unit}\n"
            )
            continue
        canonical_units[var_name] = unit

        if len(values) > 1:
            count("CORR_DUPLICATE_CONFLICT")
            continue
        if len(entries) > 1:
            count("CORR_EXACT_DUPLICATE")
        clean_vars[var_name] = (unit, next(iter(values)))

    var_names = sorted(clean_vars.keys())
    for i in range(len(var_names)):
        var_a = var_names[i]
        unit_a, val_a = clean_vars[var_a]
        for j in range(i + 1, len(var_names)):
            var_b = var_names[j]
            unit_b, val_b = clean_vars[var_b]
            pair_key = (var_a, unit_a, var_b, unit_b)
            acc = stats.get(pair_key)
            if acc is None:
                acc = OnlineCorrelation()
                stats[pair_key] = acc
            acc.add(val_a, val_b)


def flush_location(loc_key, stats, bad_vars):
    """Emit streaming correlation results for one source|location."""
    if loc_key is None or "|" not in loc_key:
        return
    source, location = loc_key.split("|", 1)
    for (var_a, unit_a, var_b, unit_b), acc in sorted(stats.items()):
        if var_a in bad_vars or var_b in bad_vars:
            continue
        r = acc.value()
        if r is not None:
            print(f"{source},{location},{var_a},{unit_a},{var_b},{unit_b},{acc.n},{r:.6f}")


def main():
    current_loc = None
    current_date = None
    day_entries = {}
    stats = {}
    canonical_units = {}
    bad_vars = set()

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue

        parts = line.split("\t")
        if len(parts) != 5:
            count("CORR_REDUCER_BAD_LINE")
            continue

        loc_key, date_str, var_name, unit, val_str = parts
        try:
            val = float(val_str)
        except ValueError:
            count("CORR_REDUCER_BAD_VALUE")
            continue
        if not math.isfinite(val):
            count("CORR_REDUCER_BAD_VALUE")
            continue

        if current_loc is None:
            current_loc = loc_key
            current_date = date_str
        elif loc_key != current_loc:
            flush_date(day_entries, stats, canonical_units, bad_vars)
            flush_location(current_loc, stats, bad_vars)
            current_loc = loc_key
            current_date = date_str
            day_entries = {}
            stats = {}
            canonical_units = {}
            bad_vars = set()
        elif date_str != current_date:
            flush_date(day_entries, stats, canonical_units, bad_vars)
            current_date = date_str
            day_entries = {}

        day_entries.setdefault(var_name, []).append((unit, val))

    if current_loc is not None:
        flush_date(day_entries, stats, canonical_units, bad_vars)
        flush_location(current_loc, stats, bad_vars)


if __name__ == "__main__":
    main()
