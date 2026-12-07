"""API data shapes (Pydantic schemas): what the API accepts and returns."""
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import Category


class ExpenseBase(BaseModel):
    amount: float = Field(gt=0, le=1_000_000)
    category: Category
    description: str = Field(min_length=1, max_length=100)
    spent_on: date

    @field_validator("amount")
    @classmethod
    def round_amount(cls, value: float) -> float:
        return round(value, 2)

    @field_validator("description")
    @classmethod
    def description_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Description cannot be empty")
        return value


class ExpenseCreate(ExpenseBase):
    """Data needed to create an expense. The date is optional (default: today)."""
    spent_on: date = Field(default_factory=date.today)


class ExpenseUpdate(ExpenseBase):
    """Data needed to update an expense (PUT sends all fields)."""


class ExpenseRead(ExpenseBase):
    """What the API returns for an expense."""
    model_config = ConfigDict(from_attributes=True)   # allows building it from a database object

    id: int
