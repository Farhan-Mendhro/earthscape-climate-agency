"""Train a linear trend model for ONE temperature variable at one location.

Usage (from the project root):
    python3 analytics/models/train_climate_model.py INPUT.csv MODEL.json \
        --location NAME --variable T2M [--source NASA_POWER] [--overwrite]

Model: monthly mean = intercept for that calendar month + slope * time.
The earliest months train the model; the latest are held out for testing.
"""
import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ingestion.common.climate_schema import TEMPERATURE_VARIABLES
from ingestion.common.validate_records import (
    check_paths, load_daily, measured, report_skipped,
)

MODEL_TYPE = "monthly_linear_temperature_trend"
MONTH_NAMES = [f"{number:02d}" for number in range(1, 13)]
TEXT_FIELDS = ["source", "location", "variable", "unit",
               "start_month", "train_start", "train_end"]


def monthly_means(path, location, variable, source=None, min_days=20):
    """Return (series_info, [(month, mean), ...], counts) for one series only."""
    def keep(row_source, row_location, row_variable):
        return (row_location == location and row_variable == variable
                and source in (None, row_source))

    months, counts = load_daily(path, keep)
    series = {(key[0], key[3]) for key in months}  # (source, unit)
    if not series:
        raise ValueError("no records match this location, variable and source")
    if len(series) > 1:
        raise ValueError(f"mixed sources or units {sorted(series)}; use --source")
    result = []
    for key in sorted(months, key=lambda item: item[4:]):
        values = measured(months[key])
        if len(values) >= min_days:
            result.append((f"{key[4]}-{key[5]:02d}", sum(values) / len(values)))
    source_name, unit = series.pop()
    info = {"source": source_name, "location": location,
            "variable": variable, "unit": unit}
    return info, result, counts


def month_number(month):
    year, number = map(int, month.split("-"))
    return year * 12 + number - 1


def fit_model(months):
    """Least squares with one shared slope and 12 monthly intercepts."""
    groups = defaultdict(list)
    start = month_number(months[0][0]) if months else 0
    for month, value in months:
        groups[month[5:]].append((month_number(month) - start, value))
    if len(groups) < 12 or any(len(points) < 2 for points in groups.values()):
        raise ValueError("training needs every calendar month at least twice")
    top, bottom, means = 0.0, 0.0, {}
    for name, points in groups.items():
        mean_x = sum(x for x, _ in points) / len(points)
        mean_y = sum(y for _, y in points) / len(points)
        means[name] = (mean_x, mean_y)
        top += sum((x - mean_x) * (y - mean_y) for x, y in points)
        bottom += sum((x - mean_x) ** 2 for x, _ in points)
    slope = top / bottom
    return {
        "start_month": months[0][0],
        "slope_per_month": slope,
        "month_intercepts": {name: y - slope * x for name, (x, y) in means.items()},
        "month_means": {name: y for name, (_, y) in means.items()},  # baseline
    }


def predict(model, month):
    x = month_number(month) - month_number(model["start_month"])
    return model["month_intercepts"][month[5:]] + model["slope_per_month"] * x


def is_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def load_model(path):
    """Load a saved model and check every field."""
    model = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(model, dict) or model.get("model_type") != MODEL_TYPE:
        raise ValueError("not a saved temperature model")
    for name in TEXT_FIELDS:
        if not isinstance(model.get(name), str) or not model[name]:
            raise ValueError(f"model field is missing or not text: {name}")
    for name in ("start_month", "train_start", "train_end"):
        year, _, month = model[name].partition("-")
        if not (year.isdigit() and month in MONTH_NAMES):
            raise ValueError(f"model field is not YYYY-MM: {name}")
    for name in ("month_intercepts", "month_means"):
        table = model.get(name)
        if (not isinstance(table, dict) or sorted(table) != MONTH_NAMES
                or not all(map(is_number, table.values()))):
            raise ValueError(f"model needs 12 numbers in {name}")
    if not is_number(model.get("slope_per_month")):
        raise ValueError("model slope is not a finite number")
    if type(model.get("min_days")) is not int or not 1 <= model["min_days"] <= 28:
        raise ValueError("model min_days must be 1-28")
    return model


def main():
    parser = argparse.ArgumentParser(description="Train a temperature model.")
    parser.add_argument("input")
    parser.add_argument("model", help="output JSON file")
    parser.add_argument("--location", required=True)
    parser.add_argument("--variable", required=True, type=str.upper,
                        choices=sorted(TEMPERATURE_VARIABLES))
    parser.add_argument("--source")
    parser.add_argument("--test-fraction", type=float, default=0.2)
    parser.add_argument("--min-days", type=int, default=20)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        if not 0 < args.test_fraction < 1 or not 1 <= args.min_days <= 28:
            raise ValueError("--test-fraction must be 0-1 and --min-days 1-28")
        check_paths([args.input], [args.model], args.overwrite)
        info, months, counts = monthly_means(
            args.input, args.location, args.variable, args.source, args.min_days)
        test_count = max(1, round(len(months) * args.test_fraction))
        train = months[:-test_count]  # oldest months only, never shuffled
        model = {"model_type": MODEL_TYPE, **info, **fit_model(train),
                 "min_days": args.min_days,
                 "train_start": train[0][0], "train_end": train[-1][0]}
        Path(args.model).parent.mkdir(parents=True, exist_ok=True)
        Path(args.model).write_text(json.dumps(model, indent=2, allow_nan=False),
                                    encoding="utf-8")
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"Error: {error}")
    print(f"Trained on {train[0][0]} to {train[-1][0]} ({len(train)} months)")
    print(f"Held out {test_count} months")
    print(f"Saved {args.model}")
    report_skipped(counts)


if __name__ == "__main__":
    main()
