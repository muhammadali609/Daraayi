import base64
import json
import uuid
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import (
    AccountNotFoundError,
    CategoryNotFoundError,
    CategoryTypeMismatchError,
    DuplicateIdempotencyKeyError,
    FreeTierHistoryLimitError,
    GoalSCTransactionProtectedError,
    SameAccountTransferError,
    TransactionNotFoundError,
    TransferEditNotAllowedError,
)
from app.models.account import Account
from app.models.category import (
    SC_CATEGORY_NAME as _SC_CATEGORY_NAME,
    TRANSFER_EXPENSE_CATEGORY,
    TRANSFER_INCOME_CATEGORY,
    Category,
)
from app.models.transaction import Transaction
from app.models.user import User

_PAGE_SIZE = 50
_FREE_TIER_HISTORY_MONTHS = 6
_IDEMPOTENCY_WINDOW_HOURS = 24
_MIN_DATE = date(2000, 1, 1)
_MAX_AMOUNT_PAISA = 1_000_000_000


def _encode_cursor(txn: Transaction) -> str:
    payload = json.dumps({"date": txn.date.isoformat(), "id": str(txn.id)})
    return base64.urlsafe_b64encode(payload.encode()).decode()


def _decode_cursor(cursor: str) -> Optional[tuple[date, str]]:
    try:
        payload = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
        return date.fromisoformat(payload["date"]), payload["id"]
    except Exception:
        return None


