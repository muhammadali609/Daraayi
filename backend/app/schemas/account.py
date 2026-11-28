import uuid
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

_INT64_MAX = 9_223_372_036_854_775_807
_INT64_MIN = -9_223_372_036_854_775_808


class AccountType(str, Enum):
    bank_account = "bank_account"
    credit_card = "credit_card"
    cash = "cash"
    mobile_wallet = "mobile_wallet"
    savings_account = "savings_account"


class AccountCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)
    type: AccountType
    opening_balance_paisa: int = Field(
        default=0,
        ge=_INT64_MIN,
        le=_INT64_MAX,
    )
    colour_label: Optional[str] = Field(default=None, max_length=50)


class AccountUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    colour_label: Optional[str] = Field(default=None, max_length=50)


class AccountResponse(BaseModel):
    id: uuid.UUID
    name: str
    type: str
    opening_balance_paisa: int
    current_balance_paisa: int
    colour_label: Optional[str]
    created_at: datetime
    updated_at: datetime
