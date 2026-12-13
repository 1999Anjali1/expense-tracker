"""HTTP endpoints for savings goals. Every endpoint needs a logged-in user."""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import CurrentUser, DbSession
from app.models import SavingsGoal
from app.schemas import ContributionIn, ContributionRead, GoalCreate, GoalIn, GoalRead
from app.services import goal_service

router = APIRouter(prefix="/api/goals", tags=["savings goals"])


def get_goal_or_404(goal_id: int, user: CurrentUser, db: DbSession) -> SavingsGoal:
    goal = goal_service.get_goal(db, user.id, goal_id)
    if goal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goal not found")
    return goal


FoundGoal = Annotated[SavingsGoal, Depends(get_goal_or_404)]


def read(db: DbSession, goal: SavingsGoal) -> GoalRead:
    return goal_service.progress(goal, goal_service.saved_amount(db, goal.id), date.today())


@router.get("", response_model=list[GoalRead])
def list_goals(user: CurrentUser, db: DbSession):
    return goal_service.list_goals(db, user.id, date.today())


@router.post("", response_model=GoalRead, status_code=status.HTTP_201_CREATED)
def create_goal(data: GoalCreate, user: CurrentUser, db: DbSession):
    return read(db, goal_service.create_goal(db, user.id, data, date.today()))


@router.put("/{goal_id}", response_model=GoalRead)
def update_goal(data: GoalIn, goal: FoundGoal, db: DbSession):
    return read(db, goal_service.update_goal(db, goal, data))


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_goal(goal: FoundGoal, db: DbSession) -> None:
    goal_service.delete_goal(db, goal)


@router.get("/{goal_id}/contributions", response_model=list[ContributionRead])
def list_contributions(goal: FoundGoal, db: DbSession):
    return goal_service.list_contributions(db, goal)


@router.post("/{goal_id}/contributions", response_model=GoalRead,
             status_code=status.HTTP_201_CREATED)
def add_contribution(data: ContributionIn, goal: FoundGoal, db: DbSession):
    """Add money (positive amount) or take it out (negative). Returns the updated goal."""
    try:
        goal_service.add_contribution(db, goal, data)
    except goal_service.GoalError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from None
    return read(db, goal)
