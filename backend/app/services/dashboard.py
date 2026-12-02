"""
Dashboard and financial reports service.

Covers FC-002 through FC-012, FR-029, FR-060, FR-070–FR-079.
All monetary arithmetic is performed in integer paisa.
"""
import calendar
import uuid
from datetime import date
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import FreeTierLimitError
from app.models.account import Account
from app.models.budget_alert import BudgetAlert
from app.models.category import SC_CATEGORY_NAME as _SC_CATEGORY_NAME, Category
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.dashboard import (
    AccountSummary,
    CategoryBreakdown,
    DashboardResponse,
    MonthTotals,
    MonthTrendItem,
    MonthlySummaryResponse,
    PriorMonthComparison,
    SpendingTrendsResponse,
)
from app.schemas.transaction import CategoryResponse, TransactionResponse
from app.services.account import AccountService
from app.services.budget import BudgetService

_FREE_TIER_SUMMARY_MONTHS = 6
_RECENT_TRANSACTION_COUNT = 10
_MAX_TREND_MONTHS = 24


def _month_boundaries(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def _prev_month(year: int, month: int) -> tuple[int, int]:
    if month == 1:
        return year - 1, 12
    return year, month - 1


def _n_months_ago(today: date, n: int) -> tuple[int, int]:
    """Return (year, month) for `n` months before `today`'s month."""
    total = today.month - n
    year = today.year + (total - 1) // 12
    month = ((total - 1) % 12) + 1
    return year, month


class DashboardService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self._sc_cat_id: Optional[uuid.UUID] = None

    def _get_sc_cat_id(self) -> uuid.UUID:
        if self._sc_cat_id is None:
            self._sc_cat_id = self.db.execute(
                select(Category.id).where(Category.name == _SC_CATEGORY_NAME)
            ).scalar_one()
        return self._sc_cat_id

    # ------------------------------------------------------------------
    # Core financial calculations
    # ------------------------------------------------------------------

    def _monthly_expenses(self, user_id: uuid.UUID, year: int, month: int) -> int:
        """FC-003: eligible expense transactions for the month (excludes SC and transfers)."""
        from_date, to_date = _month_boundaries(year, month)
        sc_id = self._get_sc_cat_id()
        result = self.db.execute(
            select(func.coalesce(func.sum(Transaction.amount_paisa), 0)).where(
                Transaction.user_id == user_id,
                Transaction.type == "expense",
                Transaction.is_transfer == False,  # noqa: E712
                Transaction.category_id != sc_id,
                Transaction.date >= from_date,
                Transaction.date <= to_date,
            )
        ).scalar_one()
        return int(result)

    def _monthly_income(self, user_id: uuid.UUID, year: int, month: int) -> int:
        """FC-004: total income transactions for the month (excludes transfers)."""
        from_date, to_date = _month_boundaries(year, month)
        result = self.db.execute(
            select(func.coalesce(func.sum(Transaction.amount_paisa), 0)).where(
                Transaction.user_id == user_id,
                Transaction.type == "income",
                Transaction.is_transfer == False,  # noqa: E712
                Transaction.date >= from_date,
                Transaction.date <= to_date,
            )
        ).scalar_one()
        return int(result)

    def _category_breakdown(
        self, user_id: uuid.UUID, year: int, month: int
    ) -> list[tuple[uuid.UUID, str, int]]:
        """Return (category_id, category_name, amount_paisa) sorted by amount desc."""
        from_date, to_date = _month_boundaries(year, month)
        sc_id = self._get_sc_cat_id()
        rows = self.db.execute(
            select(
                Category.id,
                Category.name,
                func.sum(Transaction.amount_paisa).label("total"),
            )
            .join(Category, Transaction.category_id == Category.id)
            .where(
                Transaction.user_id == user_id,
                Transaction.type == "expense",
                Transaction.is_transfer == False,  # noqa: E712
                Transaction.category_id != sc_id,
                Transaction.date >= from_date,
                Transaction.date <= to_date,
            )
            .group_by(Category.id, Category.name)
            .order_by(func.sum(Transaction.amount_paisa).desc())
        ).all()
        return [(r[0], r[1], int(r[2])) for r in rows]

    def _month_totals(self, user_id: uuid.UUID, year: int, month: int) -> MonthTotals:
        income = self._monthly_income(user_id, year, month)
        expenses = self._monthly_expenses(user_id, year, month)
        return MonthTotals(
            year=year, month=month,
            income_paisa=income, expenses_paisa=expenses, net_paisa=income - expenses,
        )

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------

    def get_dashboard(self, user: User) -> DashboardResponse:
        today = date.today()
        year, month = today.year, today.month

        account_svc = AccountService(self.db)
        accounts_raw = account_svc.list_accounts(user.id)
        account_summaries = [
            AccountSummary(
                id=a.id,
                name=a.name,
                type=a.type,
                current_balance_paisa=account_svc.compute_balance(a),
                colour_label=a.colour_label,
            )
            for a in accounts_raw
        ]
        total_balance = sum(a.current_balance_paisa for a in account_summaries)

        current_month = self._month_totals(user.id, year, month)

        budget_svc = BudgetService(self.db)
        budgets = budget_svc.list_budgets(user, year, month)

        recent = self._recent_transactions(user.id)

        unread_count = self.db.execute(
            select(func.count()).where(
                BudgetAlert.user_id == user.id,
                BudgetAlert.is_read == False,  # noqa: E712
            )
        ).scalar_one()

        return DashboardResponse(
            accounts=account_summaries,
            total_balance_paisa=total_balance,
            current_month=current_month,
            budgets=budgets,
            recent_transactions=recent,
            unread_notification_count=int(unread_count),
        )

    def _recent_transactions(self, user_id: uuid.UUID) -> list[TransactionResponse]:
        rows = self.db.execute(
            select(Transaction)
            .where(Transaction.user_id == user_id)
            .order_by(Transaction.date.desc(), Transaction.created_at.desc())
            .limit(_RECENT_TRANSACTION_COUNT)
        ).scalars().all()

        result = []
        for txn in rows:
            cat = self.db.execute(
                select(Category).where(Category.id == txn.category_id)
            ).scalar_one()
            result.append(TransactionResponse(
                id=txn.id,
                account_id=txn.account_id,
                category=CategoryResponse(id=cat.id, name=cat.name, type=cat.type),
                date=txn.date,
                type=txn.type,
                amount_paisa=txn.amount_paisa,
                description=txn.description,
                notes=txn.notes,
                is_transfer=txn.is_transfer,
                transfer_pair_id=txn.transfer_pair_id,
                created_at=txn.created_at,
                updated_at=txn.updated_at,
            ))
        return result

    # ------------------------------------------------------------------
    # Monthly summary (FR-070–FR-079)
    # ------------------------------------------------------------------

    def _check_free_tier_month_access(self, user: User, year: int, month: int) -> None:
        """FR-076: free tier restricted to last 6 calendar months."""
        if user.tier != "free":
            return
        today = date.today()
        boundary_year, boundary_month = _n_months_ago(today, _FREE_TIER_SUMMARY_MONTHS - 1)
        if (year, month) < (boundary_year, boundary_month):
            raise FreeTierLimitError("monthly summary history")

    def get_monthly_summary(self, user: User, year: int, month: int) -> MonthlySummaryResponse:
        self._check_free_tier_month_access(user, year, month)

        income = self._monthly_income(user.id, year, month)
        expenses = self._monthly_expenses(user.id, year, month)
        net = income - expenses

        # FC-011: category breakdown
        cat_rows = self._category_breakdown(user.id, year, month)
        all_chart_data = [
            CategoryBreakdown(
                category_id=cid,
                category_name=cname,
                amount_paisa=amt,
                percentage=_pct(amt, expenses),
            )
            for cid, cname, amt in cat_rows
        ]
        top_categories = all_chart_data[:5]  # top 5 by amount

        # FC-008: prior month comparison (FR-073)
        prior_comparison = self._prior_month_comparison(user.id, year, month, expenses)

        return MonthlySummaryResponse(
            year=year,
            month=month,
            total_income_paisa=income,
            total_expenses_paisa=expenses,
            net_paisa=net,
            top_categories=top_categories,
            all_category_chart_data=all_chart_data,
            prior_month_comparison=prior_comparison,
        )

    def _prior_month_comparison(
        self, user_id: uuid.UUID, year: int, month: int, current_expenses: int
    ) -> Optional[PriorMonthComparison]:
        prior_year, prior_month = _prev_month(year, month)
        prior_expenses = self._monthly_expenses(user_id, prior_year, prior_month)
        if prior_expenses == 0 and current_expenses == 0:
            return None
        change_paisa = current_expenses - prior_expenses
        # FC-008: (current - prior) / prior * 100, rounded to 1 decimal. None if prior=0.
        if prior_expenses == 0:
            change_pct = None
        else:
            # Integer arithmetic: multiply by 1000, divide, then /10.0 for 1 decimal
            change_pct = round((current_expenses - prior_expenses) / prior_expenses * 100, 1)
        return PriorMonthComparison(
            prior_year=prior_year,
            prior_month=prior_month,
            prior_expenses_paisa=prior_expenses,
            current_expenses_paisa=current_expenses,
            change_paisa=change_paisa,
            change_pct=change_pct,
        )

    # ------------------------------------------------------------------
    # Spending trends
    # ------------------------------------------------------------------

    def get_spending_trends(self, user: User, months: int) -> SpendingTrendsResponse:
        today = date.today()
        if months > _MAX_TREND_MONTHS:
            months = _MAX_TREND_MONTHS
        # FR-076: free tier can only see last 6 months
        if user.tier == "free" and months > _FREE_TIER_SUMMARY_MONTHS:
            months = _FREE_TIER_SUMMARY_MONTHS

        trend_items: list[MonthTrendItem] = []
        for i in range(months - 1, -1, -1):  # oldest to newest
            y, m = _n_months_ago(today, i)
            income = self._monthly_income(user.id, y, m)
            expenses = self._monthly_expenses(user.id, y, m)
            trend_items.append(MonthTrendItem(
                year=y, month=m,
                income_paisa=income, expenses_paisa=expenses,
                net_paisa=income - expenses,
            ))

        return SpendingTrendsResponse(months=trend_items)


def _pct(amount: int, total: int) -> float:
    """Integer-safe percentage truncated to 1 decimal. Returns 0.0 when total is 0."""
    if total <= 0:
        return 0.0
    # (amount * 1000 // total) gives pct × 10 as integer → divide by 10 for 1 decimal
    return (amount * 1000 // total) / 10.0
