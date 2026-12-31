"""Full backup: all of a user's data as one JSON file, and restoring it.

Export: everything (expenses with tags, income, accounts and transfers, categories, budgets,
recurring expenses, goals with their contributions, loans), with the ids that link them.
Not included: the password and other login data, receipt photos (too big for a JSON file)
and the shared household (it belongs to more than one person).

Restore REPLACES the user's data with the file, in ONE transaction: the file is checked first
(same rules as typing it in the app), and if anything fails, nothing is changed.
Ids in the file are only labels: new rows get new ids, and the links are re-made with them.
"""
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import (
    Account,
    Budget,
    CategoryBudget,
    CustomCategory,
    DismissedSuggestion,
    Expense,
    GoalContribution,
    Income,
    Loan,
    Receipt,
    RecurringExpense,
    SavingsGoal,
    SmsMessage,
    Transfer,
    User,
)
from app.schemas import BackupFile, RestoreResult
from app.services import tag_service

# Rows that belong to the user's own data (not the login, not the household)
# The received bank SMS point to the old expenses: they go too (they are not in backups).
# The phone link and the learned shop categories stay.
DATA_TABLES = (SmsMessage, Receipt, Expense, Income, Budget, CategoryBudget, RecurringExpense,
               GoalContribution, SavingsGoal, Transfer, Account, CustomCategory,
               DismissedSuggestion, Loan)


def _rows(db: Session, table, user_id: int, order) -> list:
    return list(db.scalars(select(table).where(table.user_id == user_id).order_by(order)))


def export(db: Session, user: User) -> dict:
    uid = user.id
    budget = db.scalar(select(Budget).where(Budget.user_id == uid))
    goals = []
    for goal in _rows(db, SavingsGoal, uid, SavingsGoal.id):
        contributions = db.scalars(select(GoalContribution).where(
            GoalContribution.goal_id == goal.id).order_by(GoalContribution.id))
        goals.append({
            "name": goal.name, "target_amount": goal.target_amount,
            "target_date": goal.target_date,
            "contributions": [{"amount": c.amount, "made_on": c.made_on} for c in contributions],
        })
    data = {
        "format": "smart-expense-tracker-backup",
        "version": 1,
        "exported_at": datetime.now(UTC),
        "currency": user.currency,
        "categories": [{"name": c.name, "color": c.color, "icon": c.icon, "hidden": c.hidden}
                       for c in _rows(db, CustomCategory, uid, CustomCategory.id)],
        "accounts": [{"id": a.id, "name": a.name, "kind": a.kind,
                      "opening_balance": a.opening_balance}
                     for a in _rows(db, Account, uid, Account.id)],
        "transfers": [{"from_account_id": t.from_account_id, "to_account_id": t.to_account_id,
                       "amount": t.amount, "made_on": t.made_on, "note": t.note}
                      for t in _rows(db, Transfer, uid, Transfer.id)],
        "expenses": [{"amount": e.amount, "category": e.category, "description": e.description,
                      "spent_on": e.spent_on, "account_id": e.account_id, "tags": e.tags,
                      "split_id": e.split_id, "original_amount": e.original_amount,
                      "original_currency": e.original_currency, "exchange_rate": e.exchange_rate}
                     for e in _rows(db, Expense, uid, Expense.id)],
        "income": [{"amount": i.amount, "source": i.source, "description": i.description,
                    "received_on": i.received_on, "account_id": i.account_id}
                   for i in _rows(db, Income, uid, Income.id)],
        "recurring": [{"amount": r.amount, "category": r.category, "description": r.description,
                       "day_of_month": r.day_of_month, "next_due": r.next_due,
                       "active": r.active, "account_id": r.account_id}
                      for r in _rows(db, RecurringExpense, uid, RecurringExpense.id)],
        "monthly_budget": budget.monthly_amount if budget else None,
        "monthly_budget_carry_from": budget.carry_from if budget else None,
        "monthly_budget_carry_base": budget.carry_base if budget else 0,
        "category_budgets": [{"category": b.category, "monthly_amount": b.monthly_amount,
                              "carry_from": b.carry_from, "carry_base": b.carry_base}
                             for b in _rows(db, CategoryBudget, uid, CategoryBudget.id)],
        "goals": goals,
        "loans": [{"name": loan.name, "balance": loan.balance, "annual_rate": loan.annual_rate,
                   "monthly_payment": loan.monthly_payment}
                  for loan in _rows(db, Loan, uid, Loan.id)],
        "dismissed_suggestions": list(db.scalars(select(DismissedSuggestion.key).where(
            DismissedSuggestion.user_id == uid).order_by(DismissedSuggestion.id))),
    }
    # Check our own output with the same rules a restore uses
    return BackupFile.model_validate(data).model_dump(mode="json")


