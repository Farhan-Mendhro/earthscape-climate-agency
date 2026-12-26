# Data handoff
Fields are provisional until the data pipeline is designed.

Written by the data programs:
- climate_summary: month, temp, rain (one row per month)
- readings: sensor, region, value
- anomalies: title, severity
- predictions: label, value
- correlations: fields pending, not shown yet

Managed by the website:
- users: username, email, role, password_hash
- alerts: title, text, region, date, severity
- feedback: username, category, subject, message, created_at
