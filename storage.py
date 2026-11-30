"""Saving and loading data (JSON) and exporting to CSV."""
import csv
import json
import logging
from pathlib import Path

from exceptions import StorageError
from models import Expense
from tracker import ExpenseTracker

logger = logging.getLogger("tracker")
CSV_FIELDS = ["id", "spent_on", "category", "amount", "description"]


def save(tracker: ExpenseTracker, path: str) -> None:
    data = {
        "monthly_budget": tracker.monthly_budget,
        "expenses": [e.to_dict() for e in tracker],
    }
    Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")
    logger.info("Saved %d expenses to %s", len(tracker), path)


def load(path: str) -> ExpenseTracker:
    try:
        with open(path, encoding="utf-8") as f:      # file closes automatically
            data = json.load(f)
    except FileNotFoundError:
        logger.info("No data file yet - starting empty")
        return ExpenseTracker()
    except json.JSONDecodeError as e:
        raise StorageError(f"Data file {path} is corrupted: {e}") from e

    expenses = [Expense.from_dict(item) for item in data.get("expenses", [])]
    return ExpenseTracker(data.get("monthly_budget", 0.0), expenses)


def export_csv(expenses: list[Expense], path: str) -> int:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for e in expenses:
            writer.writerow(e.to_dict())
    return len(expenses)
