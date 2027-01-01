# integration

Bridges the data programs and the website: `load_results_to_mongodb.py`
turns the CSV files produced by `ingestion/` and `analytics/` into the
MongoDB documents described in `docs/DATA_HANDOFF.md`, which the Flask
backend (`backend/app.py`) reads for the dashboard.

## What it loads

| Collection | Documents | Source |
| --- | --- | --- |
| `climate_summary` | `{month, temp, rain}` one per month | `data/interim/combined/normalized_climate.csv` |
| `readings` | `{sensor, region, value}` one per sensor reading | `data/interim/sensors/normalized_climate.csv` |
| `anomalies` | `{title, severity}` (optional, via `--anomalies`) | anomaly results CSV from `analytics/anomaly_detection/climate_anomaly_detector.py` |
| `predictions` | `{label, value}` (optional, via `--predictions`) | predictions CSV from `analytics/models/predict_climate_trends.py` |

Each collection is cleared before loading, so the script is safe to re-run
after new data arrives. The field names follow `docs/DATA_HANDOFF.md`,
which marks them as provisional — the `sensor`/`region` split for readings
and the severity thresholds for anomalies are first guesses to revisit.

## Prerequisites

- MongoDB running and reachable (NOT running on this machine yet).
- `.env` configured with `MONGO_URI` and `MONGO_DB` (see `.env.example`;
  NOT set up on this machine yet).
- Python dependencies from `requirements.txt` installed (`pymongo`,
  `python-dotenv`) — no separate virtualenv exists here yet.
- The ingestion pipeline must have produced the combined and sensor CSVs
  (`python3 ingestion/assemble_climate_data.py` and the sensor feed).

## How to run

From the project root:

    python3 integration/load_results_to_mongodb.py

With anomaly and prediction results (paths are examples; produce them with
the analytics scripts first):

    python3 integration/load_results_to_mongodb.py \
        --anomalies data/interim/anomalies/anomaly_results.csv \
        --predictions data/interim/predictions/predictions.csv

If MongoDB is down or `.env` is missing, the script exits with a clear
error instead of hanging.

## Status

- Implemented: script written and syntax-checked (`python3 -m py_compile`).
- NOT run against a real database: MongoDB, `.env`, and the Python
  environment are not set up on this machine (see `docs/AI_HANDOFF.md`).