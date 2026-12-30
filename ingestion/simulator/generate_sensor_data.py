"""Generate SIMULATED daily sensor readings. These are NOT real measurements.

Usage (from the project root):
    python3 ingestion/simulator/generate_sensor_data.py OUTPUT.csv \
        [--location NAME] [--start 2020-01-01] [--days 365] [--seed 42]
        [--missing-rate 0.02] [--overwrite]
"""
import argparse
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ingestion.common.climate_schema import (
    PARAMETER_UNITS, SCHEMA_COLUMNS, make_climate_row,
)
from ingestion.common.validate_records import check_paths, write_rows

SOURCE_LABEL = "SIMULATED"


def generate_readings(location, start, days, seed, missing_rate):
    """Yield one row at a time, so long runs use little memory."""
    generator = random.Random(seed)
    for offset in range(days):
        day = start + timedelta(days=offset)
        season = math.sin(2 * math.pi * day.timetuple().tm_yday / 365.25)
        temperature = 25 + 7 * season + generator.gauss(0, 1.5)
        humidity = min(100, max(0, 60 - 10 * season + generator.gauss(0, 7)))
        rained = generator.random() < 0.2
        rain = generator.expovariate(1 / 8) if rained else 0.0
        for variable, value in (("T2M", temperature), ("RH2M", humidity),
                                ("PRECTOTCORR", rain)):
            missing = generator.random() < missing_rate
            yield make_climate_row(
                SOURCE_LABEL, location, day.isoformat(), variable,
                "" if missing else round(value, 2), PARAMETER_UNITS[variable])


def main():
    parser = argparse.ArgumentParser(description="Generate SIMULATED data.")
    parser.add_argument("output")
    parser.add_argument("--location", default="SIMULATED_STATION_1")
    parser.add_argument("--start", default="2020-01-01")
    parser.add_argument("--days", type=int, default=365)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--missing-rate", type=float, default=0.02)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        location = args.location.strip()
        if args.days < 1 or not 0 <= args.missing_rate <= 1:
            raise ValueError("--days must be 1+ and --missing-rate 0-1")
        if not location or any(mark in location for mark in ',\t\n"'):
            raise ValueError("--location cannot be empty or contain commas, tabs or quotes")
        check_paths([], [args.output], args.overwrite)
        start = date.fromisoformat(args.start)
        start + timedelta(days=args.days - 1)  # fail early if past year 9999
        write_rows(args.output, SCHEMA_COLUMNS, generate_readings(
            location, start, args.days, args.seed, args.missing_rate))
    except (OSError, ValueError, OverflowError) as error:
        sys.exit(f"Error: {error}")
    print(f"Wrote {args.days * 3} SIMULATED records to {args.output}")


if __name__ == "__main__":
    main()
