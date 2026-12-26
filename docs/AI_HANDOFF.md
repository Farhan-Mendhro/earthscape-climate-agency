# AI handoff
Purpose: university climate platform (EarthScape Climate Agency).
Done: React UI, Flask auth and API, MongoDB reads and feedback writes.
Not done: data pipeline, alert generation, Apache.
Last verification (2026-12-27): frontend `npm run build` passed (594.23 kB JS bundle); Vite dev server started. Blocked pending owner approval/setup: Python `.venv` + `requirements.txt` (`tests/test_api.py` failed with missing `bson`), `.env` + MongoDB (not found on machine), and Chrome DevTools browser check at 1440px/390px.
Latest frontend state (2026-12-27): White `Open dashboard` button removed from About. Single dashboard only (`/dashboard` with `Panels.tsx`). Navbar routes open separate pages (`/overview`, `/features`, `/about`, `/dashboard`, `/login`); `/` also renders the redesigned `FeaturesSection`, `OverviewSection` (no duplicate charts), and `AboutSection` (highlights, 5-step pipeline, Working Today vs Planned Next). Glass theme (`rgba(10, 22, 50, 0.35)`, `blur(14px)`, `rgba(147, 197, 253, 0.18)` border, `#f8fafc` / `#cbd5e1` text), `overflow-x: hidden; overflow-y: auto; min-height: 100vh`, `AppLayout` capped at `1200px`. Stub folders noted in `README.md`. `backend/` untouched. `npm run build` passed (601.57 kB JS bundle); browser overflow check still untested (no Chrome DevTools).
Log: PROJECT_LOG.md.
Rules: keep code beginner-readable; blue-only design; no Git, installs or environment changes
without the owner's instruction; never mark an unrun test as passed.
