import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.schemas.budget import BudgetResponse
from app.schemas.transaction import CategoryResponse, TransactionResponse


class AccountSummary(BaseModel):
    id: uuid.UUID
    name: str
    type: str
    current_balance_paisa: int
    colour_label: Optional[str]

    model_config = ConfigDict(from_attributes=True)


class MonthTotals(BaseModel):
    year: int
    month: int
    income_paisa: int
    expenses_paisa: int
    net_paisa: int


class DashboardResponse(BaseModel):
    accounts: list[AccountSummary]
    total_balance_paisa: int
    current_month: MonthTotals
    budgets: list[BudgetResponse]
    recent_transactions: list[TransactionResponse]
    unread_notification_count: int


# ---------------------------------------------------------------------------
# Monthly summary
# ---------------------------------------------------------------------------


class CategoryBreakdown(BaseModel):
    category_id: uuid.UUID
    category_name: str
    amount_paisa: int
    percentage: float


class PriorMonthComparison(BaseModel):
    prior_year: int
    prior_month: int
    prior_expenses_paisa: int
    current_expenses_paisa: int
    change_paisa: int
    change_pct: Optional[float]  # None when prior is 0 (FC-008 "N/A")


class MonthlySummaryResponse(BaseModel):
    year: int
    month: int
    total_income_paisa: int
    total_expenses_paisa: int
    net_paisa: int
    top_categories: list[CategoryBreakdown]  # top 5 by amount (FR-071)
    all_category_chart_data: list[CategoryBreakdown]  # all categories for chart (FR-074)
    prior_month_comparison: Optional[PriorMonthComparison]  # None if no prior data (FR-073)


# ---------------------------------------------------------------------------
# Spending trends
# ---------------------------------------------------------------------------


class MonthTrendItem(BaseModel):
    year: int
    month: int
    income_paisa: int
    expenses_paisa: int
    net_paisa: int


class SpendingTrendsResponse(BaseModel):
    months: list[MonthTrendItem]  # chronological ascending order
