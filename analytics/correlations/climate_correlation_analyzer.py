#!/usr/bin/env python3
"""Calculate Pearson correlations between climate variables.

Input CSV columns: source,location,variable,date,value,unit
The source column is optional for older files; missing source becomes UNKNOWN.
Readings are paired only when source, location and date match.
Only Python's standard library is used.
"""

import argparse
import csv
import math
import os
import sys
from collections import defaultdict
from datetime import datetime
from itertools import combinations

MISSING_VALUES = {
    "", "na", "n/a", "nan", "null", "none",
    "-999", "-999.0", "-999.9", "-9999", "-9999.0",
}

OUTPUT_FIELDS = [
    "source", "location", "variable_1", "unit_1", "variable_2", "unit_2",
    "paired_observations", "first_date", "last_date", "pearson_r", "status", "note",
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
                record.update(status="missing_value", reason="No reading; not used.")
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


def pearson_correlation(values_x, values_y):
    if len(values_x) < 2 or len(set(values_x)) < 2 or len(set(values_y)) < 2:
        return None

    mean_x = math.fsum(values_x) / len(values_x)
    mean_y = math.fsum(values_y) / len(values_y)
    difference_x = [value - mean_x for value in values_x]
    difference_y = [value - mean_y for value in values_y]

    total_x = math.sqrt(math.fsum(value * value for value in difference_x))
    total_y = math.sqrt(math.fsum(value * value for value in difference_y))
    denominator = total_x * total_y

    if denominator == 0:
        return None

    numerator = math.fsum(x * y for x, y in zip(difference_x, difference_y))
    return max(-1.0, min(1.0, numerator / denominator))


def remove_monthly_means(series):
    month_values = defaultdict(list)
    for reading_date, value in series.items():
        month_values[reading_date.month].append(value)

    month_means = {
        month: math.fsum(values) / len(values)
        for month, values in month_values.items()
        if len(values) > 1
    }

    return {
        reading_date: value - month_means[reading_date.month]
        for reading_date, value in series.items()
        if reading_date.month in month_means
    }


def analyze(records, minimum_pairs, remove_seasonality):
    remove_duplicates(records)

    # Each source and location is analyzed separately.
    data = defaultdict(dict)
    display_names = {}

    for record in records:
        if not record["location"] or not record["variable"]:
            continue

        source_location = (record["source"].lower(), record["location"].lower())
        variable_unit = (record["variable"].lower(), record["unit"].lower())
        display_names[(source_location, variable_unit)] = (
            record["source"], record["location"], record["variable"], record["unit"]
        )

        if record["_value"] is not None:
            series = data[source_location].setdefault(variable_unit, {})
            series[record["_date"]] = record["_value"]

    results = []

    for source_location, all_series in sorted(data.items()):
        if remove_seasonality:
            all_series = {
                key: remove_monthly_means(values)
                for key, values in all_series.items()
            }

        units_by_variable = defaultdict(set)
        for variable, unit in all_series:
            units_by_variable[variable].add(unit)

        for first_key, second_key in combinations(sorted(all_series), 2):
            if first_key[0] == second_key[0]:
                continue

            first_series = all_series[first_key]
            second_series = all_series[second_key]
            shared_dates = sorted(first_series.keys() & second_series.keys())

            source_name, location_name, first_name, first_unit = display_names[(source_location, first_key)]
            _, _, second_name, second_unit = display_names[(source_location, second_key)]

            result = {
                "source": source_name,
                "location": location_name,
                "variable_1": first_name,
                "unit_1": first_unit,
                "variable_2": second_name,
                "unit_2": second_unit,
                "paired_observations": len(shared_dates),
                "first_date": shared_dates[0].date().isoformat() if shared_dates else "",
                "last_date": shared_dates[-1].date().isoformat() if shared_dates else "",
                "pearson_r": "",
                "status": "",
                "note": "",
            }

            if len(units_by_variable[first_key[0]]) > 1 or len(units_by_variable[second_key[0]]) > 1:
                result.update(status="mixed_units", note="Convert units before comparing this variable.")
            elif len(shared_dates) < minimum_pairs:
                result.update(
                    status="insufficient_data",
                    note=f"Needs {minimum_pairs} paired readings; found {len(shared_dates)}.",
                )
            else:
                values_x = [first_series[reading_date] for reading_date in shared_dates]
                values_y = [second_series[reading_date] for reading_date in shared_dates]
                coefficient = pearson_correlation(values_x, values_y)

                if coefficient is None:
                    result.update(status="undefined", note="A variable is constant; correlation is undefined.")
                else:
                    result.update(
                        status="ok",
                        pearson_r=round(coefficient, 4),
                        note="Correlation shows association, not causation.",
                    )

            results.append(result)

    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description="Calculate correlations between climate variables.")
    parser.add_argument("input", help="Input climate CSV file")
    parser.add_argument("-o", "--output", default="correlation_results.csv")
    parser.add_argument("--min-observations", type=int, default=10)
    parser.add_argument("--remove-seasonality", action="store_true")

    for name in ("source", "location", "variable", "date", "value", "unit"):
        parser.add_argument(f"--col-{name}", default=name)

    args = parser.parse_args(argv)

    if args.min_observations < 3:
        parser.error("--min-observations must be at least 3")
    if os.path.realpath(args.input) == os.path.realpath(args.output):
        parser.error("Output must not overwrite the input file")

    columns = {name: getattr(args, f"col_{name}") for name in
               ("source", "location", "variable", "date", "value", "unit")}

    try:
        records = load_records(args.input, columns)
        results = analyze(records, args.min_observations, args.remove_seasonality)

        with open(args.output, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=OUTPUT_FIELDS)
            writer.writeheader()
            writer.writerows(results)
    except (OSError, ValueError, csv.Error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(f"Read {len(records)} rows; {len(results)} variable pairs -> {args.output}")
    for status in ("invalid_row", "missing_value", "duplicate", "duplicate_conflict"):
        count = sum(record["status"] == status for record in records)
        if count:
            print(f"  {status}: {count}")
    print("Correlation does not prove causation.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
