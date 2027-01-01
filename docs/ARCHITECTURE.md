# Architecture
    Browser (React) -> fetch /api -> Vite proxy -> Flask :5000 -> PyMongo -> MongoDB

- Login: Flask checks the password hash and sets a signed, HttpOnly session cookie.
- Each protected request reads the user again and checks the role.
- Without a session, the Vite dev server shows sample data. A production build redirects to login.
- Integration (offline): `integration/load_results_to_mongodb.py` loads ingestion/analytics CSV results into MongoDB for the dashboard (needs MongoDB, `.env`, and `requirements.txt` installed).
- Tableau (offline): `tableau/export_for_tableau.py` turns analytics CSV outputs into Tableau-ready exports in `tableau/exports/` (plus a monthly `climate_summary.csv`); workbooks (.twb/.tmn) are owner-supplied in `tableau/workbooks/`. Not part of the live request path.
