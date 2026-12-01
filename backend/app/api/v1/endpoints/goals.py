import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import get_current_user, get_goal_service
from app.models.user import User
from app.schemas.goal import (
    ContributionCreate,
    ContributionResponse,
    GoalCreate,
    GoalResponse,
    GoalUpdate,
)
from app.services.goal import GoalService

router = APIRouter()


@router.post("", status_code=status.HTTP_201_CREATED, response_model=GoalResponse)
def create_goal(
    payload: GoalCreate,
    current_user: User = Depends(get_current_user),
    svc: GoalService = Depends(get_goal_service),
) -> GoalResponse:
    return svc.create_goal(
        user=current_user,
        name=payload.name,
        target_amount_paisa=payload.target_amount_paisa,
        target_date=payload.target_date,
    )


@router.get("", response_model=list[GoalResponse])
def list_goals(
    current_user: User = Depends(get_current_user),
    svc: GoalService = Depends(get_goal_service),
) -> list[GoalResponse]:
    return svc.list_goals(current_user)


@router.get("/{goal_id}", response_model=GoalResponse)
def get_goal(
    goal_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    svc: GoalService = Depends(get_goal_service),
) -> GoalResponse:
    return svc.get_goal(current_user, goal_id)


@router.patch("/{goal_id}", response_model=GoalResponse)
def update_goal(
    goal_id: uuid.UUID,
    payload: GoalUpdate,
    current_user: User = Depends(get_current_user),
    svc: GoalService = Depends(get_goal_service),
) -> GoalResponse:
    fields = payload.model_dump(exclude_unset=True)
    return svc.update_goal(current_user, goal_id, **fields)


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_goal(
    goal_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    svc: GoalService = Depends(get_goal_service),
) -> None:
    svc.delete_goal(current_user, goal_id)


@router.post("/{goal_id}/complete", response_model=GoalResponse)
def mark_goal_complete(
    goal_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    svc: GoalService = Depends(get_goal_service),
) -> GoalResponse:
    return svc.mark_complete(current_user, goal_id)


@router.post(
    "/{goal_id}/contributions",
    status_code=status.HTTP_201_CREATED,
    response_model=ContributionResponse,
)
def add_contribution(
    goal_id: uuid.UUID,
    payload: ContributionCreate,
    current_user: User = Depends(get_current_user),
    svc: GoalService = Depends(get_goal_service),
) -> ContributionResponse:
    return svc.add_contribution(
        user=current_user,
        goal_id=goal_id,
        amount_paisa=payload.amount_paisa,
        tx_date=payload.date,
        account_id=payload.account_id,
    )


@router.get("/{goal_id}/contributions", response_model=list[ContributionResponse])
def list_contributions(
    goal_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    svc: GoalService = Depends(get_goal_service),
) -> list[ContributionResponse]:
    return svc.list_contributions(current_user, goal_id)


@router.delete(
    "/{goal_id}/contributions/{contrib_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_contribution(
    goal_id: uuid.UUID,
    contrib_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    svc: GoalService = Depends(get_goal_service),
) -> None:
    svc.delete_contribution(current_user, goal_id, contrib_id)