class TransactionService:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get_account_for_user(self, user_id: uuid.UUID, account_id: uuid.UUID) -> Account:
        account = self.db.execute(
            select(Account).where(Account.id == account_id, Account.user_id == user_id)
        ).scalar_one_or_none()
        if not account:
            raise AccountNotFoundError()
        return account

    def _get_category(self, category_id: uuid.UUID) -> Category:
        cat = self.db.execute(
            select(Category).where(Category.id == category_id)
        ).scalar_one_or_none()
        if not cat:
            raise CategoryNotFoundError()
        return cat

    def _get_transfer_category(self, type_: str) -> Category:
        name = TRANSFER_EXPENSE_CATEGORY if type_ == "expense" else TRANSFER_INCOME_CATEGORY
        return self.db.execute(
            select(Category).where(Category.name == name)
        ).scalar_one()

    def _get_transaction_for_user(
        self, user_id: uuid.UUID, tx_id: uuid.UUID
    ) -> Transaction:
        txn = self.db.execute(
            select(Transaction).where(
                Transaction.id == tx_id, Transaction.user_id == user_id
            )
        ).scalar_one_or_none()
        if not txn:
            raise TransactionNotFoundError()
        return txn

    def _check_sc_protection(self, tx_id: uuid.UUID) -> None:
        """FC-010 point 8: raise if this transaction was auto-created for a goal contribution."""
        from app.models.goal_contribution import GoalContribution
        result = self.db.execute(
            select(GoalContribution.id).where(GoalContribution.transaction_id == tx_id)
        ).scalar_one_or_none()
        if result is not None:
            raise GoalSCTransactionProtectedError()

    def _check_idempotency(
        self, user_id: uuid.UUID, idempotency_key: str
    ) -> None:
        cutoff = datetime.utcnow() - timedelta(hours=_IDEMPOTENCY_WINDOW_HOURS)
        existing = self.db.execute(
            select(Transaction).where(
                Transaction.idempotency_key == idempotency_key,
                Transaction.user_id == user_id,
                Transaction.created_at >= cutoff,
            )
        ).scalar_one_or_none()
        if existing:
            raise DuplicateIdempotencyKeyError()

    def _validate_date(self, tx_date: date) -> None:
        today = date.today()
        if tx_date < _MIN_DATE:
            from fastapi import HTTPException, status
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"code": "invalid_date", "message": "Date must not be before 1 January 2000."},
            )
        if tx_date > today + timedelta(days=1):
            from fastapi import HTTPException, status
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"code": "invalid_date", "message": "Date must not be more than 1 day in the future."},
            )

    # ------------------------------------------------------------------
    # Category listing
    # ------------------------------------------------------------------

    def list_categories(self) -> list[Category]:
        return list(
            self.db.execute(
                select(Category)
                .where(
                    Category.is_transfer_category == False,  # noqa: E712
                    Category.name != _SC_CATEGORY_NAME,
                )
                .order_by(Category.type.asc(), Category.name.asc())
            ).scalars()
        )

    # ------------------------------------------------------------------
    # Transaction CRUD
    # ------------------------------------------------------------------

    def create_transaction(
        self,
        user: User,
        account_id: uuid.UUID,
        category_id: uuid.UUID,
        tx_date: date,
        type_: str,
        amount_paisa: int,
        description: Optional[str] = None,
        notes: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Transaction:
        if idempotency_key:
            self._check_idempotency(user.id, idempotency_key)

        self._validate_date(tx_date)
        self._get_account_for_user(user.id, account_id)

        category = self._get_category(category_id)
        if category.type != type_:
            raise CategoryTypeMismatchError()

        txn = Transaction(
            user_id=user.id,
            account_id=account_id,
            category_id=category_id,
            date=tx_date,
            type=type_,
            amount_paisa=amount_paisa,
            description=description,
            notes=notes,
            is_transfer=False,
            idempotency_key=idempotency_key,
        )
        self.db.add(txn)
        self.db.commit()
        self.db.refresh(txn)
        return txn

    def list_transactions(
        self,
        user: User,
        account_ids: Optional[list[uuid.UUID]] = None,
        category_ids: Optional[list[uuid.UUID]] = None,
        type_filter: Optional[str] = None,
        from_date: Optional[date] = None,
        to_date: Optional[date] = None,
        sort_order: str = "desc",
        cursor: Optional[str] = None,
    ) -> tuple[list[Transaction], Optional[str], int]:
        base_q = select(Transaction).where(Transaction.user_id == user.id)

        # FR-040 / SUB-003: free tier — restrict to last 6 calendar months.
        if user.tier == "free":
            today = date.today()
            cutoff_month = today.month - _FREE_TIER_HISTORY_MONTHS
            cutoff_year = today.year
            while cutoff_month <= 0:
                cutoff_month += 12
                cutoff_year -= 1
            free_cutoff = date(cutoff_year, cutoff_month, 1)
            # SUB-003: explicit from_date before the cutoff → HTTP 403.
            if from_date is not None and from_date < free_cutoff:
                raise FreeTierHistoryLimitError()
            # No explicit from_date → silently apply the cutoff.
            if from_date is None:
                from_date = free_cutoff

        if account_ids:
            base_q = base_q.where(Transaction.account_id.in_(account_ids))
        if category_ids:
            base_q = base_q.where(Transaction.category_id.in_(category_ids))
        if type_filter:
            base_q = base_q.where(Transaction.type == type_filter)
        if from_date:
            base_q = base_q.where(Transaction.date >= from_date)
        if to_date:
            base_q = base_q.where(Transaction.date <= to_date)

        # Count total matching records before cursor
        from sqlalchemy import func
        count_q = select(func.count()).select_from(base_q.subquery())
        total_count = self.db.execute(count_q).scalar_one()

        # Apply sort
        if sort_order == "asc":
            order_expr = [Transaction.date.asc(), Transaction.id.asc()]
        else:
            order_expr = [Transaction.date.desc(), Transaction.id.desc()]

        # Apply cursor for next-page navigation
        if cursor:
            decoded = _decode_cursor(cursor)
            if decoded:
                cursor_date, cursor_id_str = decoded
                if sort_order == "asc":
                    base_q = base_q.where(
                        or_(
                            Transaction.date > cursor_date,
                            and_(
                                Transaction.date == cursor_date,
                                Transaction.id > uuid.UUID(cursor_id_str),
                            ),
                        )
                    )
                else:
                    base_q = base_q.where(
                        or_(
                            Transaction.date < cursor_date,
                            and_(
                                Transaction.date == cursor_date,
                                Transaction.id < uuid.UUID(cursor_id_str),
                            ),
                        )
                    )

        rows = list(
            self.db.execute(
                base_q.order_by(*order_expr).limit(_PAGE_SIZE + 1)
            ).scalars()
        )

        has_more = len(rows) > _PAGE_SIZE
        rows = rows[:_PAGE_SIZE]

        next_cursor = _encode_cursor(rows[-1]) if has_more and rows else None
        return rows, next_cursor, total_count

    def get_transaction(self, user_id: uuid.UUID, tx_id: uuid.UUID) -> Transaction:
        return self._get_transaction_for_user(user_id, tx_id)

    def update_transaction(
        self, user_id: uuid.UUID, tx_id: uuid.UUID, **fields
    ) -> Transaction:
        txn = self._get_transaction_for_user(user_id, tx_id)

        # FC-010 point 8: auto-created SC transactions cannot be directly edited.
        self._check_sc_protection(txn.id)

        # Transfer legs: only description and notes may be edited.
        if txn.is_transfer:
            restricted = {"amount_paisa", "date", "account_id", "category_id", "type"}
            if any(k in fields for k in restricted):
                raise TransferEditNotAllowedError()

        if "account_id" in fields:
            self._get_account_for_user(user_id, fields["account_id"])

        final_type = fields.get("type", txn.type)
        final_category_id = fields.get("category_id", txn.category_id)
        if "category_id" in fields or "type" in fields:
            category = self._get_category(uuid.UUID(str(final_category_id)))
            if category.type != final_type:
                raise CategoryTypeMismatchError()

        if "date" in fields:
            self._validate_date(fields["date"])

        for attr, value in fields.items():
            setattr(txn, attr, value)
        self.db.commit()
        self.db.refresh(txn)
        return txn

    def delete_transaction(self, user_id: uuid.UUID, tx_id: uuid.UUID) -> None:
        txn = self._get_transaction_for_user(user_id, tx_id)

        # FC-010 point 8: auto-created SC transactions cannot be directly deleted.
        self._check_sc_protection(txn.id)

        if txn.is_transfer and txn.transfer_pair_id is not None:
            # Delete both legs atomically.
            paired_legs = list(
                self.db.execute(
                    select(Transaction).where(
                        Transaction.transfer_pair_id == txn.transfer_pair_id,
                        Transaction.user_id == user_id,
                    )
                ).scalars()
            )
            for leg in paired_legs:
                self.db.delete(leg)
        else:
            self.db.delete(txn)

        self.db.commit()

    # ------------------------------------------------------------------
    # Transfer operations
    # ------------------------------------------------------------------

    def create_transfer(
        self,
        user: User,
        from_account_id: uuid.UUID,
        to_account_id: uuid.UUID,
        amount_paisa: int,
        tx_date: date,
        description: Optional[str] = None,
        notes: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> tuple[Transaction, Transaction]:
        if from_account_id == to_account_id:
            raise SameAccountTransferError()

        if idempotency_key:
            self._check_idempotency(user.id, idempotency_key)

        self._validate_date(tx_date)
        self._get_account_for_user(user.id, from_account_id)
        self._get_account_for_user(user.id, to_account_id)

        transfer_out_cat = self._get_transfer_category("expense")
        transfer_in_cat = self._get_transfer_category("income")

        pair_id = uuid.uuid4()

        source_leg = Transaction(
            user_id=user.id,
            account_id=from_account_id,
            category_id=transfer_out_cat.id,
            date=tx_date,
            type="expense",
            amount_paisa=amount_paisa,
            description=description,
            notes=notes,
            transfer_pair_id=pair_id,
            is_transfer=True,
            idempotency_key=idempotency_key,
        )
        dest_leg = Transaction(
            user_id=user.id,
            account_id=to_account_id,
            category_id=transfer_in_cat.id,
            date=tx_date,
            type="income",
            amount_paisa=amount_paisa,
            description=description,
            notes=notes,
            transfer_pair_id=pair_id,
            is_transfer=True,
            idempotency_key=None,
        )
        self.db.add(source_leg)
        self.db.add(dest_leg)
        self.db.commit()
        self.db.refresh(source_leg)
        self.db.refresh(dest_leg)
        return source_leg, dest_leg
