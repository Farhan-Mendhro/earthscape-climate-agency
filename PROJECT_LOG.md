# Project log
## Important files
- frontend/src/App.tsx: routes. pages/: screens. components/Panels.tsx: dashboard charts.
- frontend/src/services/: API calls. types/: data shapes. data/demo.ts: sample data.
- backend/app.py: API. auth.py: login and roles. database.py: MongoDB. create_user.py: users.
- tests/test_api.py: API tests. docs/: architecture and data notes.

## Commands
See README.md.

## Tests passed in the build environment
TypeScript check, production build, 4 API tests (database mocked).

## Verified on this machine (2026-12-27)
- Passed: `npm --prefix frontend run build` (`tsc --noEmit && vite build`, 3.21s; `dist/assets/index-Dmcardbs.js` is 594.23 kB).
- Vite dev server started on `http://127.0.0.1:5173/` (stopped after check).
- Node v20.20.2, npm 10.8.2, Python 3.12.3 present; `frontend/node_modules/` already installed.
- Failed: `python3 tests/test_api.py` (`ModuleNotFoundError: No module named 'bson'`). No `.venv` and `flask`/`pymongo`/`python-dotenv`/`werkzeug` are not installed.
- Untested / blocked: Browser page inspection at 1440x900 and 390x844 (Chrome DevTools remote debugging unavailable; no `DevToolsActivePort` and no Chrome/Chromium binary in `PATH`).
- Untested / blocked: Real MongoDB, `.env`, `create_user.py`, Flask startup, login, dashboard, alerts, and feedback against MongoDB (`.env` missing; `mongod`/`mongosh`/`mongo` not found and no listener on localhost).

## Pending
Python `.venv` + `requirements.txt` install (needs owner approval), `.env` setup, MongoDB setup,
`tests/test_api.py` re-run, `create_user.py`, Flask startup with `.env`, login/dashboard/alerts/feedback
against real MongoDB, desktop (1440px) and mobile (390px) browser check on this machine.

## Frontend updates (2026-12-27)
- Removed the white `Open dashboard` button at the bottom of the About section.
- Eliminated the duplicate dashboard: `/dashboard` is now the single climate dashboard (`Panels.tsx` with KPIs, temperature/rainfall charts, sensor readings, anomalies, predictions, and `SAMPLE DATA` badges).
- Redesigned main-page components into reusable modules used on both `/` (`Landing.tsx` scrollable sections with `scroll-margin-top`) and their own dedicated navbar pages (`/overview`, `/features`, `/about`):
  - `components/FeaturesSection.tsx`: icon badges, status tags (`Ready` / `Ready in UI` / `Planned`), clear 4-card grid.
  - `components/OverviewSection.tsx`: 2-column summary with tracked indicators and platform modules (no duplicate charts).
  - `components/AboutSection.tsx`: redesigned with 3 highlight cards, numbered 5-step pipeline (`01 Collect` → `05 Visualize`) with icons and descriptions, and Working Today vs Planned Next split cards.
- Navbar (`layouts/PublicLayout.tsx`) links directly to separate routes: `/overview`, `/features`, `/about`, `/dashboard`, `/login`, with active route styling.
- Scrolling & theme (`styles/main.css`): `html, body` use `overflow-x: hidden; overflow-y: auto; min-height: 100vh;` (no `height: 100vh` locks); translucent glass surfaces (`rgba(10, 22, 50, 0.35)`, `backdrop-filter: blur(14px)`, `rgba(147, 197, 253, 0.18)` border) with `#f8fafc` / `#cbd5e1` text; `.app-container` capped at `1200px` centered.
- Documented stub big-data folders (`analytics/`, `database/`, `deployment/`, `hadoop/`, `impala/`, `ingestion/`, `tableau/`) in `README.md`. Left `backend/` untouched.
- Passed: `npm --prefix frontend run build` (`tsc --noEmit && vite build`, 3.43s; `dist/assets/index-Dm4l2mqL.js` is 601.57 kB).
- Still untested: live browser visual and overflow check at `1440x900`, `390x844`, and ultrawide (Chrome DevTools remote debugging unavailable on this machine).

## Notes / Discrepancies
- None. Navbar routes open separate pages (`/overview`, `/features`, `/about`, `/dashboard`), while `/` also displays the redesigned sections without duplicating `/dashboard`.

## Known limitations
No login rate limiting. Data fields are provisional. JavaScript bundle is over 500 kB.

## Landing page redesign
Flowora-style hero (components/Circuit.tsx, HeroCards.tsx), separate Overview, Features and
About sections. Checked in headless Chromium at 1440x900 and 390x844: nav links, no page
errors, no horizontal overflow.
