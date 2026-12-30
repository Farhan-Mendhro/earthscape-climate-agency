"""Monthly and yearly climate summaries from daily records.

Usage (from the project root):
    python3 analytics/trends/climate_trend_analysis.py INPUT.csv OUTPUT.csv [--overwrite]

Precipitation is totalled, everything else is averaged. An incomplete
precipitation period is labelled partial_total. "change" is filled only when
this period and the one before it are both complete.
"""
import argparse
import calendar
import csv
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ingestion.common.climate_schema import PRECIPITATION_VARIABLES
from ingestion.common.validate_records import (
    check_paths, load_daily, measured, report_skipped, write_rows,
)

FIELDS = ["source", "location", "variable", "unit", "period_type", "period",
          "statistic", "result", "change", "valid_days", "expected_days", "complete"]


def calculate_trends(months):
    """Turn month arrays into monthly and yearly rows."""
    totals = defaultdict(lambda: [0.0, 0])  # [sum, valid days]
    for (*series, year, month), days in months.items():
        values = measured(days)
        for period in ((year, month), (year, 0)):  # month 0 means the whole year
            total = totals[(*series, *period)]
            total[0] += sum(values)
            total[1] += len(values)

    rows, complete_results = [], {}
    for key in sorted(totals):
        source, location, variable, unit, year, month = key
        total, valid = totals[key]
        if month:
            expected = calendar.monthrange(year, month)[1]
            previous = (year, month - 1) if month > 1 else (year - 1, 12)
        else:
            expected = 366 if calendar.isleap(year) else 365
            previous = (year - 1, 0)
        rain = variable in PRECIPITATION_VARIABLES
        complete = valid == expected
        result = None if not valid else total if rain else total / valid
        change = None
        if complete:
            complete_results[key] = result
            before = complete_results.get((*key[:4], *previous))
            if before is not None:
                change = round(result - before, 4)
        statistic = ("total" if complete else "partial_total") if rain else "mean"
        rows.append({
            "source": source, "location": location, "variable": variable,
            "unit": "mm" if rain and unit == "mm/day" else unit,
            "period_type": "monthly" if month else "yearly",
            "period": f"{year}-{month:02d}" if month else str(year),
            "statistic": statistic,
            "result": None if result is None else round(result, 4),
            "change": change, "valid_days": valid, "expected_days": expected,
            "complete": "yes" if complete else "no",
        })
    return rows


def main():
    parser = argparse.ArgumentParser(description="Monthly and yearly trends.")
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        check_paths([args.input], [args.output], args.overwrite)
        months, counts = load_daily(args.input)
        if not months:
            raise ValueError("no valid records found")
        rows = calculate_trends(months)
        write_rows(args.output, FIELDS, rows)
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"Error: {error}")
    print(f"Wrote {len(rows)} summaries to {args.output}")
    report_skipped(counts)


if __name__ == "__main__":
    main()
