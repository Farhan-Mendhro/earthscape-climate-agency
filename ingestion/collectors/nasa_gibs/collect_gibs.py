
import argparse
import csv
import hashlib
import json
import re
import struct
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[3]

BASE_URL = (
    "https://gibs.earthdata.nasa.gov/"
    "wms/epsg4326/best/wms.cgi"
)

BBOX = "97,10,107,20"

MANIFEST = ROOT / "data/interim/nasa_gibs/imagery_manifest.csv"
REPORT = ROOT / "data/interim/nasa_gibs/collection_report.json"

PRODUCTS = [
    {
        "name": "NOAA-20 VIIRS True Color",
        "satellite": "NOAA-20",
        "layer": "VIIRS_NOAA20_CorrectedReflectance_TrueColor",
        "directory": "data/raw/nasa_gibs/viirs_noaa20_true_color",
        "format": "image/jpeg",
        "extension": "jpg",
        "width": 1200,
        "height": 1200,
        "day": 15,
        "cadence": "P1D",
    },
    {
        "name": "NOAA-20 VIIRS Monthly Daytime LST",
        "satellite": "NOAA-20",
        "layer": "VIIRS_NOAA20_L3_Land_Surface_Temp_Monthly_Day",
        "directory": (
            "data/raw/nasa_gibs/"
            "viirs_noaa20_l3_lst_monthly_day"
        ),
        "format": "image/png",
        "extension": "png",
        "width": 800,
        "height": 800,
        "day": 1,
        "cadence": "P1M",
    },
]

FIELDS = [
    "source",
    "satellite",
    "layer",
    "date",
    "bbox",
    "width",
    "height",
    "format",
    "file_path",
    "file_size_bytes",
    "sha256",
    "status",
    "attempts",
    "error",
]


def local_name(tag):
    return tag.rsplit("}", 1)[-1]


def get_time_extent(layer_name):
    params = {
        "SERVICE": "WMS",
        "VERSION": "1.1.1",
        "REQUEST": "GetCapabilities",
    }

    request = Request(
        BASE_URL + "?" + urlencode(params),
        headers={"User-Agent": "EarthScape-Climate-Agency/1.0"},
    )

    with urlopen(request, timeout=60) as response:
        root = ET.fromstring(response.read())

    for layer in root.iter():
        if local_name(layer.tag) != "Layer":
            continue

        name = next(
            (
                child.text.strip()
                for child in layer
                if local_name(child.tag) == "Name"
                and child.text
            ),
            None,
        )

        if name != layer_name:
            continue

        for child in layer:
            if (
                local_name(child.tag) in ("Extent", "Dimension")
                and child.get("name", "").lower() == "time"
                and child.text
                and child.text.strip()
            ):
                return child.text.strip()

        raise ValueError(
            f"No time availability information for {layer_name}"
        )

    raise ValueError(f"GIBS layer not found: {layer_name}")


def date_is_available(requested, extent):
    for entry in extent.split(","):
        parts = entry.strip().split("/")

        if len(parts) == 1:
            if requested == date.fromisoformat(parts[0]):
                return True
            continue

        if len(parts) != 3:
            continue

        start = date.fromisoformat(parts[0])
        end = date.fromisoformat(parts[1])
        period = parts[2]

        if not start <= requested <= end:
            continue

        daily = re.fullmatch(r"P(\d+)D", period)
        monthly = re.fullmatch(r"P(\d+)M", period)

        if daily:
            interval = int(daily.group(1))
            return (requested - start).days % interval == 0

        if monthly:
            interval = int(monthly.group(1))
            month_difference = (
                (requested.year - start.year) * 12
                + requested.month - start.month
            )
            return (
                requested.day == start.day
                and month_difference % interval == 0
            )

    return False


