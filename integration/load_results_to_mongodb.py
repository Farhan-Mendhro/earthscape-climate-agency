#!/usr/bin/env python3
"""Load EarthScape pipeline results into MongoDB.

The data programs (ingestion/ and analytics/) write CSV files. This script
turns those files into the documents described in docs/DATA_HANDOFF.md and
inserts them into MongoDB, where the Flask backend reads them:

- climate_summary: one document per month {month, temp, rain}, built from
  data/interim/combined/normalized_climate.csv
- readings: one document per sensor reading {sensor, region, value}, built
  from data/interim/sensors/normalized_climate.csv
- anomalies: {title, severity}, built from an anomaly results CSV produced
  by analytics/anomaly_detection/climate_anomaly_detector.py (optional;
  pass it with --anomalies)
- predictions: {label, value}, built from a predictions CSV produced by
  analytics/models/predict_climate_trends.py (optional; pass it with
  --predictions)

Each collection is cleared before loading, so the script can be re-run
safely after new data arrives.

Prerequisites (not yet set up on the dev machine):
- MongoDB running and reachable via MONGO_URI in .env
- .env configured (see .env.example)
- pymongo and python-dotenv installed (both listed in requirements.txt)

Usage, from the project root:
    python3 integration/load_results_to_mongodb.py
    python3 integration/load_results_to_mongodb.py \
        --anomalies data/interim/anomalies/anomaly_results.csv \
        --predictions data/interim/predictions/predictions.csv
"""

import argparse
import csv
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import PyMongoError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.common.climate_schema import (
    MISSING_NUMBERS,
    MISSING_TOKENS,
    PRECIPITATION_VARIABLES,
    TEMPERATURE_VARIABLES,
)

# Same environment variables the backend uses (backend/config.py).
load_dotenv(PROJECT_ROOT / ".env")
MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.getenv("MONGO_DB", "earthscape")

COMBINED_CSV = PROJECT_ROOT / "data/interim/combined/normalized_climate.csv"
SENSORS_CSV = PROJECT_ROOT / "data/interim/sensors/normalized_climate.csv"


def to_number(text):
    """Convert a CSV value to a float, or return None for missing values."""
    text = text.strip()
    if text.lower() in MISSING_TOKENS:
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    if number in MISSING_NUMBERS:  # pipeline placeholders like -999
        return None
    return number


def build_climate_summary(path):
    """Average temperature and rain per month from the combined CSV.

    The file is read row by row (streaming) so large files stay in memory
    only as one month of totals at a time.
    """
    totals = {}  # month -> [temp_sum, temp_count, rain_sum, rain_count]
    with open(path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            month = row["date"][:7]  # YYYY-MM from YYYY-MM-DD
            value = to_number(row["value"])
            if value is None:
                continue
            bucket = totals.setdefault(month, [0.0, 0, 0.0, 0])
            if row["variable"] in TEMPERATURE_VARIABLES:
                bucket[0] += value
                bucket[1] += 1
            elif row["variable"] in PRECIPITATION_VARIABLES:
                bucket[2] += value
                bucket[3] += 1

    documents = []
    for month in sorted(totals):
        temp_sum, temp_count, rain_sum, rain_count = totals[month]
        document = {"month": month}
        if temp_count:
            document["temp"] = round(temp_sum / temp_count, 2)
        if rain_count:
            document["rain"] = round(rain_sum / rain_count, 2)
        documents.append(document)
    return documents


def build_readings(path):
    """One document per sensor reading: sensor, region, value.

    Sensor locations look like "STATION__SENSOR". The field names in
    docs/DATA_HANDOFF.md are provisional, so this mapping is the first
    guess; revisit it once real sensor metadata exists.
    """
    documents = []
    with open(path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            location = row["location"]
            if "__" in location:
                region, sensor = location.split("__", 1)
            else:
                region, sensor = "", location
            documents.append({
                "sensor": sensor,
                "region": region,
                "value": to_number(row["value"]),
            })
    return documents


def build_anomalies(path):
    """Map anomaly detector results to {title, severity}.

    Only rows the detector flagged (status == "anomaly") become documents.
    Severity comes from the detector's score: larger absolute score means
    more severe. The threshold choice is provisional.
    """
    documents = []
    with open(path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            if row.get("status") != "anomaly":
                continue
            score = to_number(row.get("score", "")) or 0.0
            if abs(score) >= 3:
                severity = "high"
            elif abs(score) >= 2:
                severity = "medium"
            else:
                severity = "low"
            documents.append({
                "title": f"{row['variable']} anomaly at {row['location']} on {row['date']}",
                "severity": severity,
            })
    return documents


def build_predictions(path):
    """Map prediction rows to {label, value}.

    The predictions CSV has one row per future month, location and
    variable; label identifies it and value is the predicted number.
    """
    documents = []
    with open(path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            documents.append({
                "label": f"{row['location']} {row['variable']} {row['month']}",
                "value": to_number(row["predicted_value"]),
            })
    return documents


def insert_in_batches(collection, documents, batch_size=500):
    """Insert documents in batches so very large files do not overflow one request."""
    for start in range(0, len(documents), batch_size):
        collection.insert_many(documents[start:start + batch_size])


def load_collection(database, name, documents):
    """Clear a collection, then insert the documents."""
    collection = database[name]
    collection.delete_many({})
    insert_in_batches(collection, documents)


def main():
    parser = argparse.ArgumentParser(
        description="Load EarthScape pipeline results into MongoDB."
    )
    parser.add_argument(
        "--anomalies",
        help="Anomaly results CSV from climate_anomaly_detector.py (optional)",
    )
    parser.add_argument(
        "--predictions",
        help="Predictions CSV from predict_climate_trends.py (optional)",
    )
    args = parser.parse_args()

    # Fail early with a clear message if an input file is missing.
    for path in (COMBINED_CSV, SENSORS_CSV):
        if not path.exists():
            sys.exit(f"Missing input file: {path}. Run the ingestion pipeline first.")
    if args.anomalies and not Path(args.anomalies).exists():
        sys.exit(f"Missing anomaly file: {args.anomalies}")
    if args.predictions and not Path(args.predictions).exists():
        sys.exit(f"Missing predictions file: {args.predictions}")

    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    database = client[MONGO_DB]

    try:
        load_collection(database, "climate_summary", build_climate_summary(COMBINED_CSV))
        load_collection(database, "readings", build_readings(SENSORS_CSV))
        if args.anomalies:
            load_collection(database, "anomalies", build_anomalies(args.anomalies))
        if args.predictions:
            load_collection(database, "predictions", build_predictions(args.predictions))
    except PyMongoError as error:
        sys.exit(f"Cannot reach MongoDB: {error}")
    finally:
        client.close()

    print(f"Loaded results into database '{MONGO_DB}'.")


if __name__ == "__main__":
    main()