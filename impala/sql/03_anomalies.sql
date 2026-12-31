-- EarthScape Climate Agency — Climate Anomaly Queries
-- Run after 01_create_tables.sql

USE earthscape;

-- 1. Total anomaly count by source, variable, and year
SELECT
    source,
    variable,
    unit,
    year,
    COUNT(*) AS anomaly_count,
    ROUND(MAX(ABS(score)), 3) AS max_abs_score
FROM v_anomalies
GROUP BY source, variable, unit, year
ORDER BY source, variable, year;

-- 2. Top 50 strongest anomalies ranked by absolute modified z-score
SELECT
    source,
    location,
    obs_date,
    variable,
    value,
    unit,
    baseline_median,
    baseline_mad,
    baseline_years,
    baseline_n,
    score
FROM v_anomalies
WHERE score IS NOT NULL
ORDER BY ABS(score) DESC
LIMIT 50;

-- 3. Direction summary (above vs below baseline median) by variable
SELECT
    source,
    variable,
    unit,
    CASE
        WHEN value > baseline_median THEN 'above_baseline'
        WHEN value < baseline_median THEN 'below_baseline'
        ELSE 'equal'
    END AS direction,
    COUNT(*) AS anomaly_count
FROM v_anomalies
WHERE value IS NOT NULL
  AND baseline_median IS NOT NULL
GROUP BY source, variable, unit,
    CASE
        WHEN value > baseline_median THEN 'above_baseline'
        WHEN value < baseline_median THEN 'below_baseline'
        ELSE 'equal'
    END
ORDER BY source, variable, direction;

-- 4. Most recent flagged anomalies (for alerts review)
SELECT
    source,
    location,
    obs_date,
    variable,
    value,
    unit,
    baseline_median,
    score
FROM v_anomalies
ORDER BY obs_date DESC, ABS(score) DESC
LIMIT 30;
