import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import get_account_service, get_current_user
from app.models.account import Account
from app.models.user import User
from app.schemas.account import AccountCreateRequest, AccountResponse, AccountUpdateRequest
from app.services.account import AccountService

router = APIRouter()


def _to_response(account: Account, service: AccountService) -> AccountResponse:
    return AccountResponse(
        id=account.id,
        name=account.name,
        type=account.type,
        opening_balance_paisa=account.opening_balance_paisa,
        current_balance_paisa=service.compute_balance(account),
        colour_label=account.colour_label,
        created_at=account.created_at,
        updated_at=account.updated_at,
    )


@router.post("", status_code=status.HTTP_201_CREATED, response_model=AccountResponse)
def create_account(
    payload: AccountCreateRequest,
    current_user: User = Depends(get_current_user),
    account_service: AccountService = Depends(get_account_service),
) -> AccountResponse:
    account = account_service.create_account(
        user=current_user,
        name=payload.name,
        account_type=payload.type.value,
        opening_balance_paisa=payload.opening_balance_paisa,
        colour_label=payload.colour_label,
    )
    return _to_response(account, account_service)


@router.get("", response_model=list[AccountResponse])
def list_accounts(
    current_user: User = Depends(get_current_user),
    account_service: AccountService = Depends(get_account_service),
) -> list[AccountResponse]:
    accounts = account_service.list_accounts(current_user.id)
    return [_to_response(a, account_service) for a in accounts]


@router.get("/{account_id}", response_model=AccountResponse)
def get_account(
    account_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    account_service: AccountService = Depends(get_account_service),
) -> AccountResponse:
    account = account_service.get_account(current_user.id, account_id)
    return _to_response(account, account_service)


@router.patch("/{account_id}", response_model=AccountResponse)
def update_account(
    account_id: uuid.UUID,
    payload: AccountUpdateRequest,
    current_user: User = Depends(get_current_user),
    account_service: AccountService = Depends(get_account_service),
) -> AccountResponse:
    update_data = payload.model_dump(exclude_unset=True)
    account = account_service.update_account(
        user_id=current_user.id,
        account_id=account_id,
        **update_data,
    )
    return _to_response(account, account_service)


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    account_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    account_service: AccountService = Depends(get_account_service),
) -> None:
    account_service.delete_account(current_user.id, account_id)
