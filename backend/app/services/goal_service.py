"""Savings goals: progress, and how much to save each month to reach a goal on time."""
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import GoalContribution, SavingsGoal
from app.schemas import ContributionIn, GoalCreate, GoalIn, GoalRead, GoalStatus


class GoalError(Exception):
    """A change that would break a rule (e.g. taking out more than was saved)."""


def months_left(today: date, target: date) -> int:
    """Whole months from today until the target date. The current month counts, so a
    goal due later this month gives 1 (not 0). A date in the past gives 0."""
    if target < today:
        return 0
    months = (target.year - today.year) * 12 + (target.month - today.month)
    if target.day < today.day:
        months -= 1
    return max(months, 1)


def progress(goal: SavingsGoal, saved: float, today: date) -> GoalRead:
    """Pure function: turns a goal and its saved amount into everything the page shows."""
    saved = round(saved, 2)
    remaining = round(max(goal.target_amount - saved, 0), 2)
    percent = round(min(saved / goal.target_amount * 100, 100), 1)

    left = months_left(today, goal.target_date) if goal.target_date else None
    needed = round(remaining / left, 2) if left and remaining else None
    if remaining == 0:
        status, needed = GoalStatus.ACHIEVED, None
    elif left == 0:
        status = GoalStatus.OVERDUE
    else:
        status = GoalStatus.ON_TRACK

    return GoalRead(id=goal.id, name=goal.name, target_amount=goal.target_amount,
                    target_date=goal.target_date, saved=saved, remaining=remaining,
                    percent=percent, months_left=left, monthly_needed=needed, status=status)


def saved_amount(db: Session, goal_id: int) -> float:
    total = db.scalar(select(func.coalesce(func.sum(GoalContribution.amount), 0))
                      .where(GoalContribution.goal_id == goal_id))
    return float(total or 0)


def list_goals(db: Session, user_id: int, today: date) -> list[GoalRead]:
    """Every goal with its progress. One query for all the saved amounts (no N+1)."""
    goals = list(db.scalars(select(SavingsGoal).where(SavingsGoal.user_id == user_id)
                            .order_by(SavingsGoal.target_date.is_(None), SavingsGoal.target_date,
                                      SavingsGoal.id)))
    rows = db.execute(
        select(GoalContribution.goal_id, func.sum(GoalContribution.amount))
        .where(GoalContribution.user_id == user_id)
        .group_by(GoalContribution.goal_id)
    ).all()
    totals = {goal_id: float(total) for goal_id, total in rows}
    return [progress(goal, float(totals.get(goal.id, 0)), today) for goal in goals]


def get_goal(db: Session, user_id: int, goal_id: int) -> SavingsGoal | None:
    return db.scalar(select(SavingsGoal).where(SavingsGoal.id == goal_id,
                                               SavingsGoal.user_id == user_id))


def create_goal(db: Session, user_id: int, data: GoalCreate, today: date) -> SavingsGoal:
    goal = SavingsGoal(user_id=user_id, name=data.name, target_amount=data.target_amount,
                       target_date=data.target_date)
    db.add(goal)
    db.flush()
    if data.starting_amount:
        db.add(GoalContribution(user_id=user_id, goal_id=goal.id,
                                amount=round(data.starting_amount, 2), made_on=today))
    db.commit()
    db.refresh(goal)
    return goal


def update_goal(db: Session, goal: SavingsGoal, data: GoalIn) -> SavingsGoal:
    goal.name, goal.target_amount, goal.target_date = (data.name, data.target_amount,
                                                       data.target_date)
    db.commit()
    db.refresh(goal)
    return goal


def delete_goal(db: Session, goal: SavingsGoal) -> None:
    """Deletes the goal and its history (explicitly, so it also works on SQLite)."""
    for row in db.scalars(select(GoalContribution).where(GoalContribution.goal_id == goal.id)):
        db.delete(row)
    db.delete(goal)
    db.commit()


def add_contribution(db: Session, goal: SavingsGoal, data: ContributionIn) -> GoalContribution:
    """Add (or take out) money. You cannot take out more than is saved."""
    if data.amount < 0 and saved_amount(db, goal.id) + data.amount < -0.001:
        raise GoalError("You cannot take out more than you have saved for this goal")
    row = GoalContribution(user_id=goal.user_id, goal_id=goal.id, amount=data.amount,
                           made_on=data.made_on)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def list_contributions(db: Session, goal: SavingsGoal) -> list[GoalContribution]:
    return list(db.scalars(select(GoalContribution).where(GoalContribution.goal_id == goal.id)
                           .order_by(GoalContribution.made_on.desc(),
                                     GoalContribution.id.desc())))
