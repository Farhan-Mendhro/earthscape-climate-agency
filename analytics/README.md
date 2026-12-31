# analytics

Standalone Python and R climate analysis scripts for EarthScape.

> **Important:** These scripts currently read the combined normalized CSV (`data/interim/combined/normalized_climate.csv`) **directly and independently** of the Hadoop/Impala pipeline.

## Standard input schema
All scripts accept the six-column EarthScape climate CSV:
`source,location,date,variable,value,unit`

(Missing measurements are empty strings `""`, or sentinel tokens such as `-999`, `-999.0`, `-999.9`, `-9999`, `na`, `null`, `none`, `missing`.)

## Dependencies
- **All Python scripts** (`trends/`, `anomaly_detection/`, `correlations/`, `models/`): Python 3 standard library **only** (see `models/requirements.txt`).
- **Notebook** (`notebooks/climate_analysis.ipynb`): optional `pandas`, `matplotlib`, `jupyter`.
- **R cross-check** (`r/validate_analysis.R`): base R only (`Rscript`).

## Scripts, outputs, and execution order
Run commands from the project root:

### 1. Monthly & yearly trends
```bash
python3 analytics/trends/climate_trend_analysis.py \
  data/interim/combined/normalized_climate.csv \
  data/interim/analytics/trends.csv --overwrite
```
- **Output columns:** `source,location,variable,unit,period_type,period,statistic,result,change,valid_days,expected_days,complete`
- Precipitation totals use `mm` (converting `mm/day` → `mm`) and mark incomplete periods as `partial_total`.

### 2. Anomaly detection (median / MAD baseline)
```bash
python3 analytics/anomaly_detection/climate_anomaly_detector.py \
  data/interim/combined/normalized_climate.csv \
  -o data/interim/analytics/anomaly_results.csv --only-anomalies
```
- **Output columns:** `row,source,location,variable,date,unit,observed,status,direction,score,baseline_median,baseline_mad,baseline_n,baseline_years,baseline_period,reason`
- Uses prior years' readings from the same calendar month (modified z-score with MAD, mean-abs-dev fallback).

### 3. Pairwise Pearson correlations
```bash
python3 analytics/correlations/climate_correlation_analyzer.py \
  data/interim/combined/normalized_climate.csv \
  -o data/interim/analytics/correlation_results.csv
```
- **Output columns:** `source,location,variable_1,unit_1,variable_2,unit_2,paired_observations,first_date,last_date,pearson_r,status,note`
- Pairs variables only when `(source, location, date)` match.

### 4. Linear temperature trend model (train → evaluate → predict)
```bash
# Train (one location + one temperature variable: T2M, TMAX, or TMIN)
python3 analytics/models/train_climate_model.py \
  data/interim/combined/normalized_climate.csv \
  data/interim/analytics/t2m_model.json \
  --location lat_10.000_lon_97.500 --variable T2M --source NASA_POWER --overwrite

# Evaluate on held-out latest months vs monthly-average baseline
python3 analytics/models/evaluate_climate_model.py \
  data/interim/combined/normalized_climate.csv \
  data/interim/analytics/t2m_model.json \
  --output data/interim/analytics/t2m_eval.csv --overwrite

# Predict future months (defaults to month after train_end, 12 months)
python3 analytics/models/predict_climate_trends.py \
  data/interim/analytics/t2m_model.json \
  data/interim/analytics/predictions.csv \
  --months 12 --overwrite
```
- **Model JSON:** shared linear slope + 12 monthly intercepts (`monthly_linear_temperature_trend`).
- **Evaluation CSV:** `month,actual,predicted,unit`.
- **Predictions CSV:** `source,location,variable,month,predicted_value,unit,model_type,train_start,train_end`.

### 5. Independent R cross-check (optional)
```bash
Rscript analytics/r/validate_analysis.R \
  data/interim/combined/normalized_climate.csv \
  data/interim/analytics/r_stats.csv \
  data/interim/analytics/r_correlations.csv --overwrite
```
- Note: base R loads the entire CSV into memory.

### 6. Exploratory notebook (optional)
```bash
jupyter notebook analytics/notebooks/climate_analysis.ipynb
```
- Uses a single chunked pass (`chunksize=250_000`) over `data/interim/combined/normalized_climate.csv`.
