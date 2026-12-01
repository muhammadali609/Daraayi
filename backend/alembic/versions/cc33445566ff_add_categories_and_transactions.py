"""Add categories and transactions tables

Revision ID: cc33445566ff
Revises: bb22334455ee
Create Date: 2026-12-02

"""
import uuid
from datetime import datetime
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "cc33445566ff"
down_revision: Union[str, None] = "bb22334455ee"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_EXPENSE_CATEGORIES = [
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
    "Transfer Out",
]

_INCOME_CATEGORIES = [
    "Salary",
    "Business Income",
    "Freelance / Consulting",
    "Rental Income",
    "Remittances Received",
    "Gift / Inheritance",
    "Investment Return",
    "Other Income",
    "Transfer In",
]

_TRANSFER_CATEGORY_NAMES = {"Transfer Out", "Transfer In"}


def upgrade() -> None:
    op.create_table(
        "categories",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("type", sa.String(10), nullable=False),
        sa.Column("is_system", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("is_transfer_category", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "transactions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("type", sa.String(10), nullable=False),
        sa.Column("amount_paisa", sa.BigInteger(), nullable=False),
        sa.Column("description", sa.String(100), nullable=True),
        sa.Column("notes", sa.String(500), nullable=True),
        sa.Column("transfer_pair_id", sa.Uuid(), nullable=True),
        sa.Column("is_transfer", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("idempotency_key", sa.String(64), nullable=True, unique=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_transactions_user_id", "transactions", ["user_id"])
    op.create_index("ix_transactions_account_id", "transactions", ["account_id"])
    op.create_index("ix_transactions_date", "transactions", ["date"])
    op.create_index("ix_transactions_transfer_pair_id", "transactions", ["transfer_pair_id"])

    # Seed system categories
    now = datetime.utcnow().isoformat()
    rows = []
    for name in _EXPENSE_CATEGORIES:
        rows.append({
            "id": str(uuid.uuid4()),
            "name": name,
            "type": "expense",
            "is_system": True,
            "is_transfer_category": name in _TRANSFER_CATEGORY_NAMES,
            "created_at": now,
        })
    for name in _INCOME_CATEGORIES:
        rows.append({
            "id": str(uuid.uuid4()),
            "name": name,
            "type": "income",
            "is_system": True,
            "is_transfer_category": name in _TRANSFER_CATEGORY_NAMES,
            "created_at": now,
        })

    bind = op.get_bind()
    for row in rows:
        bind.execute(
            sa.text(
                "INSERT INTO categories (id, name, type, is_system, is_transfer_category, created_at) "
                "VALUES (:id, :name, :type, :is_system, :is_transfer_category, :created_at)"
            ),
            row,
        )


def downgrade() -> None:
    op.drop_index("ix_transactions_transfer_pair_id", table_name="transactions")
    op.drop_index("ix_transactions_date", table_name="transactions")
    op.drop_index("ix_transactions_account_id", table_name="transactions")
    op.drop_index("ix_transactions_user_id", table_name="transactions")
    op.drop_table("transactions")
    op.drop_table("categories")
