# hadoop

Hadoop Streaming jobs and HDFS helper scripts for processing the combined EarthScape climate dataset (`data/interim/combined/normalized_climate.csv`, schema: `source,location,date,variable,value,unit`).

## HDFS helper scripts (`hadoop/scripts/`)
- `create_hdfs_dirs.sh [hdfs_root]` — creates `raw`, `normalized`, `clean`, `summaries`, `anomalies`, and `correlations` directories on HDFS (default: `/user/earthscape`).
- `upload_data.sh <local_path> <hdfs_dest_dir>` — validates paths and uploads to HDFS without overwriting existing files.
- `run_jobs.sh <cleaning|summaries|anomalies|correlations> <hdfs_input> <hdfs_output>` — dispatches to the job script after verifying input exists and output does not exist.
- `download_output.sh <hdfs_output_path> <local_dest_path> [--overwrite]` — retrieves HDFS output safely (`-getmerge` for `.csv`/`.tsv`/`.txt` files, `-get` for directories) without overwriting unless `--overwrite` is given.

## Pipeline execution order (run inside Hadoop environment)
```bash
# 0. Prepare HDFS directories & upload the combined normalized dataset
bash hadoop/scripts/create_hdfs_dirs.sh /user/earthscape
bash hadoop/scripts/upload_data.sh \
  data/interim/combined/normalized_climate.csv \
  /user/earthscape/normalized

# 1. Monthly summaries (MUST use normalized input so missing counts are retained)
bash hadoop/scripts/run_jobs.sh summaries \
  /user/earthscape/normalized/normalized_climate.csv \
  /user/earthscape/summaries/run1

# 2. Cleaning & deduplication (drops missing, invalid rows, and conflicting duplicates)
bash hadoop/scripts/run_jobs.sh cleaning \
  /user/earthscape/normalized/normalized_climate.csv \
  /user/earthscape/clean/run1

# 3. Anomaly detection (run on cleaned data; median/MAD vs prior years of same month)
bash hadoop/scripts/run_jobs.sh anomalies \
  /user/earthscape/clean/run1 \
  /user/earthscape/anomalies/run1

# 4. Pairwise Pearson correlations (run on cleaned data; online Welford algorithm)
bash hadoop/scripts/run_jobs.sh correlations \
  /user/earthscape/clean/run1 \
  /user/earthscape/correlations/run1

# 5. Retrieve merged outputs locally
bash hadoop/scripts/download_output.sh /user/earthscape/summaries/run1 data/interim/hadoop/monthly_summaries.tsv
bash hadoop/scripts/download_output.sh /user/earthscape/clean/run1 data/interim/hadoop/cleaned_climate.csv
bash hadoop/scripts/download_output.sh /user/earthscape/anomalies/run1 data/interim/hadoop/anomalies.csv
bash hadoop/scripts/download_output.sh /user/earthscape/correlations/run1 data/interim/hadoop/correlations.csv
```

Note: Each HDFS output directory must not already exist. All mapper/reducer scripts use Python standard library only.

## Job scripts & expected output formats
| Job | Runner | Input | Output Format |
|---|---|---|---|
| `summaries` | `jobs/summaries/run_monthly_summary.sh` | Normalized CSV | TSV (13 cols): `source, location, year, month, variable, unit, average, minimum, maximum, monthly_total, valid_count, missing_count, invalid_count` (`monthly_total` is `NA` except precipitation). |
| `cleaning` | `jobs/cleaning/run_cleaning.sh` | Normalized CSV | CSV (6 cols): `source,location,date,variable,value,unit` (exact duplicates collapsed; conflicting duplicates dropped with warning). |
| `anomalies` | `jobs/anomalies/run_anomalies.sh` | Cleaned CSV | CSV-like line: `source,location,date,variable,value,unit,baseline_median=...,baseline_mad=...,baseline_years=...,baseline_n=...,score=...` |
| `correlations` | `jobs/correlations/run_correlations.sh` | Cleaned CSV | CSV (8 cols): `source,location,variable_a,unit_a,variable_b,unit_b,paired_count,pearson_r` (mixed units rejected with warning). |
