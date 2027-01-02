#!/usr/bin/env python3
"""Load EarthScape Hadoop and analytics results into MongoDB safely."""

import argparse
import csv
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient, ReplaceOne

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.getenv("MONGO_DB", "earthscape")

DEFAULT_SUMMARY = ROOT / "data/interim/hadoop/monthly_summaries.tsv"
DEFAULT_COMBINED = ROOT / "data/interim/combined/normalized_climate.csv"
DEFAULT_ANOMALIES = ROOT / "data/interim/hadoop/anomalies.csv"
DEFAULT_CORRELATIONS = ROOT / "data/interim/hadoop/correlations.csv"
DEFAULT_PREDICTIONS = ROOT / "data/interim/analytics/predictions.csv"

DEFAULT_LOCATION = "lat_10.000_lon_100.000"

MISSING = {"", "na", "n/a", "nan", "null", "none", "missing",
           "-999", "-999.0", "-999.9", "-9999", "-9999.0"}


def number(value):
    text = str(value or "").strip()
    if text.lower() in MISSING:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def tagged_number(value):
    """Read Hadoop fields such as score=4.25."""
    return number(value.split("=", 1)[-1])


def build_climate_summary(path, location):
    """Read Hadoop's headerless TSV monthly summary output."""
    months = {}

    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle, delimiter="\t")

        for line_number, row in enumerate(reader, start=1):
            if not row:
                continue
            if len(row) < 13:
                raise ValueError(
                    f"Invalid Hadoop summary row at line {line_number}"
                )

            source, row_location, year, month, variable, unit = row[:6]
            mean_value, _, _, total = row[6:10]

            if source != "NASA_POWER" or row_location != location:
                continue

            month_key = f"{year}-{month}"
            record = months.setdefault(month_key, {
                "month": month_key,
                "source": source,
                "location": location,
            })

            if variable == "T2M":
                record["temp"] = number(mean_value)
                record["temp_unit"] = unit
            elif variable == "PRECTOTCORR":
                # Hadoop total converts daily mm/day readings into monthly mm.
                record["rain"] = number(total)
                record["rain_unit"] = "mm"

    documents = []
    for month in sorted(months):
        record = months[month]
        if record.get("temp") is None or record.get("rain") is None:
            continue

        record["_id"] = month
        record["temp"] = round(record["temp"], 2)
        record["rain"] = round(record["rain"], 2)
        documents.append(record)

    if not documents:
        raise ValueError(f"No complete monthly summaries found for {location}")

    # The dashboard needs the latest 12 months.
    return documents[-12:]


def build_readings(path):
    """Use simulated sensor temperature readings in the combined CSV."""
    documents = []

    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)

        for row in reader:
            location = row.get("location", "")
            value = number(row.get("value"))

            if (row.get("source") != "SIMULATED"
                    or "__" not in location
                    or row.get("variable") != "T2M"
                    or value is None):
                continue

            region, sensor = location.split("__", 1)
            date = row["date"]
            unit = row.get("unit", "C")

            documents.append({
                "_id": f"{sensor}|{date}|T2M",
                "sensor": sensor,
                "region": region,
                "value": f"{value:.2f} {unit}",
                "date": date,
                "variable": "T2M",
                "unit": unit,
                "source": "SIMULATED",
            })

    return sorted(documents, key=lambda item: item["date"], reverse=True)


def build_anomalies(path):
    """Read Hadoop's headerless 11-column anomaly output."""
    documents = []

    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)

        for line_number, row in enumerate(reader, start=1):
            if not row:
                continue
            if len(row) != 11:
                raise ValueError(
                    f"Invalid Hadoop anomaly row at line {line_number}"
                )

            (source, location, date, variable, raw_value, unit,
             median, mad, years, baseline_n, raw_score) = row

            score = tagged_number(raw_score)
            if score is None:
                continue

            absolute_score = abs(score)
            severity = (
                "high" if absolute_score >= 6
                else "medium" if absolute_score >= 4.5
                else "low"
            )

            documents.append({
                "_id": f"{source}|{location}|{date}|{variable}",
                "title": f"{variable} anomaly at {location} on {date}",
                "severity": severity,
                "source": source,
                "location": location,
                "date": date,
                "variable": variable,
                "value": number(raw_value),
                "unit": unit,
                "score": score,
                "baseline_median": tagged_number(median),
                "baseline_mad": tagged_number(mad),
                "baseline_years": tagged_number(years),
                "baseline_n": tagged_number(baseline_n),
            })

    return sorted(documents, key=lambda item: item["date"], reverse=True)


