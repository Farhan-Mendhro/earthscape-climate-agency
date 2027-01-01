# tableau

External visual reports for EarthScape Climate Agency, built with Tableau.
This folder holds the CSV data that feeds Tableau, plus space for the
workbook files (`.twb` / `.tmn`) the project owner creates in Tableau Desktop.

## Purpose

Turn the climate analysis results into flat CSV files that Tableau can open
directly, so reports and dashboards can be built outside the web app.

## Where the export data comes from

- `analytics/` scripts (see `analytics/README.md`) write their results to
  `data/interim/analytics/`: monthly/yearly trends, anomaly detection,
  pairwise correlations, model evaluation, and future predictions.
- `tableau/export_for_tableau.py` copies those results into
  `tableau/exports/` and also builds `climate_summary.csv` from the combined
  normalized table `data/interim/combined/normalized_climate.csv`.

Run the export (Python standard library only, nothing to install):

```bash
python3 tableau/export_for_tableau.py
```

It is safe to run any time: files that do not exist yet are reported as
"not found yet" and simply skipped.

## Data schema

The exports mirror the data contract in `docs/DATA_HANDOFF.md`:

| Export file          | Data category  | Columns (source) |
|----------------------|----------------|------------------|
| `climate_summary.csv`| climate_summary| `source, month, temp, temp_unit, rain_rate, rain_rate_unit, rain_mm, rain_mm_unit` (built here, one row per source and month; see the notes below) |
| `climate_trends.csv` | (analytics)    | `source,location,variable,unit,period_type,period,statistic,result,change,valid_days,expected_days,complete` |
| `anomalies.csv`      | anomalies      | `row,source,location,variable,date,unit,observed,status,direction,score,baseline_median,baseline_mad,baseline_n,baseline_years,baseline_period,reason` |
| `correlations.csv`   | correlations   | `source,location,variable_1,unit_1,variable_2,unit_2,paired_observations,first_date,last_date,pearson_r,status,note` |
| `predictions.csv`    | predictions    | `source,location,variable,month,predicted_value,unit,model_type,train_start,train_end` |
| `model_evaluation.csv`| (analytics)   | `month,actual,predicted,unit` |

`climate_summary.csv` columns, in detail:

| Column          | Unit   | What it is |
|-----------------|--------|------------|
| `source`        | -      | `NASA_POWER`, `NOAA_GHCN_DAILY`, or `SIMULATED`; first column, one row per source and month |
| `month`         | -      | `YYYY-MM` for that source |
| `temp`          | `C`    | mean T2M temperature of that source's readings in the month |
| `temp_unit`     | -      | always `C` |
| `rain_rate`     | `mm/day` | mean daily precipitation rate from `PRECTOTCORR` in the month |
| `rain_rate_unit`| -      | always `mm/day` |
| `rain_mm`       | `mm`   | mean daily precipitation total from `PRCP` in the month |
| `rain_mm_unit`  | -      | always `mm` |

Why every source gets its own row: NASA POWER, NOAA GHCN-Daily and SIMULATED
measure different variables, so their values are never averaged or mixed in
one row. A source that does not measure a variable leaves that cell empty -
this means "no data for this variable", not missing or broken readings.
In practice: NOAA rows have `temp` and `rain_rate` empty (NOAA contributes
only `PRCP` here), and NASA POWER / SIMULATED rows have `rain_mm` empty.
The NOAA daily extremes `TMAX` / `TMIN` are deliberately not folded into
`temp`, because `temp` is T2M only.

Why rain has two columns: `PRECTOTCORR` is a rate in mm/day and `PRCP` is a
daily total in mm. They are different measurements with different units, so
the export never averages or adds them together - each keeps its own column
and unit. (This extends the single provisional `rain` field in
`docs/DATA_HANDOFF.md`, which could not safely carry both units.)

Notes:
- `readings` (sensor, region, value) and website-managed data (users, alerts,
  feedback) live in MongoDB and are not exported here; MongoDB is not
  available on this machine.
- The model file (`t2m_model.json`) stays in `data/interim/analytics/`;
  Tableau reports use the prediction/evaluation CSVs instead.

## Using tableau/exports/

1. Run `python3 tableau/export_for_tableau.py` after the analytics scripts
   have produced results (see `analytics/README.md` for the commands).
2. Open each CSV in Tableau Desktop (Data > Connect to File > Text File, or
   Drag and Drop a CSV onto a blank workbook).
3. Build views from them, for example: temperature and rain by month from
   `climate_summary.csv` (filter to one `source` per view - NOAA rows only
   carry `rain_mm`, NASA POWER / SIMULATED rows only carry `temp` and
   `rain_rate`), anomaly counts by severity/status from `anomalies.csv`,
   and predicted vs. actual months from `predictions.csv` /
   `model_evaluation.csv`. Do not plot `rain_rate` and `rain_mm` on one
   axis - different units.

The `.gitkeep` file keeps the folder in git even while it is empty.
Exported CSVs are generated output; committing them is optional.

## Using tableau/workbooks/

Save Tableau workbook files here:
- `.twb` - Tableau workbook (text XML; the sheets, connections, and views).
- `.tmn` - Tableau data source / extract packaging, if used.

This repo cannot create those files (no Tableau software on this machine),
so they are supplied by the owner from Tableau Desktop and referenced back
to the CSVs in `tableau/exports/`.

## Current limitations

- No Tableau software (Desktop or Server) is installed on this machine, so
  no workbook can be built or opened here; only the CSV exports are produced.
- The exports depend on the analytics outputs. Right now
  `data/interim/analytics/` has not been generated yet, so only
  `climate_summary.csv` (built from the combined CSV) exists; the other five
  exports appear once the analytics scripts are run (commands in
  `analytics/README.md`).
- `climate_summary.csv` averages all locations within one source into a
  single monthly value; it is a coarse overview, and per-station detail
  lives in `climate_trends.csv` and the other analytics exports.
- The rain figures come from different sources (PRECTOTCORR from NASA POWER /
  SIMULATED, PRCP from NOAA) and are not cross-validated against each other;
  there is no single combined rainfall figure, on purpose.
- MongoDB is not available on this machine, so website-side data (users,
  alerts, feedback, readings) cannot be exported here yet.