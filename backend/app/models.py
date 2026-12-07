"""Database tables (SQLAlchemy ORM models)."""
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Date, DateTime, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Category(StrEnum):
    FOOD = "Food"
    TRANSPORT = "Transport"
    BILLS = "Bills"
    SHOPPING = "Shopping"
    HEALTH = "Health"
    OTHER = "Other"


class Expense(Base):
    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(primary_key=True)
    amount: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))
    category: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(String(100))
    spent_on: Mapped[date] = mapped_column(Date, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Budget(Base):
    """The monthly budget. For now there is one row; in Phase 3 each user gets their own."""
    __tablename__ = "budgets"

    id: Mapped[int] = mapped_column(primary_key=True)
    monthly_amount: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))