def get_dimensions(data, image_format):
    if image_format == "image/png":
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Invalid PNG signature.")

        if len(data) < 24:
            raise ValueError("PNG file is too small.")

        return struct.unpack(">II", data[16:24])

    if image_format == "image/jpeg":
        if not data.startswith(b"\xff\xd8\xff"):
            raise ValueError("Invalid JPEG signature.")

        markers = {
            0xC0, 0xC1, 0xC2, 0xC3,
            0xC5, 0xC6, 0xC7,
            0xC9, 0xCA, 0xCB,
            0xCD, 0xCE, 0xCF,
        }

        index = 2

        while index < len(data):
            if data[index] != 0xFF:
                index += 1
                continue

            while index < len(data) and data[index] == 0xFF:
                index += 1

            if index >= len(data):
                break

            marker = data[index]
            index += 1

            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                continue

            if index + 2 > len(data):
                break

            segment_length = int.from_bytes(
                data[index:index + 2], "big"
            )

            if segment_length < 2:
                break

            if marker in markers:
                if index + 7 > len(data):
                    break

                height = int.from_bytes(
                    data[index + 3:index + 5], "big"
                )
                width = int.from_bytes(
                    data[index + 5:index + 7], "big"
                )
                return width, height

            if marker == 0xDA:
                break

            index += segment_length

        raise ValueError("Could not read JPEG dimensions.")

    raise ValueError(f"Unsupported format: {image_format}")


def validate_image(data, product):
    if len(data) < 100:
        raise ValueError("Image response is too small.")

    width, height = get_dimensions(data, product["format"])

    expected = (product["width"], product["height"])

    if (width, height) != expected:
        raise ValueError(
            f"Expected {expected}, received {(width, height)}"
        )

    return width, height


def download_image(product, requested_date):
    params = {
        "SERVICE": "WMS",
        "VERSION": "1.1.1",
        "REQUEST": "GetMap",
        "LAYERS": product["layer"],
        "STYLES": "",
        "SRS": "EPSG:4326",
        "BBOX": BBOX,
        "WIDTH": str(product["width"]),
        "HEIGHT": str(product["height"]),
        "FORMAT": product["format"],
        "TIME": requested_date.isoformat(),
    }

    if product["format"] == "image/png":
        params["TRANSPARENT"] = "TRUE"

    url = BASE_URL + "?" + urlencode(params)

    last_error = None

    for attempt in range(1, 4):
        try:
            request = Request(
                url,
                headers={
                    "User-Agent": "EarthScape-Climate-Agency/1.0",
                    "Accept": "image/*",
                },
            )

            with urlopen(request, timeout=120) as response:
                data = response.read()
                content_type = response.headers.get_content_type()

            if content_type != product["format"]:
                raise ValueError(
                    f"Expected {product['format']}; "
                    f"received {content_type}"
                )

            validate_image(data, product)

            return data, attempt

        except (
            HTTPError,
            URLError,
            TimeoutError,
            OSError,
            ValueError,
        ) as error:
            last_error = error

            if attempt < 3:
                time.sleep(attempt * 3)

    raise RuntimeError(
        f"Failed after three attempts: {last_error}"
    )


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def write_outputs(records, report):
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)

    temporary_csv = MANIFEST.with_suffix(".csv.tmp")

    with temporary_csv.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(records)

    temporary_csv.replace(MANIFEST)

    temporary_json = REPORT.with_suffix(".json.tmp")
    temporary_json.write_text(
        json.dumps(report, indent=2) + "\n"
    )
    temporary_json.replace(REPORT)


