import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_budget_service, get_current_user
from app.models.user import User
from app.schemas.budget import BudgetAlertResponse, BudgetCreateRequest, BudgetResponse, BudgetUpdateRequest
from app.services.budget import BudgetService

budgets_router = APIRouter()
notifications_router = APIRouter()

_DEFAULT_YEAR = date.today().year
_DEFAULT_MONTH = date.today().month


@budgets_router.post("", status_code=status.HTTP_201_CREATED, response_model=BudgetResponse)
def create_budget(
    payload: BudgetCreateRequest,
    current_user: User = Depends(get_current_user),
    budget_service: BudgetService = Depends(get_budget_service),
) -> BudgetResponse:
    return budget_service.create_budget(
        user=current_user,
        category_id=payload.category_id,
        period_year=payload.period_year,
        period_month=payload.period_month,
        limit_paisa=payload.limit_paisa,
    )


@budgets_router.get("", response_model=list[BudgetResponse])
def list_budgets(
    year: int = Query(default=None),
    month: int = Query(default=None),
    current_user: User = Depends(get_current_user),
    budget_service: BudgetService = Depends(get_budget_service),
) -> list[BudgetResponse]:
    today = date.today()
    return budget_service.list_budgets(
        user=current_user,
        year=year if year is not None else today.year,
        month=month if month is not None else today.month,
    )


@budgets_router.get("/{budget_id}", response_model=BudgetResponse)
def get_budget(
    budget_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    budget_service: BudgetService = Depends(get_budget_service),
) -> BudgetResponse:
    return budget_service.get_budget(user=current_user, budget_id=budget_id)


@budgets_router.patch("/{budget_id}", response_model=BudgetResponse)
def update_budget(
    budget_id: uuid.UUID,
    payload: BudgetUpdateRequest,
    current_user: User = Depends(get_current_user),
    budget_service: BudgetService = Depends(get_budget_service),
) -> BudgetResponse:
    return budget_service.update_budget(
        user=current_user,
        budget_id=budget_id,
        limit_paisa=payload.limit_paisa,
    )


@budgets_router.delete("/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_budget(
    budget_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    budget_service: BudgetService = Depends(get_budget_service),
) -> None:
    budget_service.delete_budget(user=current_user, budget_id=budget_id)


# ---------------------------------------------------------------------------
# Notification endpoints
# ---------------------------------------------------------------------------


@notifications_router.get("", response_model=list[BudgetAlertResponse])
def list_notifications(
    unread_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    budget_service: BudgetService = Depends(get_budget_service),
) -> list[BudgetAlertResponse]:
    return budget_service.list_alerts(user_id=current_user.id, unread_only=unread_only)


@notifications_router.patch("/{notification_id}", response_model=BudgetAlertResponse)
def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    budget_service: BudgetService = Depends(get_budget_service),
) -> BudgetAlertResponse:
    return budget_service.mark_alert_read(user_id=current_user.id, alert_id=notification_id)
