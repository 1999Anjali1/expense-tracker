# Smart Expense Tracker

![Tests](https://github.com/1999Anjali1/expense-tracker/actions/workflows/tests.yml/badge.svg)

**Live demo:** https://expense-tracker-nksc.onrender.com  (log in with `demo@example.com` / `demo12345`)
*Free server: the first visit after a quiet period can take about a minute to wake up.*

A full-stack expense tracker: users register, log in, record expenses, set a monthly budget
and see where their money goes. Built with a **FastAPI** backend, an **Angular 22** frontend
and **PostgreSQL**, with automated tests and CI/CD.

## Features

- Register and log in (JWT authentication, Argon2 password hashing)
- Each user sees only their own data
- Add, edit, delete and filter expenses by month and category
- Monthly budget with OK / WARNING / OVER_BUDGET status
- Summary report: totals by category, month-by-month totals, top expenses
- Interactive API documentation at `/docs`

## Architecture

```mermaid
flowchart LR
    B[Browser] -->|HTTPS| S
    subgraph S [One Docker container]
        A[Angular 22 app<br/>static files] 
        F[FastAPI<br/>REST API /api]
    end
    F -->|SQLAlchemy| D[(PostgreSQL)]
```

The backend is layered so each part has one job:

```
Request → Router (HTTP) → Service (business logic) → Model (SQLAlchemy) → Database
                ↑                    ↑
     Pydantic schemas         CurrentUser dependency (JWT)
       (validation)
```

## Tech stack

| Area | Technology |
|---|---|
| Backend | Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic |
| Auth | OAuth2 password flow, JWT (PyJWT), Argon2 (pwdlib) |
| Database | PostgreSQL in production, SQLite for local development |
| Frontend | Angular 22 (standalone, zoneless, signals), reactive forms, RxJS |
| Testing | pytest (SQLite + PostgreSQL), Vitest for Angular |
| Quality | ruff (lint), mypy (types), test coverage |
| DevOps | Docker (multi-stage), docker compose, GitHub Actions, Render, Neon |

## Run it locally

**Backend** (terminal 1):
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head          # create the database tables
python -m app.seed            # optional demo user + data
uvicorn app.main:app --reload # http://127.0.0.1:8000/docs
```

**Frontend** (terminal 2):
```bash
cd frontend
npm install
npx ng serve                  # http://localhost:4200
```

**Or everything with Docker** (app + PostgreSQL):
```bash
docker compose up --build     # http://localhost:8000
```

## Tests

```bash
cd backend && pytest --cov=app && ruff check . && mypy app
cd frontend && npx ng test --watch=false
```

GitHub Actions runs on every push:

| Job | What it checks |
|---|---|
| backend | ruff, mypy, tests on SQLite **and** PostgreSQL, migrations up/down + `alembic check` |
| frontend | production build + unit tests |
| docker | builds the image, starts app + PostgreSQL with docker compose, tests register → login → add expense → summary |

## API

| Method | Endpoint | Auth |
|---|---|---|
| POST | `/api/auth/register` | – |
| POST | `/api/auth/login` | – |
| GET | `/api/auth/me` | ✔ |
| GET / POST | `/api/expenses?month=&category=` | ✔ |
| GET / PUT / DELETE | `/api/expenses/{id}` | ✔ |
| GET / PUT | `/api/budget` | ✔ |
| GET | `/api/summary?month=` | ✔ |
| GET | `/api/categories`, `/api/health` | – |

## Project structure

```
backend/
  app/
    routers/      HTTP endpoints
    services/     business logic
    models.py     database tables
    schemas.py    request/response validation
    security.py   password hashing + JWT
    dependencies.py  DbSession, CurrentUser
  alembic/        database migrations
  tests/
frontend/
  src/app/
    core/         services, interceptor, guards, models
    pages/        login, register, dashboard
    components/   expense-form
Dockerfile          builds Angular, then runs FastAPI serving both
docker-compose.yml  app + PostgreSQL
```

## Design decisions

- **Layered backend** (routers → services → models): business logic is testable without HTTP.
- **SQL aggregation** for reports (`GROUP BY`, `SUM`), written to work on SQLite and PostgreSQL.
- **Alembic migrations**, checked in CI so a model change without a migration fails the build.
- **Data is scoped by user** in every query; another user's expense returns 404, not 403.
- **One container** serves Angular and the API: one URL, no CORS in production.
- The JWT is kept in `sessionStorage` for simplicity; an httpOnly cookie with refresh tokens would be the next step for stronger security.

## History

- **v1.0** – Python terminal app + FastAPI dashboard ([release](https://github.com/1999Anjali1/expense-tracker/releases/tag/v1.0))
- **v2.0** – full rebuild: layered FastAPI, PostgreSQL, Alembic, JWT auth, Angular 22, Docker, CI/CD