def collect(start_year, end_year, overwrite=False, check_only=False):
    plans = []
    extents = {}

    # Check NASA's live date availability before downloading.
    for product in PRODUCTS:
        extent = get_time_extent(product["layer"])
        extents[product["layer"]] = extent

        for year in range(start_year, end_year + 1):
            for month in range(1, 13):
                requested = date(year, month, product["day"])

                if not date_is_available(requested, extent):
                    raise RuntimeError(
                        f"NASA does not list {requested} as available "
                        f"for {product['layer']}. No images downloaded."
                    )

                plans.append((product, requested))

    print("NASA GIBS availability check passed.")
    print("Planned images:", len(plans))

    for product in PRODUCTS:
        count = sum(1 for p, _ in plans if p is product)
        print(f"{product['name']}: {count}")

    if check_only:
        print("Check-only mode: no images downloaded.")
        return

    records = []
    failures = []
    downloaded = 0
    existing = 0

    total = len(plans)

    for index, (product, requested) in enumerate(plans, start=1):
        folder = ROOT / product["directory"]
        folder.mkdir(parents=True, exist_ok=True)

        filename = (
            f"{requested.isoformat()}.{product['extension']}"
        )
        output = folder / filename
        relative_path = output.relative_to(ROOT).as_posix()

        row = {
            "source": "NASA_GIBS",
            "satellite": product["satellite"],
            "layer": product["layer"],
            "date": requested.isoformat(),
            "bbox": BBOX,
            "width": product["width"],
            "height": product["height"],
            "format": product["format"],
            "file_path": relative_path,
            "file_size_bytes": "",
            "sha256": "",
            "status": "",
            "attempts": 0,
            "error": "",
        }

        print(
            f"\n[{index}/{total}] "
            f"{product['layer']} {requested}"
        )

        try:
            data = None

            if output.exists() and not overwrite:
                try:
                    data = output.read_bytes()
                    validate_image(data, product)
                    row["status"] = "already_valid"
                    existing += 1
                except (OSError, ValueError):
                    print("Existing file is invalid; downloading again.")
                    data = None

            if data is None:
                data, attempts = download_image(product, requested)

                temporary_file = output.with_name(
                    output.name + ".part"
                )
                temporary_file.write_bytes(data)
                temporary_file.replace(output)

                row["status"] = "downloaded"
                row["attempts"] = attempts
                downloaded += 1

            row["file_size_bytes"] = len(data)
            row["sha256"] = sha256(data)

        except Exception as error:
            row["status"] = "failed"
            row["error"] = str(error)[:500]

            failures.append({
                "date": requested.isoformat(),
                "layer": product["layer"],
                "error": row["error"],
            })

        records.append(row)
        time.sleep(0.4)

    failed = len(failures)

    report = {
        "source": "NASA_GIBS",
        "study_period": {
            "start": f"{start_year}-01-01",
            "end": f"{end_year}-12-31",
        },
        "region": {
            "bbox": BBOX,
            "latitude": "10-20 North",
            "longitude": "97-107 East",
        },
        "requested_images": total,
        "downloaded_images": downloaded,
        "already_valid_images": existing,
        "failed_images": failed,
        "status": "complete" if failed == 0 else "incomplete",
        "products": [
            {
                "name": product["name"],
                "layer": product["layer"],
                "time_availability": extents[product["layer"]],
            }
            for product in PRODUCTS
        ],
        "manifest": MANIFEST.relative_to(ROOT).as_posix(),
        "limitations": [
            "GIBS images are rendered visualizations, not original science rasters.",
            "RGB pixel values must not be treated as temperature measurements.",
            "Monthly LST represents a monthly composite.",
            "Rendered image dimensions do not represent native science resolution.",
        ],
        "failures": failures,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
    }

    write_outputs(records, report)

    print("\n===== COLLECTION SUMMARY =====")
    print("Requested:", total)
    print("Downloaded:", downloaded)
    print("Already valid:", existing)
    print("Failed:", failed)
    print("Status:", report["status"])
    print("Manifest:", MANIFEST)
    print("Report:", REPORT)

    if failed:
        raise SystemExit(
            "Some downloads failed. Rerun to retry failed images."
        )


def main():
    parser = argparse.ArgumentParser(
        description="Collect monthly NASA GIBS imagery for EarthScape."
    )

    parser.add_argument("--start-year", type=int, default=2020)
    parser.add_argument("--end-year", type=int, default=2025)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Check date availability without downloading images.",
    )

    args = parser.parse_args()

    if (
        args.start_year < 2020
        or args.end_year > 2025
        or args.start_year > args.end_year
    ):
        parser.error("The collection period must be within 2020–2025.")

    collect(
        args.start_year,
        args.end_year,
        overwrite=args.overwrite,
        check_only=args.check_only,
    )


if __name__ == "__main__":
    main()
