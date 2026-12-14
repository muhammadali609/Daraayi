"""
FR-087 — Data Export service.

Fetches all user-owned data and assembles it into a structured dict ready
for JSON serialisation.  No date restrictions are applied (SUB-003 exemption).
"""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.budget import Budget
from app.models.category import Category
from app.models.goal_contribution import GoalContribution
from app.models.savings_goal import SavingsGoal
from app.models.transaction import Transaction
from app.models.user import User

_SCHEMA_VERSION = "1.0"

_METADATA = {
    "description": (
        "Daraayi personal finance data export. "
        "This file contains all data associated with your account."
    ),
    "currency_note": (
        "All monetary amounts are stored in paisa (1 PKR = 100 paisa). "
        "Divide by 100 to convert to PKR."
    ),
    "sections": {
        "profile": "User account information (email, display name, timezone, currency preference).",
        "accounts": "Financial accounts with their opening balances.",
        "transactions": (
            "Income and expense transactions. "
            "amount_paisa is always a positive integer; the 'type' field "
            "('income' or 'expense') indicates direction. "
            "category_name is provided alongside category_id for readability."
        ),
        "budgets": (
            "Monthly spending budgets. period_year and period_month identify the month. "
            "category_name is provided alongside category_id for readability."
        ),
        "savings_goals": "Savings goals with target amounts and optional target dates.",
        "goal_contributions": (
            "Individual contributions towards savings goals. "
            "account_id and transaction_id may be null for unlinked contributions."
        ),
    },
}


class ExportService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def export_user_data(self, user: User) -> dict:
        """
        Return a dict containing all user-owned data structured for JSON export.
        No tier-based date restrictions are applied (FR-087, SUB-003 exemption).
        """
        return {
            "schema_version": _SCHEMA_VERSION,
            "exported_at": datetime.utcnow().isoformat(),
            "metadata": _METADATA,
            "profile": self._export_profile(user),
            "accounts": self._export_accounts(user),
            "transactions": self._export_transactions(user),
            "budgets": self._export_budgets(user),
            "savings_goals": self._export_goals(user),
            "goal_contributions": self._export_contributions(user),
        }

    # ------------------------------------------------------------------
    # Private section exporters
    # ------------------------------------------------------------------

    def _export_profile(self, user: User) -> dict:
        return {
            "id": str(user.id),
            "email": user.email,
            "display_name": user.display_name,
            "timezone": user.timezone,
            "currency_preference": user.currency_preference,
            "tier": user.tier,
            "is_email_verified": user.is_email_verified,
            "created_at": user.created_at.isoformat(),
        }

    def _export_accounts(self, user: User) -> list:
        rows = self.db.execute(
            select(Account)
            .where(Account.user_id == user.id)
            .order_by(Account.created_at)
        ).scalars().all()
        return [
            {
                "id": str(a.id),
                "name": a.name,
                "type": a.type,
                "opening_balance_paisa": a.opening_balance_paisa,
                "colour_label": a.colour_label,
                "created_at": a.created_at.isoformat(),
                "updated_at": a.updated_at.isoformat(),
            }
            for a in rows
        ]

    def _export_transactions(self, user: User) -> list:
        # Join with Category to include human-readable category name.
        # No date filter — SUB-003 explicitly exempts the export endpoint.
        rows = self.db.execute(
            select(Transaction, Category.name.label("category_name"))
            .join(Category, Transaction.category_id == Category.id)
            .where(Transaction.user_id == user.id)
            .order_by(Transaction.date.desc(), Transaction.created_at.desc())
        ).all()
        return [
            {
                "id": str(t.id),
                "account_id": str(t.account_id),
                "category_id": str(t.category_id),
                "category_name": category_name,
                "date": t.date.isoformat(),
                "type": t.type,
                "amount_paisa": t.amount_paisa,
                "description": t.description,
                "notes": t.notes,
                "transfer_pair_id": str(t.transfer_pair_id) if t.transfer_pair_id else None,
                "is_transfer": t.is_transfer,
                "idempotency_key": t.idempotency_key,
                "created_at": t.created_at.isoformat(),
                "updated_at": t.updated_at.isoformat(),
            }
            for t, category_name in rows
        ]

    def _export_budgets(self, user: User) -> list:
        rows = self.db.execute(
            select(Budget, Category.name.label("category_name"))
            .join(Category, Budget.category_id == Category.id)
            .where(Budget.user_id == user.id)
            .order_by(Budget.period_year, Budget.period_month)
        ).all()
        return [
            {
                "id": str(b.id),
                "category_id": str(b.category_id),
                "category_name": category_name,
                "period_year": b.period_year,
                "period_month": b.period_month,
                "limit_paisa": b.limit_paisa,
                "created_at": b.created_at.isoformat(),
                "updated_at": b.updated_at.isoformat(),
            }
            for b, category_name in rows
        ]

    def _export_goals(self, user: User) -> list:
        rows = self.db.execute(
            select(SavingsGoal)
            .where(SavingsGoal.user_id == user.id)
            .order_by(SavingsGoal.created_at)
        ).scalars().all()
        return [
            {
                "id": str(g.id),
                "name": g.name,
                "target_amount_paisa": g.target_amount_paisa,
                "target_date": g.target_date.isoformat() if g.target_date else None,
                "is_completed": g.is_completed,
                "created_at": g.created_at.isoformat(),
                "updated_at": g.updated_at.isoformat(),
            }
            for g in rows
        ]

    def _export_contributions(self, user: User) -> list:
        rows = self.db.execute(
            select(GoalContribution)
            .where(GoalContribution.user_id == user.id)
            .order_by(GoalContribution.date, GoalContribution.created_at)
        ).scalars().all()
        return [
            {
                "id": str(c.id),
                "goal_id": str(c.goal_id),
                "amount_paisa": c.amount_paisa,
                "date": c.date.isoformat(),
                "account_id": str(c.account_id) if c.account_id else None,
                "transaction_id": str(c.transaction_id) if c.transaction_id else None,
                "created_at": c.created_at.isoformat(),
                "updated_at": c.updated_at.isoformat(),
            }
            for c in rows
        ]
