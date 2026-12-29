#!/usr/bin/env python3
"""Flag unusual climate readings using earlier years as the baseline.

Input CSV columns: source,location,variable,date,value,unit
The source column is optional for older files; missing source becomes UNKNOWN.
Dates must be YYYY-MM-DD or YYYY-MM.
Only Python's standard library is used.
"""

import argparse
import csv
import math
import os
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime

MISSING_VALUES = {
    "", "na", "n/a", "nan", "null", "none",
    "-999", "-999.0", "-999.9", "-9999", "-9999.0",
}

OUTPUT_FIELDS = [
    "row", "source", "location", "variable", "date", "unit", "observed",
    "status", "direction", "score", "baseline_median", "baseline_mad",
    "baseline_n", "baseline_years", "baseline_period", "reason",
]


def parse_date(text):
    text = text.strip()
    if len(text) == 7:
        return datetime.strptime(text, "%Y-%m")
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def load_records(path, columns):
    records = []

    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        headers = {name.strip().lower(): name for name in (reader.fieldnames or [])}

        required = ("location", "variable", "date", "value")
        missing_columns = [columns[name] for name in required if columns[name].lower() not in headers]
        if missing_columns:
            raise ValueError(
                "Missing required column(s): " + ", ".join(missing_columns)
                + ". Found: " + ", ".join(headers)
            )

        for row_number, row in enumerate(reader, start=2):
            def get_value(name):
                actual_name = headers.get(columns[name].lower())
                return (row.get(actual_name, "") or "").strip() if actual_name else ""

            record = {
                "row": row_number,
                "source": get_value("source") or "UNKNOWN",
                "location": get_value("location"),
                "variable": get_value("variable"),
                "date": get_value("date"),
                "unit": get_value("unit"),
                "observed": get_value("value"),
                "status": "",
                "reason": "",
                "_value": None,
                "_date": None,
            }
            records.append(record)

            try:
                record["_date"] = parse_date(record["date"])
            except ValueError:
                record.update(status="invalid_row", reason="Date is missing or not ISO format.")
                continue

            if not record["location"] or not record["variable"]:
                record.update(status="invalid_row", reason="Location or variable is blank.")
            elif record["observed"].lower() in MISSING_VALUES:
                record.update(status="missing_value", reason="No reading; not scored or used.")
            else:
                try:
                    value = float(record["observed"])
                    if not math.isfinite(value):
                        raise ValueError
                    record["_value"] = value
                except ValueError:
                    record.update(status="invalid_row", reason="Value is not a finite number.")

    return records


def series_key(record):
    return (
        record["source"].lower(),
        record["location"].lower(),
        record["variable"].lower(),
        record["unit"].lower(),
    )


def remove_duplicates(records):
    by_timestamp = defaultdict(list)

    for record in records:
        if record["_value"] is not None:
            key = series_key(record) + (record["_date"].isoformat(),)
            by_timestamp[key].append(record)

    for group in by_timestamp.values():
        values = {record["_value"] for record in group}
        if len(values) > 1:
            for record in group:
                record.update(
                    status="duplicate_conflict",
                    reason="Different values exist for the same source, location, variable and date.",
                    _value=None,
                )
        else:
            for duplicate in group[1:]:
                duplicate.update(
                    status="duplicate",
                    reason=f"Repeated reading; first occurrence is row {group[0]['row']}.",
                    _value=None,
                )


def score_record(record, history, args):
    years = {item["_date"].year for item in history}
    record["baseline_n"] = len(history)
    record["baseline_years"] = len(years)

    if years:
        record["baseline_period"] = f"{min(years)}-{max(years)}"

    if len(years) < args.min_years or len(history) < args.min_records:
        record.update(
            status="insufficient_baseline",
            reason=(f"Needs {args.min_years} baseline years and {args.min_records} readings; "
                    f"found {len(years)} years and {len(history)} readings."),
        )
        return

    values = [item["_value"] for item in history]
    median = statistics.median(values)
    deviations = [abs(value - median) for value in values]
    mad = statistics.median(deviations)
    difference = record["_value"] - median

    record["baseline_median"] = round(median, 4)
    record["baseline_mad"] = round(mad, 4)

    if mad > 0:
        score = 0.6745 * difference / mad
        method = "MAD"
    elif any(deviations):
        mean_deviation = statistics.fmean(deviations)
        score = difference / (1.253314 * mean_deviation)
        method = "mean absolute deviation"
    else:
        record.update(
            status="no_variability",
            reason="All baseline readings are identical; no reliable score can be calculated.",
        )
        return

    is_anomaly = abs(score) > args.threshold
    direction = "above" if difference > 0 else "below" if difference < 0 else "equal"
    record.update(
        score=round(score, 3),
        direction=direction,
        status="anomaly" if is_anomaly else "normal",
        reason=(f"Reading is {abs(difference):.2f} {record['unit']} {direction} the "
                f"{record['_date']:%B} baseline median; score uses {method}."),
    )


def detect_anomalies(records, args):
    remove_duplicates(records)
    groups = defaultdict(list)

    for record in records:
        if record["_value"] is not None:
            key = series_key(record) + (record["_date"].month,)
            groups[key].append(record)

    for group in groups.values():
        for record in group:
            current_year = record["_date"].year

            if args.baseline_start is None:
                history = [item for item in group if item["_date"].year < current_year]
            else:
                history = [
                    item for item in group
                    if item["_date"].year != current_year
                    and args.baseline_start <= item["_date"].year <= args.baseline_end
                ]

            score_record(record, history, args)

    return records


def main(argv=None):
    parser = argparse.ArgumentParser(description="Detect unusual readings in climate data.")
    parser.add_argument("input", help="Input climate CSV file")
    parser.add_argument("-o", "--output", default="anomaly_results.csv")
    parser.add_argument("--threshold", type=float, default=3.5)
    parser.add_argument("--min-years", type=int, default=3)
    parser.add_argument("--min-records", type=int, default=10)
    parser.add_argument("--baseline-start", type=int)
    parser.add_argument("--baseline-end", type=int)
    parser.add_argument("--only-anomalies", action="store_true")

    for name in ("source", "location", "variable", "date", "value", "unit"):
        parser.add_argument(f"--col-{name}", default=name)

    args = parser.parse_args(argv)

    if not math.isfinite(args.threshold) or args.threshold <= 0:
        parser.error("--threshold must be a positive number")
    if args.min_years < 2 or args.min_records < 2:
        parser.error("--min-years and --min-records must be at least 2")
    if (args.baseline_start is None) != (args.baseline_end is None):
        parser.error("Use --baseline-start and --baseline-end together")
    if args.baseline_start is not None and args.baseline_start > args.baseline_end:
        parser.error("--baseline-start must not be after --baseline-end")
    if os.path.realpath(args.input) == os.path.realpath(args.output):
        parser.error("Output must not overwrite the input file")

    columns = {name: getattr(args, f"col_{name}") for name in
               ("source", "location", "variable", "date", "value", "unit")}

    try:
        records = detect_anomalies(load_records(args.input, columns), args)
        with open(args.output, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=OUTPUT_FIELDS, extrasaction="ignore")
            writer.writeheader()
            for record in records:
                if not args.only_anomalies or record["status"] == "anomaly":
                    writer.writerow(record)
    except (OSError, ValueError, csv.Error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    counts = Counter(record["status"] for record in records)
    print(f"Processed {len(records)} rows -> {args.output}")
    for status, count in sorted(counts.items()):
        print(f"  {status}: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
