# API

The running app also serves interactive documentation at `/docs`.

| Method | Endpoint | Auth |
|---|---|---|
| POST | `/api/auth/register` | – |
| POST | `/api/auth/login` | – |
| GET | `/api/auth/me` | ✔ |
| GET / POST | `/api/expenses?month=&category=` | ✔ |
| GET / PUT / DELETE | `/api/expenses/{id}` | ✔ |
| GET / PUT | `/api/budget` | ✔ |
| GET | `/api/summary?month=` | ✔ |
| PUT / GET / DELETE | `/api/expenses/{id}/receipt` | ✔ |
| GET | `/api/backup` (download) | ✔ |
| POST | `/api/backup/restore` (file + password) | ✔ |
| GET / POST | `/api/loans` | ✔ |
| PUT / DELETE | `/api/loans/{id}` | ✔ |
| GET | `/api/loans/plan?extra=500` | ✔ |
| GET | `/api/rates?base=INR&day=` | ✔ |
| GET | `/api/reports/calendar?month=` | ✔ |
| GET | `/api/recurring/suggestions` | ✔ |
| POST | `/api/recurring/suggestions/{key}/accept` or `/dismiss` | ✔ |
| POST | `/api/receipts/read` | ✔ |
| GET | `/api/receipts/usage` | ✔ |
| POST | `/api/expenses/splits` | ✔ |
| GET / PUT / DELETE | `/api/expenses/splits/{split_id}` | ✔ |
| GET | `/api/tags?date_from=&date_to=` | ✔ |
| PUT / DELETE | `/api/tags/{name}` | ✔ |
| GET / POST | `/api/categories/mine` | ✔ |
| PUT / DELETE | `/api/categories/mine/{id}?move_to=` | ✔ |
| GET | `/api/categories`, `/api/health`, `/api/health/ready` | – |
