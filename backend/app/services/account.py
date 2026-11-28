import uuid
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AccountNotFoundError, FreeTierLimitError
from app.models.account import Account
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
        self.db.delete(account)
        self.db.commit()

    def compute_balance(self, account: Account) -> int:
        # FC-002: opening_balance + sum(income) - sum(expense)
        # Transactions not yet implemented; balance equals opening_balance_paisa.
        return account.opening_balance_paisa
