#!/usr/bin/env python3
"""Generate continuous, timestamped SIMULATED sensor events.

This is not a real sensor connection.

Raw output:
timestamp_utc,source,sensor_id,location,
temperature_c,humidity_pct,precipitation_mm

Run until stopped with Ctrl+C, or use --duration-seconds.
"""

import argparse
import csv
import math
import random
import sys
import time

from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_OUTPUT = (
    PROJECT_ROOT / "data/raw/sensors/sensor_events.csv"
)

FIELDS = [
    "timestamp_utc",
    "source",
    "sensor_id",
    "location",
    "temperature_c",
    "humidity_pct",
    "precipitation_mm",
]

SOURCE = "SIMULATED"


def validate_existing_file(path):
    """Prevent appending to a file with a different schema."""
    if not path.exists() or path.stat().st_size == 0:
        return

    with path.open(
        "r",
        encoding="utf-8",
        newline="",
    ) as handle:
        existing_header = next(csv.reader(handle), None)

    if existing_header != FIELDS:
        raise ValueError(
            f"Unexpected sensor CSV header in {path}"
        )


def generate_reading(now, generator, interval_seconds):
    """Generate one simulated sensor observation."""

    season = math.sin(
        2 * math.pi * (now.timetuple().tm_yday - 80) / 365.25
    )

    temperature = (
        25 + 7 * season + generator.gauss(0, 1.2)
    )

    humidity = min(
        100,
        max(
            0,
            60 - 10 * season + generator.gauss(0, 5),
        ),
    )

    # Rainfall is the amount accumulated during this interval.
    rain_probability = min(
        0.95,
        0.15 * interval_seconds / 3600,
    )

    precipitation = 0.0

    if generator.random() < rain_probability:
        precipitation = generator.expovariate(1 / 0.3)

    return [
        now.isoformat(timespec="milliseconds").replace(
            "+00:00", "Z"
        ),
        SOURCE,
        None,
        None,
        round(temperature, 2),
        round(humidity, 2),
        round(precipitation, 3),
    ]


def main():
    parser = argparse.ArgumentParser(
        description="Run the EarthScape simulated sensor feed."
    )

    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT),
    )

    parser.add_argument(
        "--sensor-id",
        default="SIM_SENSOR_001",
    )

    parser.add_argument(
        "--location",
        default="SIMULATED_STATION_1",
    )

    parser.add_argument(
        "--interval-seconds",
        type=float,
        default=5,
    )

    parser.add_argument(
        "--duration-seconds",
        type=float,
        default=None,
        help="Stop after this duration. Default: run until Ctrl+C.",
    )

    parser.add_argument("--seed", type=int, default=None)

    args = parser.parse_args()

    if args.interval_seconds <= 0:
        parser.error("--interval-seconds must be greater than zero")

    if (
        args.duration_seconds is not None
        and args.duration_seconds <= 0
    ):
        parser.error("--duration-seconds must be greater than zero")

    if not args.sensor_id.strip() or not args.location.strip():
        parser.error("Sensor ID and location cannot be empty")

    output = Path(args.output).expanduser()

    output.parent.mkdir(parents=True, exist_ok=True)

    generator = random.Random(args.seed)

    try:
        validate_existing_file(output)

        with output.open(
            "a",
            encoding="utf-8",
            newline="",
        ) as handle:

            writer = csv.writer(
                handle,
                lineterminator="\n",
            )

            if output.stat().st_size == 0:
                writer.writerow(FIELDS)
                handle.flush()

            started = time.monotonic()
            next_tick = started
            samples = 0

            print("EarthScape sensor feed started.")
            print("Source:", SOURCE)
            print("Sensor:", args.sensor_id)
            print("Location:", args.location)
            print("Interval:", args.interval_seconds, "seconds")
            print("Output:", output)
            print("Press Ctrl+C to stop.")

            try:
                while True:

                    if (
                        args.duration_seconds is not None
                        and time.monotonic() - started
                        >= args.duration_seconds
                    ):
                        break

                    now = datetime.now(timezone.utc)

                    row = generate_reading(
                        now,
                        generator,
                        args.interval_seconds,
                    )

                    row[2] = args.sensor_id
                    row[3] = args.location

                    writer.writerow(row)
                    handle.flush()

                    samples += 1

                    print(
                        f"[{row[0]}] "
                        f"T={row[4]} C | "
                        f"RH={row[5]}% | "
                        f"Rain={row[6]} mm"
                    )

                    next_tick += args.interval_seconds

                    remaining = next_tick - time.monotonic()

                    if remaining > 0:
                        time.sleep(remaining)

            except KeyboardInterrupt:
                print("\nFeed stopped by user.")

        print(f"Total observations written: {samples}")
        print(f"Output file: {output}")

    except (OSError, ValueError) as error:
        sys.exit(f"Sensor feed failed: {error}")


if __name__ == "__main__":
    main()