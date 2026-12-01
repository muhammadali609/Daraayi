from datetime import date

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user, get_dashboard_service
from app.models.user import User
from app.schemas.dashboard import DashboardResponse, MonthlySummaryResponse, SpendingTrendsResponse
from app.services.dashboard import DashboardService

dashboard_router = APIRouter()
reports_router = APIRouter()


@dashboard_router.get("", response_model=DashboardResponse)
def get_dashboard(
    current_user: User = Depends(get_current_user),
    svc: DashboardService = Depends(get_dashboard_service),
) -> DashboardResponse:
    return svc.get_dashboard(current_user)


@reports_router.get("/monthly-summary", response_model=MonthlySummaryResponse)
def get_monthly_summary(
    year: int = Query(default=None),
    month: int = Query(default=None),
    current_user: User = Depends(get_current_user),
    svc: DashboardService = Depends(get_dashboard_service),
) -> MonthlySummaryResponse:
    today = date.today()
    return svc.get_monthly_summary(
        user=current_user,
        year=year if year is not None else today.year,
        month=month if month is not None else today.month,
    )


@reports_router.get("/spending-trends", response_model=SpendingTrendsResponse)
def get_spending_trends(
    months: int = Query(default=6, ge=1, le=24),
    current_user: User = Depends(get_current_user),
    svc: DashboardService = Depends(get_dashboard_service),
) -> SpendingTrendsResponse:
    return svc.get_spending_trends(user=current_user, months=months)
