import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

EXPENSE_CATEGORIES = [
    "Food & Groceries",
    "Transport",
    "Utilities",
    "Healthcare",
    "Education",
    "Clothing & Apparel",
    "Entertainment & Leisure",
    "Rent / EMI",
    "Fuel",
    "Dining Out",
    "Mobile & Internet",
    "Insurance",
    "Household & Maintenance",
    "Zakat / Sadaqah",
    "Remittances Sent",
    "Shopping (Online/Retail)",
    "Personal Care",
    "Children & Family",
    "Subscriptions",
    "Savings Contribution",
    "Other Expense",
]

INCOME_CATEGORIES = [
    "Salary",
    "Business Income",
    "Freelance / Consulting",
    "Rental Income",
    "Remittances Received",
    "Gift / Inheritance",
    "Investment Return",
    "Other Income",
]

# System-reserved category for auto-created savings-contribution transactions (FC-010).
SC_CATEGORY_NAME = "Savings Contribution"

# Internal categories used for transfers; hidden from the public category list.
TRANSFER_EXPENSE_CATEGORY = "Transfer Out"
TRANSFER_INCOME_CATEGORY = "Transfer In"


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    type: Mapped[str] = mapped_column(String(10), nullable=False)  # 'income' | 'expense'
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_transfer_category: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )
