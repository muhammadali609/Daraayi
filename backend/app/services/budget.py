import calendar
import math
import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import (
    BudgetCategoryError,
    BudgetEditNotAllowedError,
    BudgetNotFoundError,
    DuplicateBudgetError,
    FreeTierLimitError,
    NotificationNotFoundError,
)
from app.models.budget import Budget
from app.models.budget_alert import BudgetAlert
from app.models.category import Category
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.budget import BudgetAlertResponse, BudgetResponse
from app.schemas.transaction import CategoryResponse

_FREE_TIER_BUDGET_LIMIT = 3
_SAVINGS_CONTRIBUTION = "Savings Contribution"


def _last_day(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def _compute_spent(db: Session, user_id: uuid.UUID, category_id: uuid.UUID, year: int, month: int) -> int:
    from_date = date(year, month, 1)
    to_date = _last_day(year, month)
    result = db.execute(
        select(func.coalesce(func.sum(Transaction.amount_paisa), 0)).where(
            Transaction.user_id == user_id,
            Transaction.category_id == category_id,
            Transaction.type == "expense",
            Transaction.is_transfer == False,  # noqa: E712
            Transaction.date >= from_date,
            Transaction.date <= to_date,
        )
    ).scalar_one()
    return int(result)


def _build_response(budget: Budget, category: Category, spent_paisa: int) -> BudgetResponse:
    remaining = budget.limit_paisa - spent_paisa
    if budget.limit_paisa > 0:
        pct_raw = spent_paisa / budget.limit_paisa * 100
        pct = math.floor(pct_raw * 10) / 10
    else:
        pct = 0.0
    return BudgetResponse(
        id=budget.id,
        category=CategoryResponse(id=category.id, name=category.name, type=category.type),
        period_year=budget.period_year,
        period_month=budget.period_month,
        limit_paisa=budget.limit_paisa,
        spent_paisa=spent_paisa,
        remaining_paisa=remaining,
        percentage_spent=pct,
        is_over_budget=spent_paisa > budget.limit_paisa,
        created_at=budget.created_at,
        updated_at=budget.updated_at,
    )


class BudgetService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _get_budget_for_user(self, user_id: uuid.UUID, budget_id: uuid.UUID) -> Budget:
        budget = self.db.execute(
            select(Budget).where(Budget.id == budget_id, Budget.user_id == user_id)
        ).scalar_one_or_none()
        if not budget:
            raise BudgetNotFoundError()
        return budget

    def _get_category(self, category_id: uuid.UUID) -> Category:
        cat = self.db.execute(
            select(Category).where(Category.id == category_id)
        ).scalar_one_or_none()
        if not cat:
            from app.core.exceptions import CategoryNotFoundError
            raise CategoryNotFoundError()
        return cat

    def _validate_budget_category(self, category_id: uuid.UUID) -> Category:
        cat = self._get_category(category_id)
        if cat.type != "expense":
            raise BudgetCategoryError("Budget category must be an expense category.")
        if cat.name == _SAVINGS_CONTRIBUTION:
            raise BudgetCategoryError("Cannot create a budget for the Savings Contribution category.")
        if cat.is_transfer_category:
            raise BudgetCategoryError("Cannot create a budget for internal transfer categories.")
        return cat

    def create_budget(
        self,
        user: User,
        category_id: uuid.UUID,
        period_year: int,
        period_month: int,
        limit_paisa: int,
    ) -> BudgetResponse:
        cat = self._validate_budget_category(category_id)

        # FR-050: free tier max 3 budgets per calendar month
        if user.tier == "free":
            count = self.db.execute(
                select(func.count()).where(
                    Budget.user_id == user.id,
                    Budget.period_year == period_year,
                    Budget.period_month == period_month,
                )
            ).scalar_one()
            if count >= _FREE_TIER_BUDGET_LIMIT:
                raise FreeTierLimitError("budgets")

        budget = Budget(
            user_id=user.id,
            category_id=category_id,
            period_year=period_year,
            period_month=period_month,
            limit_paisa=limit_paisa,
        )
        self.db.add(budget)
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise DuplicateBudgetError()
        self.db.refresh(budget)
        spent = _compute_spent(self.db, user.id, category_id, period_year, period_month)
        return _build_response(budget, cat, spent)

    def list_budgets(self, user: User, year: int, month: int) -> list[BudgetResponse]:
        budgets = self.db.execute(
            select(Budget).where(
                Budget.user_id == user.id,
                Budget.period_year == year,
                Budget.period_month == month,
            ).order_by(Budget.created_at)
        ).scalars().all()

        result = []
        for b in budgets:
            cat = self._get_category(b.category_id)
            spent = _compute_spent(self.db, user.id, b.category_id, year, month)
            result.append(_build_response(b, cat, spent))
        return result

    def get_budget(self, user: User, budget_id: uuid.UUID) -> BudgetResponse:
        budget = self._get_budget_for_user(user.id, budget_id)
        cat = self._get_category(budget.category_id)
        spent = _compute_spent(self.db, user.id, budget.category_id, budget.period_year, budget.period_month)
        return _build_response(budget, cat, spent)

    def update_budget(self, user: User, budget_id: uuid.UUID, limit_paisa: int) -> BudgetResponse:
        budget = self._get_budget_for_user(user.id, budget_id)

        # FR-054: past months are immutable
        today = date.today()
        budget_month_start = date(budget.period_year, budget.period_month, 1)
        current_month_start = date(today.year, today.month, 1)
        if budget_month_start < current_month_start:
            raise BudgetEditNotAllowedError()

        budget.limit_paisa = limit_paisa
        budget.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(budget)

        cat = self._get_category(budget.category_id)
        spent = _compute_spent(self.db, user.id, budget.category_id, budget.period_year, budget.period_month)
        return _build_response(budget, cat, spent)

    def delete_budget(self, user: User, budget_id: uuid.UUID) -> None:
        budget = self._get_budget_for_user(user.id, budget_id)
        self.db.delete(budget)
        self.db.commit()

    def evaluate_alerts(self, user: User, category_id: uuid.UUID, year: int, month: int) -> None:
        """Create threshold-crossing alert records. Called after any transaction mutation.

        FR-056/057/059: free tier fires at 100%; pro fires at 80% and 100%.
        Each (budget, year, month, threshold) fires at most once.
        """
        budget = self.db.execute(
            select(Budget).where(
                Budget.user_id == user.id,
                Budget.category_id == category_id,
                Budget.period_year == year,
                Budget.period_month == month,
            )
        ).scalar_one_or_none()
        if not budget:
            return

        spent = _compute_spent(self.db, user.id, category_id, year, month)
        if budget.limit_paisa <= 0:
            return

        pct = spent * 100 // budget.limit_paisa

        thresholds = ["100"]
        if user.tier == "pro":
            thresholds = ["80", "100"]

        for threshold in thresholds:
            if pct >= int(threshold):
                existing = self.db.execute(
                    select(BudgetAlert).where(
                        BudgetAlert.budget_id == budget.id,
                        BudgetAlert.period_year == year,
                        BudgetAlert.period_month == month,
                        BudgetAlert.threshold == threshold,
                    )
                ).scalar_one_or_none()
                if not existing:
                    alert = BudgetAlert(
                        user_id=user.id,
                        budget_id=budget.id,
                        period_year=year,
                        period_month=month,
                        threshold=threshold,
                    )
                    self.db.add(alert)

        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()

    def list_alerts(self, user_id: uuid.UUID, unread_only: bool = False) -> list[BudgetAlertResponse]:
        stmt = select(BudgetAlert).where(BudgetAlert.user_id == user_id)
        if unread_only:
            stmt = stmt.where(BudgetAlert.is_read == False)  # noqa: E712
        stmt = stmt.order_by(BudgetAlert.created_at.desc())
        alerts = self.db.execute(stmt).scalars().all()
        return [
            BudgetAlertResponse(
                id=a.id,
                budget_id=a.budget_id,
                period_year=a.period_year,
                period_month=a.period_month,
                threshold=a.threshold,
                is_read=a.is_read,
                created_at=a.created_at,
            )
            for a in alerts
        ]

    def mark_alert_read(self, user_id: uuid.UUID, alert_id: uuid.UUID) -> BudgetAlertResponse:
        alert = self.db.execute(
            select(BudgetAlert).where(
                BudgetAlert.id == alert_id,
                BudgetAlert.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not alert:
            raise NotificationNotFoundError()
        alert.is_read = True
        self.db.commit()
        self.db.refresh(alert)
        return BudgetAlertResponse(
            id=alert.id,
            budget_id=alert.budget_id,
            period_year=alert.period_year,
            period_month=alert.period_month,
            threshold=alert.threshold,
            is_read=alert.is_read,
            created_at=alert.created_at,
        )
