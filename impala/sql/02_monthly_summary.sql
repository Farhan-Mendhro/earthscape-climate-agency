-- EarthScape Climate Agency — Monthly Summary & Trend Queries
-- Run after 01_create_tables.sql

USE earthscape;

-- 1. Dataset coverage and missing/invalid counts by source and variable
SELECT
    source,
    variable,
    unit,
    COUNT(*) AS month_location_groups,
    SUM(valid_count) AS total_valid_readings,
    SUM(missing_count) AS total_missing_readings,
    SUM(invalid_count) AS total_invalid_readings
FROM v_monthly_summary
GROUP BY source, variable, unit
ORDER BY source, variable;

-- 2. Monthly average temperature trend by source and year-month (T2M, TMAX, TMIN)
SELECT
    source,
    variable,
    unit,
    year,
    month,
    ROUND(AVG(average), 2) AS avg_temperature,
    ROUND(MIN(minimum), 2) AS lowest_reading,
    ROUND(MAX(maximum), 2) AS highest_reading,
    SUM(valid_count) AS valid_readings
FROM v_monthly_summary
WHERE variable IN ('T2M', 'TMAX', 'TMIN')
  AND average IS NOT NULL
GROUP BY source, variable, unit, year, month
ORDER BY source, variable, year, month;

-- 3. Monthly precipitation totals by source and year-month
SELECT
    source,
    variable,
    monthly_total_unit,
    year,
    month,
    ROUND(AVG(monthly_total), 2) AS avg_location_monthly_total,
    ROUND(MAX(monthly_total), 2) AS max_location_monthly_total,
    SUM(valid_count) AS valid_readings,
    SUM(missing_count) AS missing_readings
FROM v_monthly_summary
WHERE variable IN ('PRECTOTCORR', 'PRCP', 'PRECIPITATION')
GROUP BY source, variable, monthly_total_unit, year, month
ORDER BY source, variable, year, month;

-- 4. Top 20 wettest location-months across the study period
SELECT
    source,
    location,
    year,
    month,
    variable,
    monthly_total_unit,
    monthly_total,
    valid_count,
    missing_count
FROM v_monthly_summary
WHERE variable IN ('PRECTOTCORR', 'PRCP', 'PRECIPITATION')
  AND monthly_total IS NOT NULL
ORDER BY monthly_total DESC
LIMIT 20;

-- 5. Locations with the highest missing-reading counts
SELECT
    source,
    location,
    variable,
    SUM(valid_count) AS valid_readings,
    SUM(missing_count) AS missing_readings,
    SUM(invalid_count) AS invalid_readings
FROM v_monthly_summary
GROUP BY source, location, variable
HAVING SUM(missing_count) > 0
ORDER BY missing_readings DESC
LIMIT 25;
