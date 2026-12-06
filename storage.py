"""Saving and loading data in a SQLite database (using SQLAlchemy) and exporting to CSV."""

import csv
import logging
from datetime import date
from pathlib import Path

from sqlalchemy import Date, Float, Integer, String, create_engine, delete, select
from sqlalchemy.exc import DatabaseError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from exceptions import StorageError
from models import Category, Expense
from tracker import ExpenseTracker

logger = logging.getLogger("tracker")
CSV_FIELDS = ["id", "spent_on", "category", "amount", "description"]


# ---------- Database tables (SQLAlchemy ORM models) ----------
class Base(DeclarativeBase):
    pass


class ExpenseRow(Base):
    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    amount: Mapped[float] = mapped_column(Float)
    category: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(String(200))
    spent_on: Mapped[date] = mapped_column(Date)


class SettingRow(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str] = mapped_column(String(200))


def get_engine(path: str):
    """Connect to the SQLite database file (it is created if it does not exist)."""
    return create_engine(f"sqlite:///{path}")


# ---------- Save and load ----------
def save(tracker: ExpenseTracker, path: str) -> None:
    engine = get_engine(path)
    Base.metadata.create_all(engine)  # create the tables the first time
    with Session(engine) as session, session.begin():  # one transaction: all or nothing
        session.execute(delete(ExpenseRow))
        session.add_all(
            [
                ExpenseRow(
                    id=e.id,
                    amount=e.amount,
                    category=e.category.value,
                    description=e.description,
                    spent_on=e.spent_on,
                )
                for e in tracker
            ]
        )
        session.merge(
            SettingRow(key="monthly_budget", value=str(tracker.monthly_budget))
        )
    engine.dispose()
    logger.info("Saved %d expenses to %s", len(tracker), path)


def load(path: str) -> ExpenseTracker:
    if not Path(path).exists():
        logger.info("No database yet - starting empty")
        return ExpenseTracker()

    engine = get_engine(path)
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            rows = session.scalars(select(ExpenseRow).order_by(ExpenseRow.id)).all()
            budget_row = session.get(SettingRow, "monthly_budget")
    except DatabaseError as e:
        raise StorageError(f"Database file {path} is damaged: {e}") from e
    finally:
        engine.dispose()

    expenses = [
        Expense(
            id=r.id,
            amount=r.amount,
            category=Category(r.category),
            description=r.description,
            spent_on=r.spent_on,
        )
        for r in rows
    ]
    budget = float(budget_row.value) if budget_row else 0.0
    return ExpenseTracker(budget, expenses)


def export_csv(expenses: list[Expense], path: str) -> int:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for e in expenses:
            writer.writerow(e.to_dict())
    return len(expenses)
