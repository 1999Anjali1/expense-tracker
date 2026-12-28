# Smart Expense Tracker

![Tests](https://github.com/1999Anjali1/expense-tracker/actions/workflows/tests.yml/badge.svg)

**Live demo:** https://expense-tracker-nksc.onrender.com  (log in with `demo@example.com` / `demo12345`; a second login, `partner@example.com` / `demo12345`, shares the "Demo home" household)
*Free server: the first visit after a quiet period can take about a minute to wake up.*

A full-stack expense tracker: users register, log in, record expenses, set a monthly budget
and see where their money goes. Built with a **FastAPI** backend, an **Angular 22** frontend
and **PostgreSQL**, with automated tests and CI/CD.

## Features

- Register and log in: short-lived JWT access token + rotating refresh token in an httpOnly cookie, Argon2 password hashing
- See where you're logged in, log out one device, or **log out everywhere**
- Each user sees only their own data
- Expenses page with search, filters, sorting and pagination
- Dashboard with income, spending and savings, a category chart and a 12-month trend
- Income tracking and savings rate
- Your own categories (name, emoji icon, colour) next to the 6 built-in ones: rename, hide or delete
- Dark mode: light, dark, or follow the device
- Arabic (العربية) with a right-to-left layout, switched with one button and remembered per device
- Bank SMS from banks worldwide: payments become expenses and money received becomes income, on
  iPhone and Android. One general reader (not one pattern per bank) understands every currency
  code and sign (₹ $ € £ ₦ Ksh RM Rp R$ ر.س…), number styles (1,234.56 · 1.234,56 · 1,23,456),
  and wording in English, Arabic, French, Spanish, Portuguese, Indonesian, Turkish and German;
  tested with 47 real-format SMS from 28 countries (CBQ, QNB, Emirates NBD, Al Rajhi, HDFC, SBI,
  ICICI UPI, M-Pesa, GTBank, Chase, Barclays, Maybank, Brazilian and Mexican banks…)
- Every world currency (ISO 4217) as your own currency or for expenses paid abroad
- Installable app (PWA) that works offline: saved data opens without network, and expenses added
  offline are sent by themselves when the network is back
- Full backup: download all your data as one JSON file, and restore it
- Loan and debt planner: debt-free date, avalanche vs snowball, interest saved by paying extra
- Expenses paid in another currency (INR, USD, EUR...) converted at that day's rate
- Calendar: what was spent and received on each day, and the bills still to come
- Subscription finder: spots payments that come back every month and makes them recurring
- Scan a receipt: the shop, total and date are read (OCR) and filled in for you
- Receipt photos and PDFs on expenses (shrunk, location data removed, 25 MB per user)
- Split one receipt across categories (Lulu 500 = Food 300 + Shopping 150 + Health 50)
- Tags across categories (`#trip-india`, `#work`): click one to filter, see the total per tag, rename/merge or remove
- Monthly budget overall **and per category**, with progress bars and warnings
- Recurring expenses (rent, subscriptions) added automatically by a background job
- Reports: year overview, month vs previous month, CSV export
- Settings: currency, change password, delete account
- Savings goals with progress and "save X a month to reach it on time"
- Bank statement import (CSV): guesses the columns, learns categories from your past expenses, skips duplicates
- Forgot password by email, and optional bill reminder emails
- Accounts (cash, bank, credit card, savings) with live balances, transfers and net worth
- Shared household: invite a partner or flatmates, split costs, see who owes whom and settle up (owner and member roles)
- Monitoring: a request ID on every request and log line, JSON logs, friendly 500 errors with
  a reference, optional Sentry error alerts, and a readiness check that tests the database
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
| Frontend | Angular 22 (standalone, zoneless, signals), reactive forms, RxJS, Tailwind CSS 4, Lucide icons |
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
| frontend | every text has Arabic (`npm run check:translations`), production build + unit tests |
| docker | builds the image, starts app + PostgreSQL with docker compose, tests register → login → add expense → summary |

## API

The main endpoints are listed in [docs/API.md](docs/API.md). The running app serves interactive documentation at `/docs`.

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
- **Data is scoped by user** in every query; another user's expense returns 404, not 403.
- **Short-lived access tokens in memory**, with rotating refresh tokens in an httpOnly cookie.
- **Migrations checked in CI**, so a model change without a migration fails the build.
- **One container** serves Angular and the API: one URL, no CORS in production.

The reasoning behind every feature, from login security to bank SMS and offline mode, is in
[docs/DESIGN.md](docs/DESIGN.md).

## History

- **v1.0** – Python terminal app + FastAPI dashboard ([release](https://github.com/1999Anjali1/expense-tracker/releases/tag/v1.0))
- **v2.0** – full rebuild: layered FastAPI, PostgreSQL, Alembic, JWT auth, Angular 22, Docker, CI/CD
- **After v2.0** – eight features: Expenses page, charts, income, budgets per category,
  recurring expenses, reports, settings, and refresh tokens with "log out everywhere"
