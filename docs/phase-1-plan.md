# Phase 1 plan and requirements

## Scope

Establish the software foundation so that Phases 2 to 9 can be added without changing the
architecture. No AI, retrieval or academic-search feature is in scope.

## Requirements (Phase 1 subset of the SRS)

**Users.** One local user (student or researcher). No accounts.

**Functional**

| ID | Requirement | Verified by |
|---|---|---|
| F1 | The backend exposes a versioned REST API under `/api/v1` | `test_app_setup.py` |
| F2 | `GET /health` reports application and database status as JSON | `test_health.py` |
| F3 | The frontend calls the backend through one Axios client and shows backend status | Manual run, `HealthIndicator.test.jsx` |
| F4 | If the backend is down the UI shows a clear error with a retry action | Manual run (screenshot), `api.test.js` |
| F5 | The user can navigate between all planned pages | Manual run |
| F6 | A research question can be recorded, listed and deleted | `test_queries.py` |
| F7 | The UI shows which phases are implemented | `test_queries.py`, manual run |

**Non-functional**

| ID | Requirement | Verified by |
|---|---|---|
| N1 | Layered architecture: controllers, services, repositories | Code review, `docs/architecture.md` |
| N2 | Configuration from environment, validated at start-up | `test_app_setup.py` |
| N3 | No credentials in frontend code or API responses | `test_queries.py` (key leak test) |
| N4 | All errors returned in one JSON format; unexpected errors logged | `test_queries.py` |
| N5 | Input validated before reaching services | `test_queries.py` |
| N6 | Database changes run in transactions and roll back on failure | `test_database.py` |
| N7 | Responsive layout, dark default with light toggle | Manual run |

**Constraints.** Python + Flask, React + Vite + Tailwind, SQLite, Axios.

## Checklist

| # | Task | Status |
|---|---|---|
| 1 | Project structure and Git ignore rules | Done (see note) |
| 2 | React + Vite + Tailwind configured | Done |
| 3 | Responsive dashboard shell and navigation | Done |
| 4 | Flask application factory | Done |
| 5 | Versioned REST API structure (`/api/v1`) | Done |
| 6 | Environment variables and centralised settings | Done |
| 7 | SQLite and database connection management | Done |
| 8 | Health-check endpoint | Done |
| 9 | Frontend connected to backend with Axios | Done |
| 10 | Centralised error handling and logging | Done |
| 11 | Initial tests for health endpoint and app setup | Done |
| 12 | Architecture, diagrams and setup commands documented | Done |

Note on task 1: the folder structure and `.gitignore` are in place. Run `git init` and make
the first commit yourself in the project folder so the history starts under your name.

## Acceptance criteria

| Criterion | Result | Evidence |
|---|---|---|
| Frontend starts | Pass | Vite dev server served all pages; production build succeeds |
| Backend starts | Pass | `python run.py` served requests on port 5000 |
| Frontend communicates with Flask | Pass | Dashboard shows "API healthy · database connected" (`screenshots/dashboard-healthy.png`) |
| Health endpoint returns valid JSON | Pass | `test_health.py` |
| Database connection verified | Pass | Health check runs `SELECT 1`; file database created and reopened in `test_database.py` |
| Automated tests pass | Pass | 17 backend, 13 frontend |
| Architecture and UML documentation exists | Pass | This `docs/` folder |
| No hardcoded credentials | Pass | Keys only in `.env`; `/status` returns booleans |
| Existing working code preserved | Pass | Earlier Phase 1 draft refactored: query history, theme, pages kept; later-phase tables and empty packages removed |

Verification was done in a Linux build environment. Re-run the commands in the README on
the Windows machine to confirm there.
