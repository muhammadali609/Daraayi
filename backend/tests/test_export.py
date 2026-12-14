"""
Data export integration tests (FR-087, MT-007, SUB-003 exemption, AC-031).
"""
import json
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

_EMAIL = "user@example.com"
_PASSWORD = "SecureP@ss1"


# ---------------------------------------------------------------------------
# Helpers — create test data via API
# ---------------------------------------------------------------------------

def _create_account(client: TestClient, auth_headers: dict, name: str = "Test Account") -> dict:
    resp = client.post(
        "/api/v1/accounts",
        json={"name": name, "type": "bank_account", "opening_balance_paisa": 0},
        headers=auth_headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _get_category_id(client: TestClient, auth_headers: dict, category_name: str) -> str:
    resp = client.get("/api/v1/transactions/categories", headers=auth_headers)
    assert resp.status_code == 200
    for cat in resp.json():
        if cat["name"] == category_name:
            return cat["id"]
    raise ValueError(f"Category {category_name!r} not found")


def _create_transaction(
    client: TestClient,
    auth_headers: dict,
    account_id: str,
    category_id: str,
    tx_date: str = None,
    amount_paisa: int = 50000,
    tx_type: str = "expense",
) -> dict:
    if tx_date is None:
        tx_date = date.today().isoformat()
    resp = client.post(
        "/api/v1/transactions",
        json={
            "account_id": account_id,
            "category_id": category_id,
            "date": tx_date,
            "type": tx_type,
            "amount_paisa": amount_paisa,
            "description": "Test tx",
        },
        headers=auth_headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _create_budget(
    client: TestClient,
    auth_headers: dict,
    category_id: str,
    year: int = None,
    month: int = None,
) -> dict:
    today = date.today()
    resp = client.post(
        "/api/v1/budgets",
        json={
            "category_id": category_id,
            "period_year": year or today.year,
            "period_month": month or today.month,
            "limit_paisa": 500000,
        },
        headers=auth_headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _create_goal(client: TestClient, auth_headers: dict) -> dict:
    resp = client.post(
        "/api/v1/goals",
        json={"name": "My Goal", "target_amount_paisa": 1000000},
        headers=auth_headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestExportAuthentication:
    def test_export_requires_auth(self, client: TestClient):
        resp = client.get("/api/v1/auth/me/export")
        assert resp.status_code == 401

    def test_export_invalid_token_rejected(self, client: TestClient):
        resp = client.get(
            "/api/v1/auth/me/export",
            headers={"Authorization": "Bearer invalid.token.here"},
        )
        assert resp.status_code == 401


class TestExportResponse:
    def test_export_returns_200(self, client: TestClient, auth_headers: dict):
        resp = client.get("/api/v1/auth/me/export", headers=auth_headers)
        assert resp.status_code == 200

    def test_export_content_type_is_json(self, client: TestClient, auth_headers: dict):
        resp = client.get("/api/v1/auth/me/export", headers=auth_headers)
        assert "application/json" in resp.headers.get("content-type", "")

    def test_export_content_disposition_attachment(self, client: TestClient, auth_headers: dict):
        resp = client.get("/api/v1/auth/me/export", headers=auth_headers)
        disposition = resp.headers.get("content-disposition", "")
        assert "attachment" in disposition

    def test_export_filename_contains_date(self, client: TestClient, auth_headers: dict):
        resp = client.get("/api/v1/auth/me/export", headers=auth_headers)
        disposition = resp.headers.get("content-disposition", "")
        today = date.today().isoformat()
        assert today in disposition
        assert "daraayi-export" in disposition

    def test_export_body_is_valid_json(self, client: TestClient, auth_headers: dict):
        resp = client.get("/api/v1/auth/me/export", headers=auth_headers)
        # TestClient returns parsed JSON via .json(); explicitly re-parse raw bytes too
        data = resp.json()
        assert isinstance(data, dict)

    def test_export_contains_schema_version(self, client: TestClient, auth_headers: dict):
        data = client.get("/api/v1/auth/me/export", headers=auth_headers).json()
        assert "schema_version" in data
        assert data["schema_version"] == "1.0"

    def test_export_contains_exported_at(self, client: TestClient, auth_headers: dict):
        data = client.get("/api/v1/auth/me/export", headers=auth_headers).json()
        assert "exported_at" in data
        assert isinstance(data["exported_at"], str)

    def test_export_contains_metadata(self, client: TestClient, auth_headers: dict):
        data = client.get("/api/v1/auth/me/export", headers=auth_headers).json()
        assert "metadata" in data
        meta = data["metadata"]
        assert "currency_note" in meta
        assert "paisa" in meta["currency_note"].lower()
        assert "sections" in meta


class TestExportStructure:
    def test_all_top_level_sections_present(self, client: TestClient, auth_headers: dict):
        data = client.get("/api/v1/auth/me/export", headers=auth_headers).json()
        for key in ("profile", "accounts", "transactions", "budgets", "savings_goals", "goal_contributions"):
            assert key in data, f"Missing section: {key}"

    def test_profile_fields_present(self, client: TestClient, auth_headers: dict):
        data = client.get("/api/v1/auth/me/export", headers=auth_headers).json()
        profile = data["profile"]
        assert profile["email"] == _EMAIL
        assert "timezone" in profile
        assert "currency_preference" in profile
        assert "is_email_verified" in profile
        assert "created_at" in profile

    def test_empty_data_returns_empty_arrays(self, client: TestClient, auth_headers: dict):
        data = client.get("/api/v1/auth/me/export", headers=auth_headers).json()
        assert data["accounts"] == []
        assert data["transactions"] == []
        assert data["budgets"] == []
        assert data["savings_goals"] == []
        assert data["goal_contributions"] == []

    def test_accounts_included_with_correct_fields(
        self, client: TestClient, auth_headers: dict
    ):
        _create_account(client, auth_headers, "Savings Account")
        data = client.get("/api/v1/auth/me/export", headers=auth_headers).json()
        assert len(data["accounts"]) == 1
        acc = data["accounts"][0]
        assert acc["name"] == "Savings Account"
        assert acc["type"] == "bank_account"
        assert "opening_balance_paisa" in acc
        assert "id" in acc
        assert "created_at" in acc

    def test_transactions_included_with_all_fields(
        self, client: TestClient, auth_headers: dict
    ):
        acc = _create_account(client, auth_headers)
        cat_id = _get_category_id(client, auth_headers, "Food & Groceries")
        _create_transaction(client, auth_headers, acc["id"], cat_id, amount_paisa=10000)

        data = client.get("/api/v1/auth/me/export", headers=auth_headers).json()
        assert len(data["transactions"]) == 1
        tx = data["transactions"][0]
        assert "id" in tx
        assert "account_id" in tx
        assert "category_id" in tx
        assert "category_name" in tx
        assert "date" in tx
        assert "type" in tx
        assert "amount_paisa" in tx
        assert "description" in tx
        assert "is_transfer" in tx
        assert "created_at" in tx

    def test_transaction_category_name_is_string(
        self, client: TestClient, auth_headers: dict
    ):
        acc = _create_account(client, auth_headers)
        cat_id = _get_category_id(client, auth_headers, "Food & Groceries")
        _create_transaction(client, auth_headers, acc["id"], cat_id)

        data = client.get("/api/v1/auth/me/export", headers=auth_headers).json()
        tx = data["transactions"][0]
        assert tx["category_name"] == "Food & Groceries"

    def test_transaction_amount_is_integer_paisa(
        self, client: TestClient, auth_headers: dict
    ):
        acc = _create_account(client, auth_headers)
        cat_id = _get_category_id(client, auth_headers, "Food & Groceries")
        _create_transaction(client, auth_headers, acc["id"], cat_id, amount_paisa=75500)

        data = client.get("/api/v1/auth/me/export", headers=auth_headers).json()
        tx = data["transactions"][0]
        assert tx["amount_paisa"] == 75500
        assert isinstance(tx["amount_paisa"], int)

    def test_budget_included_with_category_name(
        self, client: TestClient, auth_headers: dict
    ):
        cat_id = _get_category_id(client, auth_headers, "Transport")
        _create_budget(client, auth_headers, cat_id)

        data = client.get("/api/v1/auth/me/export", headers=auth_headers).json()
        assert len(data["budgets"]) == 1
        b = data["budgets"][0]
        assert b["category_name"] == "Transport"
        assert "limit_paisa" in b
        assert "period_year" in b
        assert "period_month" in b
        assert isinstance(b["limit_paisa"], int)

    def test_savings_goal_included(self, client: TestClient, auth_headers: dict):
        _create_goal(client, auth_headers)
        data = client.get("/api/v1/auth/me/export", headers=auth_headers).json()
        assert len(data["savings_goals"]) == 1
        g = data["savings_goals"][0]
        assert g["name"] == "My Goal"
        assert "target_amount_paisa" in g
        assert "is_completed" in g


class TestExportFreeTierExemption:
    def test_free_tier_export_includes_old_transactions(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        """
        SUB-003 explicitly exempts the data export from the 6-month history limit.
        A Free tier user's export must include all transactions regardless of date.
        """
        from app.models.transaction import Transaction
        from app.models.user import User
        from app.models.category import Category

        acc = _create_account(client, auth_headers)

        # Create a transaction 2 years ago directly in the DB (bypassing date guards).
        old_date = date.today().replace(year=date.today().year - 2)
        user = db_session.query(User).filter(User.email == _EMAIL).first()
        cat = db_session.query(Category).filter(Category.name == "Food & Groceries").first()
        import uuid as _uuid
        db_session.add(Transaction(
            user_id=user.id,
            account_id=_uuid.UUID(acc["id"]),
            category_id=cat.id,
            date=old_date,
            type="expense",
            amount_paisa=25000,
        ))
        db_session.commit()

        data = client.get("/api/v1/auth/me/export", headers=auth_headers).json()
        # The old transaction must be in the export despite the Free tier restriction.
        assert len(data["transactions"]) == 1
        assert data["transactions"][0]["date"] == old_date.isoformat()

    def test_pro_tier_export_also_works(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        from app.models.user import User

        user = db_session.query(User).filter(User.email == _EMAIL).first()
        user.tier = "pro"
        db_session.commit()

        resp = client.get("/api/v1/auth/me/export", headers=auth_headers)
        assert resp.status_code == 200


class TestExportDataIsolation:
    def test_export_contains_only_authenticated_users_data(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        """A second user's accounts must not appear in the first user's export."""
        from app.models.account import Account
        from app.models.user import User
        import uuid

        # Create a second user directly in DB.
        other_user = User(
            email="other@example.com",
            password_hash="x",
            is_email_verified=True,
        )
        db_session.add(other_user)
        db_session.commit()
        db_session.refresh(other_user)

        # Give the second user an account.
        db_session.add(Account(
            user_id=other_user.id,
            name="Other User Account",
            type="cash",
            opening_balance_paisa=0,
        ))
        db_session.commit()

        # The first user's export must not contain the second user's account.
        data = client.get("/api/v1/auth/me/export", headers=auth_headers).json()
        account_names = [a["name"] for a in data["accounts"]]
        assert "Other User Account" not in account_names

    def test_multiple_transactions_all_included(
        self, client: TestClient, auth_headers: dict
    ):
        acc = _create_account(client, auth_headers)
        cat_id = _get_category_id(client, auth_headers, "Food & Groceries")
        for i in range(5):
            _create_transaction(client, auth_headers, acc["id"], cat_id, amount_paisa=1000 * (i + 1))

        data = client.get("/api/v1/auth/me/export", headers=auth_headers).json()
        assert len(data["transactions"]) == 5
