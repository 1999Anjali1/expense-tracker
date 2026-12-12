"""Creates the FastAPI application and connects all the parts.

The database tables are created and changed by Alembic migrations:
    alembic upgrade head
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.frontend import STATIC_DIR, SinglePageApp
from app.routers import auth, budget, category_budgets, expenses, income, summary

app = FastAPI(title=settings.app_name, version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(expenses.router)
app.include_router(income.router)
app.include_router(budget.router)
app.include_router(category_budgets.router)
app.include_router(summary.router)


@app.get("/api/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


# In production the Angular app is served from here too (mounted last, after the API)
if STATIC_DIR.is_dir():
    app.mount("/", SinglePageApp(directory=STATIC_DIR, html=True), name="frontend")
