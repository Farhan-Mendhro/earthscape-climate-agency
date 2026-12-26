# EarthScape Climate Agency
A university climate intelligence platform.
Stack: React, TypeScript, Vite, Flask, PyMongo, MongoDB.
Folders: frontend/, backend/, tests/, docs/; the rest are notes for future stages.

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

## Stub / placeholder folders (not implemented yet)
- `analytics/`, `database/`, `deployment/`, `hadoop/`, `impala/`, `ingestion/`, `tableau/`: short README notes for planned future stages.
