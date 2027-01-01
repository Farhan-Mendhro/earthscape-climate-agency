# ingestion

> **The 20% that matters:** this folder turns messy downloads into one
> clean table. Everything else in the project reads that table — and
> nothing else.

## The whole story in 3 stops

```
data/raw/          →   data/interim/<source>/   →   data/interim/combined/
downloads             one clean file per source     ONE master table
(never edited)        (validated, same shape)       (~3.2M rows)

                                          ↑ assembled by
                                   assemble_climate_data.py
```

| Stop | What it is | Who writes it |
|------|-----------|---------------|
| **raw** | Files downloaded as-is from NASA / NOAA | collectors (download step only) |
| **interim** | Cleaned, standardized, one folder per source | collectors (validate + normalize + save) |
| **combined** | All sources glued into one table — **this is what analytics & Tableau read** | `assemble_climate_data.py` |

## The one idea behind everything

Every collector is the same 4-step assembly line:

```
DOWNLOAD  →  VALIDATE  →  NORMALIZE  →  SAVE
```

NASA POWER, NOAA, and the sensor simulator all do these four steps —
they just download different things. They never know each other's
formats because they all follow one shared rulebook (`common/`), and
the assembler at the end trusts that rulebook.

**Adding a new data source = copy a collector, change the download URL.**

## The shared schema

Every row in every file looks exactly like this:

```
source,location,date,variable,value,unit
NASA_POWER,STATION_1,2020-01-01,T2M,24.82,C
```

| Variable | Unit | What it measures |
|----------|------|------------------|
| `T2M` | °C | air temperature |
| `RH2M` | % | humidity |
| `WS10M` | m/s | wind speed |
| `PRECTOTCORR` | mm/day | rain **rate** (NASA) |
| `PRCP` | mm | rain **total** (NOAA) |

⚠️ **Never mix units.** A rain rate and a rain total are different
measurements — they live in separate rows and are never added or
averaged together.

## The folder map

| File | One-line job |
|------|--------------|
| `common/climate_schema.py` | The rulebook above: columns, sources, units, date fixes. **Edit rules here — never inside a collector.** |
| `common/validate_records.py` | The bouncer: rejects bad numbers, dates, and junk values (`-999` → `""`). |
| `collectors/nasa_power/prepare_nasa_power.py` | Cleans NASA POWER's 24 raw CSVs. |
| `collectors/noaa/collect_noaa.py` | Downloads NOAA station data for the study region. |
| `collectors/nasa_gibs/collect_gibs.py` | Records satellite-imagery metadata only — imagery never enters the climate table. |
| `simulator/run_sensor_feed.py` | Writes fake sensor events to `data/raw/sensors/`. |
| `simulator/normalize_sensor_events.py` | Cleans those events into the schema. |
| `simulator/generate_sensor_data.py` | Standalone synthetic-data generator (takes an output path). |
| `assemble_climate_data.py` | **Run this LAST.** Glues every per-source file into the master table. |

## How to run (from the project root)

```bash
# 1. collectors — run whichever source you need
python3 ingestion/collectors/nasa_power/prepare_nasa_power.py
python3 ingestion/collectors/noaa/collect_noaa.py    # defaults: years 2020–2025, lat 10–20, lon 97–107
python3 ingestion/collectors/nasa_gibs/collect_gibs.py

# 2. sensor simulator (optional): run the feed, then normalize it
python3 ingestion/simulator/run_sensor_feed.py       # Ctrl+C to stop, or --duration-seconds N
python3 ingestion/simulator/normalize_sensor_events.py

# 3. ALWAYS finish with the assembler
python3 ingestion/assemble_climate_data.py
```

Every run leaves two things beside itself:
- a `normalized_climate.csv` — the actual data
- a JSON report — row counts and rejection reasons (an audit trail, not data)

## Status

✅ Implemented and already run: NASA POWER, NOAA, NASA GIBS, sensor
simulator, and the assembler. The master table exists at
`data/interim/combined/normalized_climate.csv`.

## 80/20 cheat sheet

**Read these 3 files and you understand the whole folder:**

1. `common/climate_schema.py` — all the rules live here
2. `collectors/nasa_power/prepare_nasa_power.py` — one collector, start to finish (the others repeat the same pattern)
3. `assemble_climate_data.py` — how everything becomes one table

**Safe to ignore:** `__pycache__/`, JSON reports, the imagery manifest.

**Golden rule — if a number looks wrong, trace it backwards:**

```
combined file  →  which source  →  which collector  →  which raw file
```

Raw is never edited. Everything else is derived from it.