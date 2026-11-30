"""Data models - like TypeScript interfaces, but with validation built in."""
from dataclasses import dataclass, field
from datetime import date
from enum import Enum

from exceptions import InvalidExpenseError


class Category(str, Enum):
    FOOD = "Food"
    TRANSPORT = "Transport"
    BILLS = "Bills"
    SHOPPING = "Shopping"
    HEALTH = "Health"
    OTHER = "Other"


@dataclass
class Expense:
    amount: float
    category: Category
    description: str
    spent_on: date = field(default_factory=date.today)
    id: int = 0

    def __post_init__(self):
        """Runs automatically after __init__ - used here for validation."""
        if self.amount <= 0:
            raise InvalidExpenseError("Amount must be greater than zero")
        if not self.description.strip():
            raise InvalidExpenseError("Description cannot be empty")
        self.amount = round(float(self.amount), 2)
        self.description = self.description.strip()

    def to_dict(self) -> dict:
        """Convert to a plain dict so it can be saved as JSON."""
        return {
            "id": self.id,
            "amount": self.amount,
            "category": self.category.value,
            "description": self.description,
            "spent_on": self.spent_on.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Expense":
        """Alternative constructor: build an Expense from saved JSON data."""
        return cls(
            id=data["id"],
            amount=data["amount"],
            category=Category(data["category"]),
            description=data["description"],
            spent_on=date.fromisoformat(data["spent_on"]),
        )
