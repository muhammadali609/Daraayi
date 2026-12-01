"""
Savings Goals service — FR-061 through FR-069, FC-007, FC-010.
All monetary values in integer paisa.
"""
import uuid
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import func, select, update as sa_update
from sqlalchemy.orm import Session

from app.core.exceptions import (
    AccountNotFoundError,
    ContributionNotFoundError,
    FreeTierLimitError,
    GoalNotFoundError,
)
from app.models.account import Account
from app.models.category import Category
from app.models.goal_contribution import GoalContribution
from app.models.savings_goal import SavingsGoal
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.goal import ContributionResponse, GoalResponse

_FREE_TIER_GOAL_LIMIT = 1
_SC_CATEGORY_NAME = "Savings Contribution"
_MIN_DATE = date(2000, 1, 1)
_MAX_AMOUNT_PAISA = 1_000_000_000


class GoalService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self._sc_cat_id: Optional[uuid.UUID] = None

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get_sc_cat_id(self) -> uuid.UUID:
        if self._sc_cat_id is None:
            self._sc_cat_id = self.db.execute(
                select(Category.id).where(Category.name == _SC_CATEGORY_NAME)
            ).scalar_one()
        return self._sc_cat_id

    def _get_goal(self, user_id: uuid.UUID, goal_id: uuid.UUID) -> SavingsGoal:
        goal = self.db.execute(
            select(SavingsGoal).where(
                SavingsGoal.id == goal_id, SavingsGoal.user_id == user_id
            )
        ).scalar_one_or_none()
        if not goal:
            raise GoalNotFoundError()
        return goal

    def _get_contribution(
        self, user_id: uuid.UUID, goal_id: uuid.UUID, contrib_id: uuid.UUID
    ) -> GoalContribution:
        contrib = self.db.execute(
            select(GoalContribution).where(
                GoalContribution.id == contrib_id,
                GoalContribution.goal_id == goal_id,
                GoalContribution.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not contrib:
            raise ContributionNotFoundError()
        return contrib

    def _get_account(self, user_id: uuid.UUID, account_id: uuid.UUID) -> Account:
        account = self.db.execute(
            select(Account).where(Account.id == account_id, Account.user_id == user_id)
        ).scalar_one_or_none()
        if not account:
            raise AccountNotFoundError()
        return account

    def _compute_total_saved(self, goal_id: uuid.UUID) -> int:
        result = self.db.execute(
            select(func.coalesce(func.sum(GoalContribution.amount_paisa), 0)).where(
                GoalContribution.goal_id == goal_id
            )
        ).scalar_one()
        return int(result)

    def _pct(self, saved: int, target: int) -> float:
        """FC-007: (saved / target × 100) truncated to 1 decimal. 0.0 when target ≤ 0."""
        if target <= 0:
            return 0.0
        return (saved * 1000 // target) / 10.0

    def _days_remaining(self, goal: SavingsGoal) -> Optional[int]:
        if goal.target_date is None or goal.is_completed:
            return None
        return (goal.target_date - date.today()).days

    def _build_response(self, goal: SavingsGoal) -> GoalResponse:
        total_saved = self._compute_total_saved(goal.id)
        return GoalResponse(
            id=goal.id,
            name=goal.name,
            target_amount_paisa=goal.target_amount_paisa,
            target_date=goal.target_date,
            total_saved_paisa=total_saved,
            remaining_paisa=goal.target_amount_paisa - total_saved,
            progress_pct=self._pct(total_saved, goal.target_amount_paisa),
            days_remaining=self._days_remaining(goal),
            is_completed=goal.is_completed,
            created_at=goal.created_at,
            updated_at=goal.updated_at,
        )

    def _build_contrib_response(self, contrib: GoalContribution) -> ContributionResponse:
        return ContributionResponse(
            id=contrib.id,
            goal_id=contrib.goal_id,
            amount_paisa=contrib.amount_paisa,
            date=contrib.date,
            account_id=contrib.account_id,
            transaction_id=contrib.transaction_id,
            created_at=contrib.created_at,
            updated_at=contrib.updated_at,
        )

    # ------------------------------------------------------------------
    # Goal CRUD
    # ------------------------------------------------------------------

    def create_goal(
        self,
        user: User,
        name: str,
        target_amount_paisa: int,
        target_date: Optional[date] = None,
    ) -> GoalResponse:
        if user.tier == "free":
            count = self.db.execute(
                select(func.count()).select_from(SavingsGoal).where(
                    SavingsGoal.user_id == user.id
                )
            ).scalar_one()
            if count >= _FREE_TIER_GOAL_LIMIT:
                raise FreeTierLimitError("savings goals")

        goal = SavingsGoal(
            user_id=user.id,
            name=name,
            target_amount_paisa=target_amount_paisa,
            target_date=target_date,
        )
        self.db.add(goal)
        self.db.commit()
        self.db.refresh(goal)
        return self._build_response(goal)

    def list_goals(self, user: User) -> list[GoalResponse]:
        goals = list(
            self.db.execute(
                select(SavingsGoal)
                .where(SavingsGoal.user_id == user.id)
                .order_by(SavingsGoal.created_at.asc())
            ).scalars()
        )
        return [self._build_response(g) for g in goals]

    def get_goal(self, user: User, goal_id: uuid.UUID) -> GoalResponse:
        goal = self._get_goal(user.id, goal_id)
        return self._build_response(goal)

    def update_goal(self, user: User, goal_id: uuid.UUID, **fields) -> GoalResponse:
        goal = self._get_goal(user.id, goal_id)
        for attr, value in fields.items():
            setattr(goal, attr, value)
        self.db.commit()
        self.db.refresh(goal)
        return self._build_response(goal)

    def delete_goal(self, user: User, goal_id: uuid.UUID) -> None:
        """FC-010 point 6: SC transactions remain on accounts; contributions are cascade-deleted."""
        goal = self._get_goal(user.id, goal_id)
        # Unlink transaction references BEFORE cascade-deleting contributions,
        # so the SC transactions are not deleted with the contributions.
        # (The DB cascade only deletes contribution rows, not transactions.)
        # We just need to clear the transaction_id pointers so the SC transactions
        # become regular unprotected transactions after the goal is gone.
        self.db.execute(
            sa_update(GoalContribution)
            .where(GoalContribution.goal_id == goal.id)
            .values(transaction_id=None)
        )
        self.db.delete(goal)
        self.db.commit()

    def mark_complete(self, user: User, goal_id: uuid.UUID) -> GoalResponse:
        goal = self._get_goal(user.id, goal_id)
        goal.is_completed = True
        self.db.commit()
        self.db.refresh(goal)
        return self._build_response(goal)

    # ------------------------------------------------------------------
    # Contributions
    # ------------------------------------------------------------------

    def add_contribution(
        self,
        user: User,
        goal_id: uuid.UUID,
        amount_paisa: int,
        tx_date: date,
        account_id: Optional[uuid.UUID] = None,
    ) -> ContributionResponse:
        goal = self._get_goal(user.id, goal_id)

        if account_id is not None:
            self._get_account(user.id, account_id)

        contrib = GoalContribution(
            goal_id=goal.id,
            user_id=user.id,
            amount_paisa=amount_paisa,
            date=tx_date,
            account_id=account_id,
        )
        self.db.add(contrib)
        self.db.flush()  # populate contrib.id before creating linked transaction

        if account_id is not None:
            # FC-010 point 2: auto-create expense transaction of category "Savings Contribution"
            sc_cat_id = self._get_sc_cat_id()
            txn = Transaction(
                user_id=user.id,
                account_id=account_id,
                category_id=sc_cat_id,
                date=tx_date,
                type="expense",
                amount_paisa=amount_paisa,
                is_transfer=False,
            )
            self.db.add(txn)
            self.db.flush()
            contrib.transaction_id = txn.id

        self.db.commit()
        self.db.refresh(contrib)
        return self._build_contrib_response(contrib)

    def list_contributions(
        self, user: User, goal_id: uuid.UUID
    ) -> list[ContributionResponse]:
        self._get_goal(user.id, goal_id)
        contribs = list(
            self.db.execute(
                select(GoalContribution)
                .where(
                    GoalContribution.goal_id == goal_id,
                    GoalContribution.user_id == user.id,
                )
                .order_by(GoalContribution.date.asc(), GoalContribution.created_at.asc())
            ).scalars()
        )
        return [self._build_contrib_response(c) for c in contribs]

    def delete_contribution(
        self, user: User, goal_id: uuid.UUID, contrib_id: uuid.UUID
    ) -> None:
        """FC-010 point 7: atomically delete the linked SC transaction (if any) and the contribution."""
        contrib = self._get_contribution(user.id, goal_id, contrib_id)

        if contrib.transaction_id is not None:
            txn = self.db.execute(
                select(Transaction).where(Transaction.id == contrib.transaction_id)
            ).scalar_one_or_none()
            if txn is not None:
                self.db.delete(txn)

        self.db.delete(contrib)
        self.db.commit()
