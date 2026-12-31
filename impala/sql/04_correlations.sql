-- EarthScape Climate Agency — Climate Variable Correlation Queries
-- Run after 01_create_tables.sql

USE earthscape;

-- 1. Average Pearson correlation per variable pair across locations (min 30 paired days)
SELECT
  source,
  variable_a,
  unit_a,
  variable_b,
  unit_b,
  COUNT(*) AS location_count,
  ROUND(AVG(pearson_r), 4) AS avg_pearson_r,
  ROUND(MIN(pearson_r), 4) AS min_pearson_r,
  ROUND(MAX(pearson_r), 4) AS max_pearson_r,
  MIN(paired_count) AS min_paired_days
FROM v_correlations
WHERE pearson_r IS NOT NULL
AND paired_count >= 30
GROUP BY source, variable_a, unit_a, variable_b, unit_b
ORDER BY source, ABS(AVG(pearson_r)) DESC;

-- 2. Top 30 strongest positive correlations
SELECT
  source,
  location,
  variable_a,
  unit_a,
  variable_b,
  unit_b,
  paired_count,
  pearson_r
FROM v_correlations
WHERE pearson_r IS NOT NULL
AND pearson_r > 0
AND paired_count >= 30
ORDER BY pearson_r DESC
LIMIT 30;

-- 3. Top 30 strongest negative correlations
SELECT
  source,
  location,
  variable_a,
  unit_a,
  variable_b,
  unit_b,
  paired_count,
  pearson_r
FROM v_correlations
WHERE pearson_r IS NOT NULL
AND pearson_r < 0
AND paired_count >= 30
ORDER BY pearson_r ASC
LIMIT 30;

-- 4. Summary of correlation pairs with strong magnitude (|r| >= 0.7)
SELECT
  source,
  variable_a,
  unit_a,
  variable_b,
  unit_b,
  COUNT(*) AS strong_locations
FROM v_correlations
WHERE pearson_r IS NOT NULL
AND paired_count >= 30
AND ABS(pearson_r) >= 0.7
GROUP BY source, variable_a, unit_a, variable_b, unit_b
ORDER BY strong_locations DESC;
