# hadoop

Hadoop Streaming jobs and HDFS helper scripts for EarthScape climate data.

## Scripts
- `scripts/create_hdfs_dirs.sh [hdfs_root]` — creates `raw`, `normalized`, `clean`, `summaries`, `anomalies`, and `correlations` directories on HDFS (default: `/user/earthscape`).
- `scripts/upload_data.sh <local_path> <hdfs_dest_dir>` — validates paths and uploads without overwriting existing HDFS targets.
- `scripts/run_jobs.sh <cleaning|summaries|anomalies|correlations> <hdfs_input> <hdfs_output>` — dispatches to the job runner after verifying input exists and output does not exist.

## Actual job runners
- `cleaning` → `jobs/cleaning/run_cleaning.sh`
- `summaries` → `jobs/summaries/run_monthly_summary.sh` (partitions/sorts/groups on first 6 key fields)
- `anomalies` → `jobs/anomalies/run_anomalies.sh` (robust median/MAD baseline on prior years of the same calendar month)
- `correlations` → `jobs/correlations/run_correlations.sh` (secondary sort by `source|location` then `date`; streaming Welford correlation with units)

## Pipeline order (run in Hadoop environment)
    bash hadoop/scripts/create_hdfs_dirs.sh /user/earthscape
    bash hadoop/scripts/upload_data.sh data/interim/nasa_power/normalized_climate.csv /user/earthscape/normalized

    # 1. Monthly summaries (run on NORMALIZED input so missing counts are retained)
    bash hadoop/scripts/run_jobs.sh summaries /user/earthscape/normalized/normalized_climate.csv /user/earthscape/summaries/run1

    # 2. Cleaning & deduplication (rejects -999, invalid rows, conflicting duplicates)
    bash hadoop/scripts/run_jobs.sh cleaning /user/earthscape/normalized/normalized_climate.csv /user/earthscape/clean/run1

    # 3. Anomaly detection (run on cleaned data)
    bash hadoop/scripts/run_jobs.sh anomalies /user/earthscape/clean/run1 /user/earthscape/anomalies/run1

    # 4. Pairwise Pearson correlations (run on cleaned data)
    bash hadoop/scripts/run_jobs.sh correlations /user/earthscape/clean/run1 /user/earthscape/correlations/run1

Note: Each output directory must not already exist on HDFS.
