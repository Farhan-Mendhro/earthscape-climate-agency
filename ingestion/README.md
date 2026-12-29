# ingestion

Prepares raw climate datasets into the shared EarthScape CSV schema:
`source,location,date,variable,value,unit`

## Modules
- `common/climate_schema.py` — column order, source name, units (`T2M=C`, `PRECTOTCORR=mm/day`, `RH2M=%`, `WS10M=m/s`), location IDs, leap-year `YEAR`/`DOY` to `YYYY-MM-DD` conversion.
- `common/validate_records.py` — numeric, geographic, date, missing-value (`-999` → `""`), and normalized row validation.
- `collectors/nasa_power/prepare_nasa_power.py` — reads all 24 raw CSVs in `data/raw/nasa_power/`, skips NASA metadata dynamically, validates every row, and atomically writes outputs.

## Run NASA POWER preparation
From the project root:

    python3 ingestion/collectors/nasa_power/prepare_nasa_power.py

Outputs:
- `data/interim/nasa_power/normalized_climate.csv` (preserves missing values as `""`)
- `data/interim/nasa_power/preparation_report.json` (row counts and rejection reasons)

## Status
- Implemented: NASA POWER preparation (`prepare_nasa_power.py`).
- Planned: NOAA, NASA GIBS, and sensor simulator.
