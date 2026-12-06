"""Smart Expense Tracker - command-line app.

Run:          python main.py
Demo data:    python main.py --demo
Run tests:    pytest -v
"""
import argparse
import logging
from datetime import date, datetime, timedelta

from exceptions import TrackerError
from models import Category
from storage import export_csv, load, save
from tracker import ExpenseTracker
from utils import format_currency

LINE = "-" * 64


# ---------------- input helpers (keep asking until the input is valid) ----------------
def ask_float(prompt: str) -> float:
    while True:
        try:
            value = float(input(prompt))
            if value > 0:
                return value
            print("Please enter a number greater than 0.")
        except ValueError:
            print("That is not a valid number. Try again.")


def ask_int(prompt: str) -> int:
    while True:
        text = input(prompt)
        if text.isdigit():
            return int(text)
        print("Please enter a whole number.")


def ask_category(allow_all: bool = False) -> Category | None:
    categories = list(Category)
    if allow_all:
        print("  0. All categories")
    for number, cat in enumerate(categories, start=1):
        print(f"  {number}. {cat.value}")
    while True:
        choice = input("Choose a number: ")
        if allow_all and choice == "0":
            return None
        if choice.isdigit() and 1 <= int(choice) <= len(categories):
            return categories[int(choice) - 1]
        print("Invalid choice.")


def ask_date(default: date | None = None) -> date:
    default = default or date.today()
    text = input(f"Date (YYYY-MM-DD, press Enter for {default}): ").strip()
    if not text:
        return default
    try:
        return date.fromisoformat(text)
    except ValueError:
        print(f"Invalid date - using {default}.")
        return default


def ask_month() -> str:
    current = date.today().strftime("%Y-%m")
    while True:
        text = input(f"Month (YYYY-MM, press Enter for {current}): ").strip()
        if not text:
            return current
        try:
            return datetime.strptime(text, "%Y-%m").strftime("%Y-%m")
        except ValueError:
            print("Please use the format YYYY-MM, for example 2026-11.")


# ---------------- output helpers ----------------
def print_table(expenses) -> None:
    expenses = list(expenses)
    if not expenses:
        print("No expenses found.")
        return
    print(f"{'ID':<4}{'Date':<12}{'Category':<11}{'Amount':>15}   Description")
    print(LINE)
    for e in expenses:
        print(f"{e.id:<4}{e.spent_on.isoformat():<12}{e.category.value:<11}"
              f"{format_currency(e.amount):>15}   {e.description}")
    print(LINE)
    print(f"{'TOTAL':<27}{format_currency(ExpenseTracker.total(expenses)):>15}")


# ---------------- menu actions (each one receives the tracker) ----------------
def add_expense(tracker: ExpenseTracker) -> None:
    amount = ask_float("Amount: ")
    category = ask_category()
    description = input("Description: ")
    expense = tracker.add(amount, category, description, ask_date())
    print(f"Added expense #{expense.id}.")
    warn_if_over_budget(tracker, expense.spent_on.strftime("%Y-%m"))


def list_expenses(tracker: ExpenseTracker) -> None:
    print_table(tracker.filter())


def filter_expenses(tracker: ExpenseTracker) -> None:
    category = ask_category(allow_all=True)
    print_table(tracker.filter(category=category, month=ask_month()))


def monthly_summary(tracker: ExpenseTracker) -> None:
    month = ask_month()
    totals = tracker.by_category(month)
    if not totals:
        print("No expenses for that month.")
        return
    grand_total = sum(totals.values())
    print(f"\nSpending by category for {month}")
    print(LINE)
    for category, amount in totals.items():
        percent = amount / grand_total * 100
        bar = "#" * round(percent / 4)
        print(f"{category.value:<11}{format_currency(amount):>15}  {percent:5.1f}%  {bar}")
    print(LINE)
    print(f"{'TOTAL':<11}{format_currency(grand_total):>15}")
    print("\nTop 3 expenses (all time):")
    for e in tracker.top_expenses(3):
        print(f"  {format_currency(e.amount):>15}  {e.description}")
    print("\nMonth-by-month:")
    for m, amount in tracker.monthly_totals().items():
        print(f"  {m}: {format_currency(amount)}")


