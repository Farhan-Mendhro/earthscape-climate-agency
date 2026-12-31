"""Generate future monthly temperature predictions from a saved linear trend model.

Usage (from the project root):
    python3 analytics/models/predict_climate_trends.py MODEL.json OUTPUT.csv \
        [--start-month YYYY-MM] [--months 12] [--overwrite]

Reads a JSON model created by analytics/models/train_climate_model.py and
writes monthly predictions atomically using the shared CSV writer.
"""

import argparse
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from analytics.models.train_climate_model import (
    load_model,
    month_number,
    predict,
)
from ingestion.common.validate_records import check_paths, write_rows

OUTPUT_FIELDS = [
    "source",
    "location",
    "variable",
    "month",
    "predicted_value",
    "unit",
    "model_type",
    "train_start",
    "train_end",
]

MONTH_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


def number_to_month(index):
    """Convert zero-based month index back to YYYY-MM."""
    year = index // 12
    month = (index % 12) + 1
    return f"{year:04d}-{month:02d}"


def parse_month(text):
    """Validate strict YYYY-MM format and return normalized string."""
    cleaned = (text or "").strip()
    if not MONTH_RE.match(cleaned):
        raise ValueError(f"Month must be in YYYY-MM format: {cleaned!r}")
    return cleaned


def generate_predictions(model, start_month, count):
    """Generate `count` consecutive monthly predictions starting at `start_month`."""
    start_idx = month_number(start_month)
    rows = []
    for offset in range(count):
        target_month = number_to_month(start_idx + offset)
        value = predict(model, target_month)
        rows.append({
            "source": model["source"],
            "location": model["location"],
            "variable": model["variable"],
            "month": target_month,
            "predicted_value": round(value, 4),
            "unit": model["unit"],
            "model_type": model["model_type"],
            "train_start": model["train_start"],
            "train_end": model["train_end"],
        })
    return rows


def main():
    parser = argparse.ArgumentParser(
        description="Predict future monthly temperatures using a saved EarthScape model."
    )
    parser.add_argument("model", help="Path to MODEL.json from train_climate_model.py")
    parser.add_argument("output", help="Path to output predictions CSV")
    parser.add_argument(
        "--start-month",
        help="First month to predict (YYYY-MM). Defaults to month after train_end.",
    )
    parser.add_argument(
        "--months",
        type=int,
        default=12,
        help="Number of consecutive months to predict (default: 12).",
    )
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    try:
        if not 1 <= args.months <= 240:
            raise ValueError("--months must be between 1 and 240")

        check_paths([args.model], [args.output], args.overwrite)
        model = load_model(args.model)

        if args.start_month is None:
            start_month = number_to_month(month_number(model["train_end"]) + 1)
        else:
            start_month = parse_month(args.start_month)
            if month_number(start_month) < month_number(model["start_month"]):
                raise ValueError(
                    f"--start-month {start_month} is before model start_month "
                    f"{model['start_month']}"
                )

        rows = generate_predictions(model, start_month, args.months)
        write_rows(args.output, OUTPUT_FIELDS, rows)
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"Error: {error}")

    print(
        f"Wrote {len(rows)} predictions ({rows[0]['month']} to {rows[-1]['month']}) "
        f"for {model['location']} {model['variable']} ({model['unit']}) -> {args.output}"
    )


if __name__ == "__main__":
    main()
