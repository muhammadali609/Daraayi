import uuid
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Header, Query, status

from app.api.deps import get_budget_service, get_current_user, get_transaction_service
from app.models.category import Category
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.transaction import (
    CategoryResponse,
    TransactionCreateRequest,
    TransactionListResponse,
    TransactionResponse,
    TransactionUpdateRequest,
    TransferCreateRequest,
)
from app.services.budget import BudgetService
from app.services.transaction import TransactionService

router = APIRouter()


def _tx_to_response(txn: Transaction, category: Category) -> TransactionResponse:
    return TransactionResponse(
        id=txn.id,
        account_id=txn.account_id,
        category=CategoryResponse(id=category.id, name=category.name, type=category.type),
        date=txn.date,
        type=txn.type,
        amount_paisa=txn.amount_paisa,
        description=txn.description,
        notes=txn.notes,
        is_transfer=txn.is_transfer,
        transfer_pair_id=txn.transfer_pair_id,
        created_at=txn.created_at,
        updated_at=txn.updated_at,
    )


def _resolve_category(txn: Transaction, service: TransactionService) -> Category:
    return service._get_category(txn.category_id)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=TransactionResponse)
def create_transaction(
    payload: TransactionCreateRequest,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    tx_service: TransactionService = Depends(get_transaction_service),
    budget_service: BudgetService = Depends(get_budget_service),
) -> TransactionResponse:
    txn = tx_service.create_transaction(
        user=current_user,
        account_id=payload.account_id,
        category_id=payload.category_id,
        tx_date=payload.date,
        type_=payload.type.value,
        amount_paisa=payload.amount_paisa,
        description=payload.description,
        notes=payload.notes,
        idempotency_key=idempotency_key,
    )
    if txn.type == "expense" and not txn.is_transfer:
        budget_service.evaluate_alerts(current_user, txn.category_id, txn.date.year, txn.date.month)
    return _tx_to_response(txn, _resolve_category(txn, tx_service))


@router.get("", response_model=TransactionListResponse)
def list_transactions(
    account_id: Optional[list[uuid.UUID]] = Query(default=None),
    category_id: Optional[list[uuid.UUID]] = Query(default=None),
    type: Optional[str] = Query(default=None),
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    sort: str = Query(default="desc"),
    cursor: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    tx_service: TransactionService = Depends(get_transaction_service),
) -> TransactionListResponse:
    txns, next_cursor, total_count = tx_service.list_transactions(
        user=current_user,
        account_ids=account_id,
        category_ids=category_id,
        type_filter=type,
        from_date=from_date,
        to_date=to_date,
        sort_order=sort if sort in ("asc", "desc") else "desc",
        cursor=cursor,
    )
    data = [_tx_to_response(t, _resolve_category(t, tx_service)) for t in txns]
    return TransactionListResponse(data=data, cursor=next_cursor, total_count=total_count)


@router.get("/categories", response_model=list[CategoryResponse])
def list_categories(
    current_user: User = Depends(get_current_user),
    tx_service: TransactionService = Depends(get_transaction_service),
) -> list[CategoryResponse]:
    cats = tx_service.list_categories()
    return [CategoryResponse(id=c.id, name=c.name, type=c.type) for c in cats]


@router.post(
    "/transfers",
    status_code=status.HTTP_201_CREATED,
    response_model=TransactionResponse,
)
def create_transfer(
    payload: TransferCreateRequest,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    tx_service: TransactionService = Depends(get_transaction_service),
) -> TransactionResponse:
    source_leg, _dest_leg = tx_service.create_transfer(
        user=current_user,
        from_account_id=payload.from_account_id,
        to_account_id=payload.to_account_id,
        amount_paisa=payload.amount_paisa,
        tx_date=payload.date,
        description=payload.description,
        notes=payload.notes,
        idempotency_key=idempotency_key,
    )
    return _tx_to_response(source_leg, _resolve_category(source_leg, tx_service))


@router.get("/{transaction_id}", response_model=TransactionResponse)
def get_transaction(
    transaction_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    tx_service: TransactionService = Depends(get_transaction_service),
) -> TransactionResponse:
    txn = tx_service.get_transaction(current_user.id, transaction_id)
    return _tx_to_response(txn, _resolve_category(txn, tx_service))


@router.patch("/{transaction_id}", response_model=TransactionResponse)
def update_transaction(
    transaction_id: uuid.UUID,
    payload: TransactionUpdateRequest,
    current_user: User = Depends(get_current_user),
    tx_service: TransactionService = Depends(get_transaction_service),
    budget_service: BudgetService = Depends(get_budget_service),
) -> TransactionResponse:
    # Capture pre-update state for alert evaluation
    old_txn = tx_service.get_transaction(current_user.id, transaction_id)
    old_category_id = old_txn.category_id
    old_year, old_month = old_txn.date.year, old_txn.date.month

    update_data = payload.model_dump(exclude_unset=True)
    if "type" in update_data:
        update_data["type"] = update_data["type"].value
    txn = tx_service.update_transaction(current_user.id, transaction_id, **update_data)

    if txn.type == "expense" and not txn.is_transfer:
        budget_service.evaluate_alerts(current_user, txn.category_id, txn.date.year, txn.date.month)
    if old_category_id != txn.category_id or old_year != txn.date.year or old_month != txn.date.month:
        if old_txn.type == "expense" and not old_txn.is_transfer:
            budget_service.evaluate_alerts(current_user, old_category_id, old_year, old_month)

    return _tx_to_response(txn, _resolve_category(txn, tx_service))


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(
    transaction_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    tx_service: TransactionService = Depends(get_transaction_service),
    budget_service: BudgetService = Depends(get_budget_service),
) -> None:
    txn = tx_service.get_transaction(current_user.id, transaction_id)
    category_id = txn.category_id
    year, month = txn.date.year, txn.date.month
    was_expense_non_transfer = txn.type == "expense" and not txn.is_transfer
    tx_service.delete_transaction(current_user.id, transaction_id)
    if was_expense_non_transfer:
        budget_service.evaluate_alerts(current_user, category_id, year, month)
