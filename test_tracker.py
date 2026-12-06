"""Unit tests for the business logic.  Run:  pytest -v"""
from datetime import date

import pytest

from exceptions import ExpenseNotFoundError, InvalidExpenseError, StorageError
from models import Category, Expense
from storage import export_csv, load, save
from tracker import ExpenseTracker


@pytest.fixture
def tracker():
    """A fresh tracker with 3 expenses for every test (like beforeEach)."""
    t = ExpenseTracker(monthly_budget=1000)
    t.add(500, Category.BILLS, "Rent share", date(2026, 11, 1))
    t.add(120.5, Category.FOOD, "Groceries", date(2026, 11, 5))
    t.add(80, Category.FOOD, "Restaurant", date(2026, 10, 20))
    return t


def test_add_assigns_increasing_ids(tracker):
    new = tracker.add(10, Category.OTHER, "Coffee")
    assert new.id == 4
    assert len(tracker) == 4


@pytest.mark.parametrize("amount, description", [(0, "x"), (-5, "x"), (10, "   ")])
def test_invalid_expense_is_rejected(amount, description):
    with pytest.raises(InvalidExpenseError):
        Expense(amount, Category.FOOD, description)


def test_remove_and_not_found(tracker):
    tracker.remove(1)
    with pytest.raises(ExpenseNotFoundError):
        tracker.get(1)


def test_update_changes_details_and_keeps_id(tracker):
    updated = tracker.update(2, 150, Category.FOOD, "Big groceries")
    assert updated.id == 2
    assert tracker.get(2).amount == 150
    assert tracker.get(2).spent_on == date(2026, 11, 5)   # date kept when not given
    assert len(tracker) == 3


def test_update_with_invalid_data_changes_nothing(tracker):
    with pytest.raises(InvalidExpenseError):
        tracker.update(2, -10, Category.FOOD, "Groceries")
    assert tracker.get(2).amount == 120.5


def test_update_missing_expense_raises(tracker):
    with pytest.raises(ExpenseNotFoundError):
        tracker.update(99, 10, Category.FOOD, "x")


def test_filter_by_category_and_month(tracker):
    result = tracker.filter(category=Category.FOOD, month="2026-11")
    assert [e.description for e in result] == ["Groceries"]


def test_by_category_sorted_biggest_first(tracker):
    assert tracker.by_category("2026-11") == {Category.BILLS: 500, Category.FOOD: 120.5}


def test_monthly_totals(tracker):
    assert tracker.monthly_totals() == {"2026-10": 80, "2026-11": 620.5}


def test_search_is_case_insensitive(tracker):
    assert [e.id for e in tracker.search("GROC")] == [2]


@pytest.mark.parametrize("budget, expected", [(1000, "OK"), (700, "WARNING"), (500, "OVER BUDGET")])
def test_budget_status(tracker, budget, expected):
    tracker.monthly_budget = budget
    assert tracker.budget_status("2026-11")["status"] == expected


def test_save_and_load_round_trip(tracker, tmp_path):
    path = tmp_path / "data.db"
    save(tracker, path)
    loaded = load(path)
    assert loaded.monthly_budget == 1000
    assert [e.to_dict() for e in loaded] == [e.to_dict() for e in tracker]


def test_load_missing_file_gives_empty_tracker(tmp_path):
    assert len(load(tmp_path / "missing.db")) == 0


def test_load_corrupted_file_raises(tmp_path):
    path = tmp_path / "bad.db"
    path.write_text("this is not a database")
    with pytest.raises(StorageError):
        load(path)


def test_saving_twice_does_not_duplicate(tracker, tmp_path):
    path = tmp_path / "data.db"
    save(tracker, path)
    tracker.remove(1)
    save(tracker, path)
    assert [e.id for e in load(path)] == [2, 3]


def test_saving_twice_does_not_duplicate(tracker, tmp_path):
    path = tmp_path / "data.db"
    save(tracker, path)
    tracker.remove(1)
    save(tracker, path)
    assert [e.id for e in load(path)] == [2, 3]


def test_export_csv(tracker, tmp_path):
    path = tmp_path / "out.csv"
    assert export_csv(tracker.filter(), path) == 3
    assert path.read_text().splitlines()[0] == "id,spent_on,category,amount,description"