def build_correlations(path):
    """Read Hadoop's headerless eight-column correlation output."""
    documents = []

    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)

        for line_number, row in enumerate(reader, start=1):
            if not row:
                continue
            if len(row) != 8:
                raise ValueError(
                    f"Invalid Hadoop correlation row at line {line_number}"
                )

            (source, location, var1, unit1, var2,
             unit2, paired_count, pearson_r) = row

            r = number(pearson_r)
            if r is None:
                continue

            documents.append({
                "_id": f"{source}|{location}|{var1}|{var2}",
                "source": source,
                "location": location,
                "variable_1": var1,
                "unit_1": unit1,
                "variable_2": var2,
                "unit_2": unit2,
                "paired_count": int(paired_count),
                "pearson_r": r,
            })

    return documents


def build_predictions(path):
    """Read the generated future prediction CSV."""
    documents = []

    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)

        required = {"source", "location", "variable", "month",
                    "predicted_value", "unit"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Prediction CSV has an unexpected header")

        for row in reader:
            value = number(row["predicted_value"])
            if value is None:
                continue

            documents.append({
                "_id": (
                    f"{row['source']}|{row['location']}|"
                    f"{row['variable']}|{row['month']}"
                ),
                "label": (
                    f"{row['location']} {row['variable']} {row['month']}"
                ),
                "value": round(value, 4),
                "month": row["month"],
                "source": row["source"],
                "location": row["location"],
                "variable": row["variable"],
                "unit": row["unit"],
                "model_type": row.get("model_type", ""),
                "train_start": row.get("train_start", ""),
                "train_end": row.get("train_end", ""),
            })

    return documents


def upsert_documents(database, collection_name, documents, batch_size=500):
    """Insert or update records without deleting existing collection data."""
    collection = database[collection_name]
    processed = 0

    for start in range(0, len(documents), batch_size):
        batch = documents[start:start + batch_size]
        operations = [
            ReplaceOne({"_id": doc["_id"]}, doc, upsert=True)
            for doc in batch
        ]

        if operations:
            collection.bulk_write(operations, ordered=False)
            processed += len(operations)

    print(f"{collection_name}: processed {processed} documents")


def main():
    parser = argparse.ArgumentParser(
        description="Load EarthScape Hadoop and analytics results into MongoDB."
    )
    parser.add_argument("--location", default=DEFAULT_LOCATION)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--combined", type=Path, default=DEFAULT_COMBINED)
    parser.add_argument("--anomalies", type=Path, default=DEFAULT_ANOMALIES)
    parser.add_argument("--correlations", type=Path, default=DEFAULT_CORRELATIONS)
    parser.add_argument("--predictions", type=Path, default=DEFAULT_PREDICTIONS)
    args = parser.parse_args()

    inputs = {
        "Hadoop monthly summaries": args.summary,
        "Combined climate data": args.combined,
        "Hadoop anomalies": args.anomalies,
        "Hadoop correlations": args.correlations,
        "2027 predictions": args.predictions,
    }

    for label, path in inputs.items():
        if not path.is_file():
            sys.exit(f"Missing {label}: {path}")

    try:
        # Prepare and validate all data before writing anything to MongoDB.
        datasets = {
            "climate_summary": build_climate_summary(args.summary, args.location),
            "readings": build_readings(args.combined),
            "anomalies": build_anomalies(args.anomalies),
            "correlations": build_correlations(args.correlations),
            "predictions": build_predictions(args.predictions),
        }

        if not datasets["readings"]:
            raise ValueError("No simulated sensor temperature readings found")
        if not datasets["predictions"]:
            raise ValueError("No prediction records found")
        if not datasets["anomalies"]:
            raise ValueError("No Hadoop anomaly records found")
        if not datasets["correlations"]:
            raise ValueError("No Hadoop correlation records found")

        with MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000) as client:
            client.admin.command("ping")
            database = client[MONGO_DB]

            for name, documents in datasets.items():
                upsert_documents(database, name, documents)

        print(f"\nSuccessfully loaded database '{MONGO_DB}'.")

    except Exception as error:
        sys.exit(f"Loader failed: {error}")


if __name__ == "__main__":
    main()