def restore(db: Session, user: User, backup: BackupFile) -> RestoreResult:
    uid = user.id
    receipts = db.scalar(select(func.count()).select_from(Receipt)
                         .where(Receipt.user_id == uid)) or 0
    try:
        # 1. Remove the current data (tag links first: they point to expenses)
        tag_service.delete_all_for_user(db, uid)
        for table in DATA_TABLES:
            db.execute(delete(table).where(table.user_id == uid))
        db.flush()

        # 2. Add the file's data; old ids -> new ids for the links
        user.currency = backup.currency
        for cat in backup.categories:
            db.add(CustomCategory(user_id=uid, name=cat.name, color=cat.color.lower(),
                                  icon=cat.icon, hidden=cat.hidden))
        new_account: dict[int, int] = {}
        for a in backup.accounts:
            row = Account(user_id=uid, name=a.name, kind=a.kind,
                          opening_balance=a.opening_balance)
            db.add(row)
            db.flush()
            new_account[a.id] = row.id

        def account_id(old: int | None) -> int | None:
            return new_account[old] if old is not None else None

        for t in backup.transfers:
            db.add(Transfer(user_id=uid, from_account_id=new_account[t.from_account_id],
                            to_account_id=new_account[t.to_account_id], amount=t.amount,
                            made_on=t.made_on, note=t.note))
        for e in backup.expenses:
            db.add(Expense(user_id=uid, amount=e.amount, category=e.category,
                           description=e.description, spent_on=e.spent_on,
                           account_id=account_id(e.account_id), split_id=e.split_id,
                           original_amount=e.original_amount,
                           original_currency=e.original_currency,
                           exchange_rate=e.exchange_rate,
                           tag_list=tag_service.get_or_create(db, uid, e.tags)))
            db.flush()          # new tags exist before the next expense looks for them
        for i in backup.income:
            db.add(Income(user_id=uid, amount=i.amount, source=i.source,
                          description=i.description, received_on=i.received_on,
                          account_id=account_id(i.account_id)))
        for r in backup.recurring:
            db.add(RecurringExpense(user_id=uid, amount=r.amount, category=r.category,
                                    description=r.description, day_of_month=r.day_of_month,
                                    next_due=r.next_due, active=r.active,
                                    account_id=account_id(r.account_id)))
        if backup.monthly_budget is not None:
            db.add(Budget(user_id=uid, monthly_amount=backup.monthly_budget,
                          carry_from=backup.monthly_budget_carry_from,
                          carry_base=backup.monthly_budget_carry_base))
        for b in backup.category_budgets:
            db.add(CategoryBudget(user_id=uid, category=b.category,
                                  monthly_amount=b.monthly_amount,
                                  carry_from=b.carry_from, carry_base=b.carry_base))
        for g in backup.goals:
            goal = SavingsGoal(user_id=uid, name=g.name, target_amount=g.target_amount,
                               target_date=g.target_date)
            db.add(goal)
            db.flush()
            for money in g.contributions:
                db.add(GoalContribution(user_id=uid, goal_id=goal.id, amount=money.amount,
                                        made_on=money.made_on))
        for loan in backup.loans:
            db.add(Loan(user_id=uid, name=loan.name, balance=loan.balance,
                        annual_rate=loan.annual_rate, monthly_payment=loan.monthly_payment))
        for key in dict.fromkeys(backup.dismissed_suggestions):
            db.add(DismissedSuggestion(user_id=uid, key=key[:16]))
        db.commit()
    except Exception:
        db.rollback()            # all or nothing: the old data is still there
        raise
    return RestoreResult(expenses=len(backup.expenses), income=len(backup.income),
                         accounts=len(backup.accounts), goals=len(backup.goals),
                         loans=len(backup.loans), receipts_removed=receipts)
