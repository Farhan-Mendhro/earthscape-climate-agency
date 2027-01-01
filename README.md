# EarthScape Climate Agency
A university climate intelligence platform.
Stack: React, TypeScript, Vite, Flask, PyMongo, MongoDB.
Folders: frontend/, backend/, tests/, docs/, plus the big-data stages in analytics/, ingestion/, hadoop/, impala/, database/, deployment/, integration/, tableau/.

## Frontend preview (npm only, Node 20.19+)
    Landing page, login, dashboard, alerts and feedback with sample data.
    cd frontend
    npm install
    npm run dev

## Backend (from the project root, MongoDB running)
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env
    python3 -c "import secrets; print(secrets.token_hex(32))"   # put this in SECRET_KEY in .env
    python3 backend/create_user.py
    python3 backend/app.py

MONGO_URI and MONGO_DB in .env select the database.

## Working
Login, logout, roles, dashboard and alert reads, feedback saving, preview.
## Planned
Data pipeline, alert generation, Apache deployment.

## Big-data folders
- `analytics/`, `ingestion/`, `hadoop/`, `impala/`: implemented scripts and SQL; see each folder's README.
- `database/`, `deployment/`: planned stages; placeholder notes only for now.
- `integration/`: `load_results_to_mongodb.py` loads pipeline results into MongoDB (not runnable here yet; see its README).
- `tableau/`: `export_for_tableau.py` builds Tableau-ready CSV exports in `tableau/exports/`; workbooks (.twb/.tmn) are owner-supplied.
