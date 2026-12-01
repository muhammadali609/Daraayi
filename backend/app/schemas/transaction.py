import uuid
from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

_MAX_AMOUNT_PAISA = 1_000_000_000  # 10 crore PKR = 10,00,00,000 PKR
_INT64_MIN = -(2**63)
_INT64_MAX = 2**63 - 1


class TransactionType(str, Enum):
    income = "income"
    expense = "expense"


class TransactionCreateRequest(BaseModel):
    account_id: uuid.UUID
    category_id: uuid.UUID
    date: date
    type: TransactionType
    amount_paisa: int = Field(..., gt=0, le=_MAX_AMOUNT_PAISA)
    description: Optional[str] = Field(default=None, max_length=100)
    notes: Optional[str] = Field(default=None, max_length=500)


class TransactionUpdateRequest(BaseModel):
    account_id: Optional[uuid.UUID] = None
    category_id: Optional[uuid.UUID] = None
    date: Optional[date] = None
    type: Optional[TransactionType] = None
    amount_paisa: Optional[int] = Field(default=None, gt=0, le=_MAX_AMOUNT_PAISA)
    description: Optional[str] = Field(default=None, max_length=100)
    notes: Optional[str] = Field(default=None, max_length=500)


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    type: str


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    account_id: uuid.UUID
    category: CategoryResponse
    date: date
    type: str
    amount_paisa: int
    description: Optional[str]
    notes: Optional[str]
    is_transfer: bool
    transfer_pair_id: Optional[uuid.UUID]
    created_at: datetime
    updated_at: datetime


class TransactionListResponse(BaseModel):
    data: list[TransactionResponse]
    cursor: Optional[str]
    total_count: int


class TransferCreateRequest(BaseModel):
    from_account_id: uuid.UUID
    to_account_id: uuid.UUID
    amount_paisa: int = Field(..., gt=0, le=_MAX_AMOUNT_PAISA)
    date: date
    description: Optional[str] = Field(default=None, max_length=100)
    notes: Optional[str] = Field(default=None, max_length=500)
