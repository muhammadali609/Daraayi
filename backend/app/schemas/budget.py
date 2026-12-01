import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from app.schemas.transaction import CategoryResponse


class BudgetCreateRequest(BaseModel):
    category_id: uuid.UUID
    period_year: int
    period_month: int
    limit_paisa: int

    @field_validator("period_year")
    @classmethod
    def validate_year(cls, v: int) -> int:
        if not (2000 <= v <= 2100):
            raise ValueError("Year must be between 2000 and 2100.")
        return v

    @field_validator("period_month")
    @classmethod
    def validate_month(cls, v: int) -> int:
        if not (1 <= v <= 12):
            raise ValueError("Month must be between 1 and 12.")
        return v

    @field_validator("limit_paisa")
    @classmethod
    def validate_limit(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("Limit must be a positive integer (paisa).")
        return v


class BudgetUpdateRequest(BaseModel):
    limit_paisa: int

    @field_validator("limit_paisa")
    @classmethod
    def validate_limit(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("Limit must be a positive integer (paisa).")
        return v


class BudgetResponse(BaseModel):
    id: uuid.UUID
    category: CategoryResponse
    period_year: int
    period_month: int
    limit_paisa: int
    spent_paisa: int
    remaining_paisa: int
    percentage_spent: float
    is_over_budget: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BudgetAlertResponse(BaseModel):
    id: uuid.UUID
    budget_id: uuid.UUID
    period_year: int
    period_month: int
    threshold: str
    is_read: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
