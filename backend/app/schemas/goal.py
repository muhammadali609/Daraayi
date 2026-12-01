import uuid
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

_MAX_AMOUNT_PAISA = 1_000_000_000  # 10 crore PKR


class GoalCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)
    target_amount_paisa: int = Field(..., gt=0, le=_MAX_AMOUNT_PAISA)
    target_date: Optional[date] = None


class GoalUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    target_amount_paisa: Optional[int] = Field(default=None, gt=0, le=_MAX_AMOUNT_PAISA)
    target_date: Optional[date] = None


class GoalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    target_amount_paisa: int
    target_date: Optional[date]
    total_saved_paisa: int
    remaining_paisa: int
    progress_pct: float
    days_remaining: Optional[int]
    is_completed: bool
    created_at: datetime
    updated_at: datetime


class ContributionCreate(BaseModel):
    amount_paisa: int = Field(..., gt=0, le=_MAX_AMOUNT_PAISA)
    date: date
    account_id: Optional[uuid.UUID] = None


class ContributionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    goal_id: uuid.UUID
    amount_paisa: int
    date: date
    account_id: Optional[uuid.UUID]
    transaction_id: Optional[uuid.UUID]
    created_at: datetime
    updated_at: datetime
