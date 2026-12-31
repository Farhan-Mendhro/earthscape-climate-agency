-- EarthScape Climate Agency — Impala Database, External Tables, and Typed Views
--
-- IMPORTANT:
-- 1. Dropping an EXTERNAL table does not delete its underlying HDFS files.
--    External tables do not enforce read-only access.
--    Never run INSERT, LOAD DATA, or INSERT OVERWRITE against these Hadoop-owned tables.
-- 2. None of the four Hadoop MapReduce jobs emit a header row.
-- 3. Numeric columns that may contain 'NA' or 'key=value' prefixes are stored as STRING
--    in the raw tables and safely converted to numeric types in the views below.
-- 4. To point to a future Hadoop run (e.g. run2), run ALTER TABLE ... SET LOCATION '...'
--    followed by REFRESH <table>;

CREATE DATABASE IF NOT EXISTS earthscape
COMMENT 'EarthScape Climate Agency Hadoop output tables';

USE earthscape;

-- ---------------------------------------------------------------------------
-- 1. Monthly climate summaries (TAB-separated, 13 columns)
--    Source: hadoop/jobs/summaries/monthly_climate_reducer.py
-- ---------------------------------------------------------------------------
CREATE EXTERNAL TABLE IF NOT EXISTS monthly_summary_raw (
    source        STRING,
    location      STRING,
    year          INT,
    month         STRING,
    variable      STRING,
    unit          STRING,
    average       STRING,
    minimum       STRING,
    maximum       STRING,
    monthly_total STRING,
    valid_count   INT,
    missing_count INT,
    invalid_count INT
)
ROW FORMAT DELIMITED
FIELDS TERMINATED BY '\t'
LINES TERMINATED BY '\n'
STORED AS TEXTFILE
LOCATION '/user/earthscape/summaries/run1'
TBLPROPERTIES (
    'serialization.null.format' = ''
);

DROP VIEW IF EXISTS v_monthly_summary;
CREATE VIEW v_monthly_summary AS
SELECT
    source,
    location,
    year,
    CAST(month AS INT) AS month_num,
    month,
    variable,
    unit,
    CASE WHEN average IN ('NA', '') THEN NULL ELSE CAST(average AS DOUBLE) END AS average,
    CASE WHEN minimum IN ('NA', '') THEN NULL ELSE CAST(minimum AS DOUBLE) END AS minimum,
    CASE WHEN maximum IN ('NA', '') THEN NULL ELSE CAST(maximum AS DOUBLE) END AS maximum,
    CASE WHEN monthly_total IN ('NA', '') THEN NULL ELSE CAST(monthly_total AS DOUBLE) END AS monthly_total,
    CASE
        WHEN variable IN ('PRECTOTCORR', 'PRCP', 'PRECIPITATION')
            THEN 'mm'
        ELSE unit
    END AS monthly_total_unit,
    valid_count,
    missing_count,
    invalid_count
FROM monthly_summary_raw;

-- ---------------------------------------------------------------------------
-- 2. Cleaned climate records (COMMA-separated, 6 columns)
--    Source: hadoop/jobs/cleaning/reducer.py
-- ---------------------------------------------------------------------------
CREATE EXTERNAL TABLE IF NOT EXISTS cleaned_climate_raw (
    source   STRING,
    location STRING,
    obs_date STRING,
    variable STRING,
    value    STRING,
    unit     STRING
)
ROW FORMAT DELIMITED
FIELDS TERMINATED BY ','
LINES TERMINATED BY '\n'
STORED AS TEXTFILE
LOCATION '/user/earthscape/clean/run1'
TBLPROPERTIES (
    'serialization.null.format' = ''
);

DROP VIEW IF EXISTS v_cleaned_climate;
CREATE VIEW v_cleaned_climate AS
SELECT
    source,
    location,
    obs_date,
    YEAR(CAST(obs_date AS TIMESTAMP)) AS year,
    MONTH(CAST(obs_date AS TIMESTAMP)) AS month_num,
    variable,
    CASE WHEN value IN ('NA', '') THEN NULL ELSE CAST(value AS DOUBLE) END AS value,
    unit
FROM cleaned_climate_raw;

-- ---------------------------------------------------------------------------
-- 3. Climate anomalies (COMMA-separated, 11 columns; cols 7-11 are key=value)
--    Source: hadoop/jobs/anomalies/reducer.py
-- ---------------------------------------------------------------------------
CREATE EXTERNAL TABLE IF NOT EXISTS anomalies_raw (
    source              STRING,
    location            STRING,
    obs_date            STRING,
    variable            STRING,
    value               STRING,
    unit                STRING,
    baseline_median_kv  STRING,
    baseline_mad_kv     STRING,
    baseline_years_kv   STRING,
    baseline_n_kv       STRING,
    score_kv            STRING
)
ROW FORMAT DELIMITED
FIELDS TERMINATED BY ','
LINES TERMINATED BY '\n'
STORED AS TEXTFILE
LOCATION '/user/earthscape/anomalies/run1'
TBLPROPERTIES (
    'serialization.null.format' = ''
);

DROP VIEW IF EXISTS v_anomalies;
CREATE VIEW v_anomalies AS
SELECT
    source,
    location,
    obs_date,
    YEAR(CAST(obs_date AS TIMESTAMP)) AS year,
    MONTH(CAST(obs_date AS TIMESTAMP)) AS month_num,
    variable,
    CASE WHEN value IN ('NA', '') THEN NULL ELSE CAST(value AS DOUBLE) END AS value,
    unit,
    CAST(NULLIF(SPLIT_PART(baseline_median_kv, '=', 2), '') AS DOUBLE) AS baseline_median,
    CAST(NULLIF(SPLIT_PART(baseline_mad_kv, '=', 2), '') AS DOUBLE) AS baseline_mad,
    CAST(NULLIF(SPLIT_PART(baseline_years_kv, '=', 2), '') AS INT) AS baseline_years,
    CAST(NULLIF(SPLIT_PART(baseline_n_kv, '=', 2), '') AS INT) AS baseline_n,
    CAST(NULLIF(SPLIT_PART(score_kv, '=', 2), '') AS DOUBLE) AS score
FROM anomalies_raw;

-- ---------------------------------------------------------------------------
-- 4. Pairwise Pearson correlations (COMMA-separated, 8 columns)
--    Source: hadoop/jobs/correlations/reducer.py
-- ---------------------------------------------------------------------------
CREATE EXTERNAL TABLE IF NOT EXISTS correlations_raw (
    source       STRING,
    location     STRING,
    variable_a   STRING,
    unit_a       STRING,
    variable_b   STRING,
    unit_b       STRING,
    paired_count INT,
    pearson_r    STRING
)
ROW FORMAT DELIMITED
FIELDS TERMINATED BY ','
LINES TERMINATED BY '\n'
STORED AS TEXTFILE
LOCATION '/user/earthscape/correlations/run1'
TBLPROPERTIES (
    'serialization.null.format' = ''
);

DROP VIEW IF EXISTS v_correlations;
CREATE VIEW v_correlations AS
SELECT
    source,
    location,
    variable_a,
    unit_a,
    variable_b,
    unit_b,
    paired_count,
    CASE WHEN pearson_r IN ('NA', '') THEN NULL ELSE CAST(pearson_r AS DOUBLE) END AS pearson_r
FROM correlations_raw;
