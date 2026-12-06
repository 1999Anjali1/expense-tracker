# Smart Expense Tracker (Python)

![Tests](https://github.com/1999Anjali1/expense-tracker/actions/workflows/tests.yml/badge.svg)

**Live demo:** https://expense-tracker-nksc.onrender.com (free server: the first visit after a while takes about a minute to wake up, and demo data resets on restart)

A command-line app to record daily expenses, see spending by category and month,
and get warnings when the monthly budget is nearly used up.
The core logic is pure Python; data is stored in a **SQLite database using SQLAlchemy**.

## Features
- Add, list, search, **edit** and delete expenses (full CRUD, with input validation)
- Filter by category and month
- Monthly summary with percentage bar chart, top expenses, month-by-month totals
- Monthly budget with OK / WARNING (80%) / OVER BUDGET status
- Data saved in a SQLite database with SQLAlchemy (ORM); export to CSV for Excel
- Every action logged to `tracker.log`
- Web dashboard in the browser (FastAPI + HTML/JavaScript)
- Docker image, built and checked automatically in GitHub Actions
- 26 automated tests with pytest, run automatically on every push with GitHub Actions

## Run in the browser (web dashboard)
```bash
pip3 install -r requirements.txt
python3 -m uvicorn web:app --reload
```
Open http://127.0.0.1:8000 (dashboard) or http://127.0.0.1:8000/docs (API docs).
The web version reuses the same `tracker.py`, `models.py` and `storage.py` - only the interface is new.

## API endpoints
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/expenses?category=&month=` | List expenses (optional filters) |
| POST | `/api/expenses` | Add an expense |
| PUT | `/api/expenses/{id}` | Edit an expense |
| DELETE | `/api/expenses/{id}` | Delete an expense |
| GET | `/api/summary?month=` | Totals by category and month, top 3, budget status |
| PUT | `/api/budget` | Set the monthly budget |
| GET | `/api/categories` | List of categories |

## Run with Docker
```bash
docker build -t expense-tracker .
docker run -p 8000:8000 -v expense-data:/data expense-tracker
```
Open http://localhost:8000. The `-v expense-data:/data` part keeps the database
in a Docker volume, so the data is not lost when the container is removed.

## Run in the terminal
```bash
python3 main.py --demo     # start with sample data (best for a demo)
python3 main.py            # start with your own data
pytest -v                  # run tests (pip3 install pytest first)
```

## Project structure
| File | Responsibility |
|------|----------------|
| `main.py` | Terminal user interface: menu, input and output |
| `web.py` | Web API (FastAPI) using the same logic |
| `index.html` | Browser dashboard that calls the API |
| `tracker.py` | Business logic (filters, totals, budget) |
| `models.py` | `Expense` dataclass and `Category` enum with validation |
| `storage.py` | Save/load with SQLite + SQLAlchemy, export CSV |
| `exceptions.py` | Custom exception classes |
| `utils.py` | Logging decorator, currency formatting |
| `test_tracker.py` | Unit tests for the logic |
| `test_web.py` | Tests for the web API |
| `Dockerfile` | Instructions to build the Docker image |

## Python concepts used
OOP, dataclasses, enums, type hints, list/dict comprehensions, lambda + sorted,
generators, decorators, custom exceptions, context managers (`with`),
SQLAlchemy ORM + SQLite, CSV file handling, `collections.defaultdict`, `datetime`, `argparse`, `logging`, pytest fixtures and parametrize.

## Ideas for next version
- Rebuild the dashboard in Angular
- Charts with matplotlib, recurring expenses, multiple users
