# impala

Impala SQL layer for querying the HDFS outputs produced by the four EarthScape Hadoop MapReduce jobs.

All tables are **`EXTERNAL`**:
- Dropping an external table preserves the underlying HDFS data files.
- External tables do **not** guarantee read-only access.
- The current project SQL scripts create metadata and run `SELECT` queries only.
- Do **not** use `INSERT`, `LOAD DATA`, or `INSERT OVERWRITE` against these Hadoop-owned datasets.
- Hadoop must first produce its four output datasets at the documented HDFS locations before meaningful Impala queries can be run.
- Impala SQL does not create or populate those Hadoop output datasets.

Raw tables store nullable/prefixed text fields as `STRING`, and typed views (`v_*`) safely convert them to `DOUBLE`/`INT`.

## Tables, views, delimiters, and HDFS locations
| Raw Table | Typed View | Delimiter | Cols | Default HDFS Location | Source Reducer |
|---|---|---|---:|---|---|
| `monthly_summary_raw` | `v_monthly_summary` | `\t` (tab) | 13 | `/user/earthscape/summaries/run1` | `hadoop/jobs/summaries/monthly_climate_reducer.py` |
| `cleaned_climate_raw` | `v_cleaned_climate` | `,` (comma) | 6 | `/user/earthscape/clean/run1` | `hadoop/jobs/cleaning/reducer.py` |
| `anomalies_raw` | `v_anomalies` | `,` (comma) | 11 | `/user/earthscape/anomalies/run1` | `hadoop/jobs/anomalies/reducer.py` |
| `correlations_raw` | `v_correlations` | `,` (comma) | 8 | `/user/earthscape/correlations/run1` | `hadoop/jobs/correlations/reducer.py` |

Special value handling:
- None of the Hadoop jobs emit a header row.
- `monthly_summary_raw`: converts `'NA'` or `''` to `NULL` for `average`, `minimum`, `maximum`, and `monthly_total`.
- `anomalies_raw`: columns 7–11 contain `key=value` strings (`baseline_median=...`, `baseline_mad=...`, `baseline_years=...`, `baseline_n=...`, `score=...`). `v_anomalies` strips the prefix using `SPLIT_PART(..., '=', 2)` and casts to `DOUBLE`/`INT`.
- `obs_date` is used instead of `date` to avoid reserved-keyword conflicts.

## SQL execution order
Run against your Impala daemon with `impala-shell`:

```bash
impala-shell -i <impalad_host>:21000 -f impala/sql/01_create_tables.sql
impala-shell -i <impalad_host>:21000 -f impala/sql/02_monthly_summary.sql
impala-shell -i <impalad_host>:21000 -f impala/sql/03_anomalies.sql
impala-shell -i <impalad_host>:21000 -f impala/sql/04_correlations.sql
```

## Updating HDFS locations for future runs (e.g. `run2`)
After running a new Hadoop job into `/user/earthscape/.../run2`:

```sql
USE earthscape;

ALTER TABLE monthly_summary_raw SET LOCATION '/user/earthscape/summaries/run2';
ALTER TABLE cleaned_climate_raw SET LOCATION '/user/earthscape/clean/run2';
ALTER TABLE anomalies_raw       SET LOCATION '/user/earthscape/anomalies/run2';
ALTER TABLE correlations_raw    SET LOCATION '/user/earthscape/correlations/run2';

REFRESH monthly_summary_raw;
REFRESH cleaned_climate_raw;
REFRESH anomalies_raw;
REFRESH correlations_raw;
```

## Status
- SQL files written and statically checked against Hadoop reducer outputs.
- Execution against a live Impala service is **not yet tested**.