def budget_report(tracker: ExpenseTracker) -> None:
    status = tracker.budget_status(ask_month())
    if status["status"] == "NO BUDGET SET":
        print("No budget set yet - use option 8.")
        return
    print(f"Budget:    {format_currency(status['budget'])}")
    print(f"Spent:     {format_currency(status['spent'])} ({status['percent']}%)")
    print(f"Remaining: {format_currency(status['remaining'])}")
    print(f"Status:    {status['status']}")


def warn_if_over_budget(tracker: ExpenseTracker, month: str) -> None:
    status = tracker.budget_status(month)
    if status["status"] in ("WARNING", "OVER BUDGET"):
        print(f"!! {status['status']}: {status['percent']}% of this month's budget used.")


def delete_expense(tracker: ExpenseTracker) -> None:
    removed = tracker.remove(ask_int("ID to delete: "))
    print(f"Deleted: {removed.description}")


def edit_expense(tracker: ExpenseTracker) -> None:
    expense = tracker.get(ask_int("ID to edit: "))
    print(f"Editing #{expense.id}: {expense.description} - {format_currency(expense.amount)}, "
          f"{expense.category.value}, {expense.spent_on}")
    print("Enter the new values:")
    amount = ask_float("Amount: ")
    category = ask_category()
    description = input("Description: ")
    updated = tracker.update(expense.id, amount, category, description, ask_date(expense.spent_on))
    print(f"Updated expense #{updated.id}.")


def search_expenses(tracker: ExpenseTracker) -> None:
    print_table(tracker.search(input("Search word: ")))


def set_budget(tracker: ExpenseTracker) -> None:
    tracker.monthly_budget = ask_float("Monthly budget: ")
    print(f"Budget set to {format_currency(tracker.monthly_budget)}.")


def export_expenses(tracker: ExpenseTracker) -> None:
    count = export_csv(tracker.filter(), "expenses.csv")
    print(f"Exported {count} expenses to expenses.csv (opens in Excel).")


# Functions are objects in Python, so we can store them in a dictionary.
MENU = {
    "1": ("Add expense", add_expense),
    "2": ("List all expenses", list_expenses),
    "3": ("Filter by category / month", filter_expenses),
    "4": ("Monthly summary report", monthly_summary),
    "5": ("Budget status", budget_report),
    "6": ("Delete expense", delete_expense),
    "7": ("Search by description", search_expenses),
    "8": ("Set monthly budget", set_budget),
    "9": ("Export to CSV", export_expenses),
    "10": ("Edit expense", edit_expense),
}


def load_demo_data(tracker: ExpenseTracker) -> None:
    """Sample data for this month and last month, so the reports have something to show."""
    today = date.today()
    last_month = today.replace(day=1) - timedelta(days=1)
    samples = [
        (1200, Category.BILLS, "Apartment electricity & water", 2),
        (85.5, Category.FOOD, "Lulu groceries", 3),
        (45, Category.TRANSPORT, "Karwa taxi", 5),
        (320, Category.SHOPPING, "Winter clothes", 8),
        (150, Category.HEALTH, "Pharmacy", 10),
        (60.75, Category.FOOD, "Dinner with friends", 12),
        (200, Category.BILLS, "Mobile and internet", 15),
    ]
    for amount, category, text, day in samples:
        tracker.add(amount, category, text, last_month.replace(day=day))
        tracker.add(amount * 1.1, category, text, today.replace(day=min(day, today.day)))
    tracker.monthly_budget = 2500


def main() -> None:
    parser = argparse.ArgumentParser(description="Smart Expense Tracker")
    parser.add_argument("--file", default="expenses.db", help="database file to use")
    parser.add_argument("--demo", action="store_true", help="start with sample data")
    args = parser.parse_args()

    logging.basicConfig(filename="tracker.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    try:
        tracker = load(args.file)
    except TrackerError as e:
        print(f"Error: {e}")
        return
    if args.demo and len(tracker) == 0:
        load_demo_data(tracker)
        print("Loaded demo data.")

    while True:
        print(f"\n===== SMART EXPENSE TRACKER ({len(tracker)} expenses) =====")
        for key, (label, _) in MENU.items():
            print(f" {key}. {label}")
        print(" 0. Save and exit")
        choice = input("Select: ").strip()

        if choice == "0":
            save(tracker, args.file)
            print("Saved. Goodbye!")
            break
        action = MENU.get(choice)
        if action is None:
            print("Unknown option.")
            continue
        try:
            action[1](tracker)
        except TrackerError as e:          # our own errors -> friendly message
            print(f"Error: {e}")


if __name__ == "__main__":
    main()
