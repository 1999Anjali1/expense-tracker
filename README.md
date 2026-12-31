# Smart Expense Tracker

[![Tests](https://github.com/1999Anjali1/expense-tracker/actions/workflows/tests.yml/badge.svg)](https://github.com/1999Anjali1/expense-tracker/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Writing down every expense is work, so most people stop after a week. This app does most of it: a bank SMS or a photo of a receipt becomes an expense, and the dashboard shows what is left for the month.

**[Open the live demo](https://expense-tracker-nksc.onrender.com)** and press **Open the demo**. The free server can take about a minute to wake up. The demo has a year of invented data and starts fresh every day.

![Dashboard](docs/screenshots/dashboard.png)

| Part | Built with |
|---|---|
| Web app | Angular 22 (signals, no Zone.js), TypeScript, Tailwind CSS 4, Chart.js |
| API | Python 3.13, FastAPI, Pydantic, SQLAlchemy 2, Alembic |
| Database | PostgreSQL. SQLite on a developer's computer |
| Tests | pytest, Vitest, Playwright |
| Delivery | Docker, GitHub Actions, Render, Neon |

## Try this in two minutes

1. On **Bank SMS**, paste `Debit Card **0286 was used for QAR 20.12 at TALABAT on 20/12/2026` and press **Read it**. It becomes a Food expense.
2. On **Recurring**, look at the two subscriptions that the app found by itself in a year of expenses.
3. On **Loans**, type 500 as extra money per month and see how much sooner the debt is gone.
4. Press **عربي**. The layout turns right to left.
5. Sign out and open the demo **As the partner**. The shared household shows the same costs from the other side.

## What it does

**Getting expenses in**
- Reads bank SMS from iPhone and Android, with wording in 8 languages. Tested with 47 real SMS formats from 28 countries
- Reads the shop, total and date from a photo of a receipt (OCR on its own server)
- Imports a bank statement (CSV), learns categories from earlier expenses and skips duplicates
- Splits one receipt over several categories, and converts foreign money at the rate of that day

**Seeing where it goes**
- What is left this month and per day, compared with an even pace
- Budgets for each category that can add unspent money to the next month, a calendar, yearly and monthly reports, tags and search

**Planning**
- Finds subscriptions, adds recurring expenses and can remind by email
- Savings goals, and a loan planner that compares two ways to pay debts off
- Accounts with live balances, and a household where two or more people split costs

**Everywhere**
- Works on a phone, installs like an app, and opens without internet. Expenses added offline are sent later
- Light and dark. Every page is also in Arabic, right to left

![Dashboard, calendar and quick add on a phone](docs/screenshots/phone.png)

## How it fits together

```mermaid
flowchart LR
    P[Phone<br/>bank SMS] -->|personal key| F
    B[Browser<br/>Angular app] -->|/api| F
    subgraph One Docker container
        F[FastAPI routers<br/>check the input and the user] --> S[Services<br/>business rules]
        S --> O[Tesseract<br/>reads receipts]
    end
    S --> D[(PostgreSQL)]
```

## Design decisions

- **Money questions are answered by plain functions.** The SMS reader and the loan planner do not touch the database, so hundreds of cases are tested in seconds.
- **Every query is limited to one user.** Another person's expense returns 404, not 403, so nobody can find out that it exists.
- **Login tokens never touch `localStorage`.** The access token lives 15 minutes in memory. The refresh token is an HttpOnly cookie that changes on every use, and an old one that comes back ends all sessions.
- **The browser is told what may run.** A Content-Security-Policy allows only the app's own code, and a test tries to inject a script.
- **No weak start.** The server refuses to start in production with the example secret key.
- **Migrations are checked.** The build fails when a table changes without a migration.

What the app saves and shares is written in plain words in the [privacy policy](https://expense-tracker-nksc.onrender.com/privacy).

The reasons behind each feature are in [docs/DESIGN.md](docs/DESIGN.md), and the endpoints are in [docs/API.md](docs/API.md). The running app also has [interactive API documentation](https://expense-tracker-nksc.onrender.com/docs).

## Run it locally

**Backend** (terminal 1):
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head          # create the database tables
python -m app.seed            # optional: demo users with a year of data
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

| Command | What it checks |
|---|---|
| `cd backend && pytest --cov=app` | Rules and API, about 680 tests, 98% of the code |
| `cd frontend && npx ng test --watch=false` | Components and services, about 145 tests |
| `bash e2e/run-local.sh` | The whole app in a real browser, 40 tests |

GitHub Actions runs all of them on each push, on SQLite **and** PostgreSQL. It also checks types and style, runs every migration up and down, and starts the finished Docker image.

## Structure

```
backend/
  app/routers/     addresses and input checks
  app/services/    business rules
  app/models.py    tables
  alembic/         migrations
  tests/
frontend/src/app/
  core/            services, login, offline queue, languages
  shared/ui/       buttons, fields, cards, dialogs (see them all at /ui)
  pages/           one folder for each screen
e2e/               browser tests
```

More screens: [expenses](docs/screenshots/expenses.png), [bank SMS](docs/screenshots/sms.png), [reports](docs/screenshots/reports.png), [calendar](docs/screenshots/calendar.png), [loans](docs/screenshots/loans.png), [Arabic](docs/screenshots/arabic.png)

## What I would do next

- A version in the Google Play Store (the privacy and account deletion pages are ready)
