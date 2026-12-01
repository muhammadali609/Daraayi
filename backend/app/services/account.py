import uuid
from typing import Optional

from sqlalchemy import delete, func, select, update as sa_update
from sqlalchemy.orm import Session

from app.core.exceptions import AccountNotFoundError, FreeTierLimitError
from app.models.account import Account
from app.models.goal_contribution import GoalContribution
from app.models.transaction import Transaction
from app.models.user import User

_FREE_TIER_ACCOUNT_LIMIT = 3


class AccountService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_account(
        self,
        user: User,
        name: str,
        account_type: str,
        opening_balance_paisa: int = 0,
        colour_label: Optional[str] = None,
    ) -> Account:
        if user.tier == "free":
            count = self.db.execute(
                select(func.count()).select_from(Account).where(Account.user_id == user.id)
            ).scalar_one()
            if count >= _FREE_TIER_ACCOUNT_LIMIT:
                raise FreeTierLimitError("financial accounts")

        account = Account(
            user_id=user.id,
            name=name,
            type=account_type,
            opening_balance_paisa=opening_balance_paisa,
            colour_label=colour_label,
        )
        self.db.add(account)
        self.db.commit()
        self.db.refresh(account)
        return account

    def list_accounts(self, user_id: uuid.UUID) -> list[Account]:
        return list(
            self.db.execute(
                select(Account)
                .where(Account.user_id == user_id)
                .order_by(Account.created_at.asc())
            ).scalars()
        )

    def get_account(self, user_id: uuid.UUID, account_id: uuid.UUID) -> Account:
        account = self.db.execute(
            select(Account).where(Account.id == account_id, Account.user_id == user_id)
        ).scalar_one_or_none()
        if not account:
            raise AccountNotFoundError()
        return account

    def update_account(self, user_id: uuid.UUID, account_id: uuid.UUID, **fields) -> Account:
        account = self.get_account(user_id, account_id)
        for attr, value in fields.items():
            setattr(account, attr, value)
        self.db.commit()
        self.db.refresh(account)
        return account

    def delete_account(self, user_id: uuid.UUID, account_id: uuid.UUID) -> None:
        account = self.get_account(user_id, account_id)

        # FR-026 / FC-010: Before cascade-deleting this account's transactions, clear
        # any goal contribution references that point to those transactions or this account.
        # This prevents FK violations and ensures no contribution retains a stale reference.
        tx_ids = list(
            self.db.execute(
                select(Transaction.id).where(Transaction.account_id == account.id)
            ).scalars()
        )
        if tx_ids:
            self.db.execute(
                sa_update(GoalContribution)
                .where(GoalContribution.transaction_id.in_(tx_ids))
                .values(transaction_id=None, account_id=None)
            )
        # Clear account_id on contributions not caught by the transaction_id sweep
        # (i.e. contributions where account was linked but no auto-SC transaction existed).
        self.db.execute(
            sa_update(GoalContribution)
            .where(GoalContribution.account_id == account.id)
            .values(account_id=None)
        )

        # Cleanup orphaned transfer legs on other accounts before CASCADE deletes this account's legs.
        pair_ids = list(
            self.db.execute(
                select(Transaction.transfer_pair_id).where(
                    Transaction.account_id == account.id,
                    Transaction.transfer_pair_id.is_not(None),
                )
            ).scalars()
        )
        if pair_ids:
            self.db.execute(
                delete(Transaction).where(
                    Transaction.transfer_pair_id.in_(pair_ids),
                    Transaction.account_id != account.id,
                )
            )

        self.db.delete(account)
        self.db.commit()

    def compute_balance(self, account: Account) -> int:
        # FC-002: opening_balance_paisa + Σ(income) − Σ(expense), all transactions, no date limit.
        income = self.db.execute(
            select(func.coalesce(func.sum(Transaction.amount_paisa), 0)).where(
                Transaction.account_id == account.id,
                Transaction.type == "income",
            )
        ).scalar_one()

        expense = self.db.execute(
            select(func.coalesce(func.sum(Transaction.amount_paisa), 0)).where(
                Transaction.account_id == account.id,
                Transaction.type == "expense",
            )
        ).scalar_one()

        return account.opening_balance_paisa + income - expense
