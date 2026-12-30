"""Test a saved model on months after its training period.

Usage (from the project root):
    python3 analytics/models/evaluate_climate_model.py INPUT.csv MODEL.json \
        [--output PREDICTIONS.csv] [--overwrite]

The baseline ignores the trend: each calendar month's training average.
"""
import argparse
import csv
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from analytics.models.train_climate_model import load_model, monthly_means, predict
from ingestion.common.validate_records import check_paths, report_skipped, write_rows


def errors(actual, predicted):
    """Return (MAE, RMSE)."""
    gaps = [a - p for a, p in zip(actual, predicted)]
    return (sum(map(abs, gaps)) / len(gaps),
            math.sqrt(sum(gap * gap for gap in gaps) / len(gaps)))


def main():
    parser = argparse.ArgumentParser(description="Evaluate a saved model.")
    parser.add_argument("input")
    parser.add_argument("model")
    parser.add_argument("--output")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        check_paths([args.input, args.model], [args.output], args.overwrite)
        model = load_model(args.model)
        info, months, counts = monthly_means(
            args.input, model["location"], model["variable"],
            model["source"], model["min_days"])
        if info["unit"] != model["unit"]:
            raise ValueError("data unit does not match the model unit")
        test = [item for item in months if item[0] > model["train_end"]]
        if not test:
            raise ValueError("no usable months after the training period")
        actual = [value for _, value in test]
        predicted = [predict(model, month) for month, _ in test]
        baseline = [model["month_means"][month[5:]] for month, _ in test]
        if args.output:
            write_rows(args.output, ["month", "actual", "predicted", "unit"], [
                {"month": month, "actual": round(value, 4),
                 "predicted": round(guess, 4), "unit": model["unit"]}
                for (month, value), guess in zip(test, predicted)])
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"Error: {error}")
    print(f"Test months: {test[0][0]} to {test[-1][0]} ({len(test)})")
    model_errors, base_errors = errors(actual, predicted), errors(actual, baseline)
    for name, (mae, rmse) in (("Model", model_errors), ("Baseline", base_errors)):
        print(f"{name}: MAE {mae:.3f}, RMSE {rmse:.3f} {model['unit']}")
    better = all(m < b for m, b in zip(model_errors, base_errors))
    print("Model beats baseline on both" if better
          else "Model does NOT beat baseline on both measures")
    report_skipped(counts)


if __name__ == "__main__":
    main()
