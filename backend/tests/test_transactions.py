"""
Comprehensive tests for Stage 3: Income, Expenses and Transfers.
Covers FR-031–FR-047, FC-002, FC-003, MT-004, NFR-013, BR-001, BR-006, BR-007,
BR-016, BR-017, BR-019.
"""
import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.user import User

_EMAIL2 = "other@example.com"
_PASSWORD = "SecureP@ss1"


# ---------------------------------------------------------------------------
# Shared helper fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def account(client: TestClient, auth_headers: dict) -> dict:
    resp = client.post(
        "/api/v1/accounts",
        json={"name": "Main Bank", "type": "bank_account", "opening_balance_paisa": 50_000},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    return resp.json()


@pytest.fixture
def second_account(client: TestClient, auth_headers: dict) -> dict:
    resp = client.post(
        "/api/v1/accounts",
        json={"name": "Savings", "type": "savings_account"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    return resp.json()


@pytest.fixture
def expense_category(db_session: Session) -> Category:
    return db_session.query(Category).filter(
        Category.type == "expense", Category.is_transfer_category == False  # noqa
    ).first()


@pytest.fixture
def income_category(db_session: Session) -> Category:
    return db_session.query(Category).filter(
        Category.type == "income", Category.is_transfer_category == False  # noqa
    ).first()


def _make_user2(client: TestClient, db_session: Session) -> dict:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": _EMAIL2, "password": _PASSWORD},
    )
    assert resp.status_code == 201
    user2 = db_session.query(User).filter(User.email == _EMAIL2).first()
    user2.is_email_verified = True
    db_session.commit()
    login = client.post(
        "/api/v1/auth/login",
        json={"email": _EMAIL2, "password": _PASSWORD},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


# ---------------------------------------------------------------------------
# GET /categories
# ---------------------------------------------------------------------------


class TestListCategories:
    def test_returns_expense_and_income(self, client, auth_headers):
        resp = client.get("/api/v1/transactions/categories", headers=auth_headers)
        assert resp.status_code == 200
        cats = resp.json()
        types = {c["type"] for c in cats}
        assert "expense" in types
        assert "income" in types

    def test_excludes_transfer_categories(self, client, auth_headers):
        resp = client.get("/api/v1/transactions/categories", headers=auth_headers)
        names = {c["name"] for c in resp.json()}
        assert "Transfer In" not in names
        assert "Transfer Out" not in names

    def test_includes_srs_categories(self, client, auth_headers):
        resp = client.get("/api/v1/transactions/categories", headers=auth_headers)
        names = {c["name"] for c in resp.json()}
        assert "Food & Groceries" in names
        assert "Salary" in names
        # "Savings Contribution" is a system-only category hidden from this listing
        assert "Savings Contribution" not in names

    def test_requires_auth(self, client):
        resp = client.get("/api/v1/transactions/categories")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# POST /transactions — create income/expense
# ---------------------------------------------------------------------------


class TestCreateTransaction:
    def test_create_expense(self, client, auth_headers, account, expense_category):
        resp = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 5000,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["amount_paisa"] == 5000
        assert body["type"] == "expense"
        assert body["is_transfer"] is False
        assert body["transfer_pair_id"] is None

    def test_create_income(self, client, auth_headers, account, income_category):
        resp = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(income_category.id),
                "date": str(date.today()),
                "type": "income",
                "amount_paisa": 100_000,
                "description": "Monthly salary",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["type"] == "income"
        assert body["description"] == "Monthly salary"

    def test_description_and_notes(self, client, auth_headers, account, expense_category):
        resp = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 1000,
                "description": "Groceries",
                "notes": "Spent at Metro",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["description"] == "Groceries"
        assert body["notes"] == "Spent at Metro"

    def test_reject_zero_amount(self, client, auth_headers, account, expense_category):
        resp = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 0,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_reject_negative_amount(self, client, auth_headers, account, expense_category):
        resp = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": -100,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_reject_amount_exceeding_max(self, client, auth_headers, account, expense_category):
        resp = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 1_000_000_001,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_reject_date_too_far_future(self, client, auth_headers, account, expense_category):
        future = date.today() + timedelta(days=5)
        resp = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(future),
                "type": "expense",
                "amount_paisa": 1000,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_allow_date_tomorrow(self, client, auth_headers, account, expense_category):
        tomorrow = date.today() + timedelta(days=1)
        resp = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(tomorrow),
                "type": "expense",
                "amount_paisa": 1000,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 201

    def test_reject_date_before_2000(self, client, auth_headers, account, expense_category):
        resp = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": "1999-12-31",
                "type": "expense",
                "amount_paisa": 1000,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_reject_category_type_mismatch(self, client, auth_headers, account, expense_category):
        resp = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "income",  # Wrong: using expense category for income
                "amount_paisa": 1000,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_reject_unknown_account(self, client, auth_headers, expense_category):
        resp = client.post(
            "/api/v1/transactions",
            json={
                "account_id": str(uuid.uuid4()),
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 1000,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_reject_unknown_category(self, client, auth_headers, account):
        resp = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(uuid.uuid4()),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 1000,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_requires_auth(self, client, account, expense_category):
        resp = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 1000,
            },
        )
        assert resp.status_code == 401

    def test_idempotency_key_accepted(self, client, auth_headers, account, expense_category):
        key = str(uuid.uuid4())
        resp = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 1000,
            },
            headers={**auth_headers, "Idempotency-Key": key},
        )
        assert resp.status_code == 201
        first_id = resp.json()["id"]

        # Same key within 24h → 409
        resp2 = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 1000,
            },
            headers={**auth_headers, "Idempotency-Key": key},
        )
        assert resp2.status_code == 409
        assert resp2.json()["detail"]["code"] == "duplicate_request"

    def test_cross_tenant_account_rejected(
        self, client, db_session, auth_headers, expense_category
    ):
        headers2 = _make_user2(client, db_session)
        # Create account as user2
        acc2 = client.post(
            "/api/v1/accounts",
            json={"name": "U2 bank", "type": "cash"},
            headers=headers2,
        ).json()
        # Try to use user2's account as user1
        resp = client.post(
            "/api/v1/transactions",
            json={
                "account_id": acc2["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 1000,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# GET /transactions — list with filters, pagination
# ---------------------------------------------------------------------------


class TestListTransactions:
    def test_empty_list(self, client, auth_headers):
        resp = client.get("/api/v1/transactions", headers=auth_headers)
        assert resp.status_code == 200
        body = resp.json()
        assert body["data"] == []
        assert body["cursor"] is None
        assert body["total_count"] == 0

    def test_returns_own_transactions(self, client, auth_headers, account, expense_category):
        client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 1000,
            },
            headers=auth_headers,
        )
        resp = client.get("/api/v1/transactions", headers=auth_headers)
        assert resp.status_code == 200
        assert len(resp.json()["data"]) == 1

    def test_filter_by_account(self, client, auth_headers, account, second_account, expense_category):
        client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 1000,
            },
            headers=auth_headers,
        )
        resp = client.get(
            "/api/v1/transactions",
            params={"account_id": second_account["id"]},
            headers=auth_headers,
        )
        assert resp.json()["total_count"] == 0

    def test_filter_by_type(self, client, auth_headers, account, expense_category, income_category):
        client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 1000,
            },
            headers=auth_headers,
        )
        client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(income_category.id),
                "date": str(date.today()),
                "type": "income",
                "amount_paisa": 5000,
            },
            headers=auth_headers,
        )
        resp = client.get(
            "/api/v1/transactions", params={"type": "income"}, headers=auth_headers
        )
        assert resp.json()["total_count"] == 1
        assert resp.json()["data"][0]["type"] == "income"

    def test_filter_by_date_range(self, client, auth_headers, account, expense_category):
        yesterday = str(date.today() - timedelta(days=1))
        today = str(date.today())
        for d in [yesterday, today]:
            client.post(
                "/api/v1/transactions",
                json={
                    "account_id": account["id"],
                    "category_id": str(expense_category.id),
                    "date": d,
                    "type": "expense",
                    "amount_paisa": 1000,
                },
                headers=auth_headers,
            )
        resp = client.get(
            "/api/v1/transactions",
            params={"from_date": today, "to_date": today},
            headers=auth_headers,
        )
        assert resp.json()["total_count"] == 1

    def test_default_sort_desc(self, client, auth_headers, account, expense_category):
        dates = [
            str(date.today() - timedelta(days=i)) for i in range(3)
        ]
        for d in dates:
            client.post(
                "/api/v1/transactions",
                json={
                    "account_id": account["id"],
                    "category_id": str(expense_category.id),
                    "date": d,
                    "type": "expense",
                    "amount_paisa": 1000,
                },
                headers=auth_headers,
            )
        resp = client.get("/api/v1/transactions", headers=auth_headers)
        returned_dates = [t["date"] for t in resp.json()["data"]]
        assert returned_dates == sorted(returned_dates, reverse=True)

    def test_sort_asc(self, client, auth_headers, account, expense_category):
        for i in range(3):
            d = str(date.today() - timedelta(days=i))
            client.post(
                "/api/v1/transactions",
                json={
                    "account_id": account["id"],
                    "category_id": str(expense_category.id),
                    "date": d,
                    "type": "expense",
                    "amount_paisa": 1000,
                },
                headers=auth_headers,
            )
        resp = client.get(
            "/api/v1/transactions", params={"sort": "asc"}, headers=auth_headers
        )
        returned_dates = [t["date"] for t in resp.json()["data"]]
        assert returned_dates == sorted(returned_dates)

    def test_pagination_cursor(self, client, auth_headers, account, expense_category):
        # Create 55 transactions to exceed the 50-per-page limit.
        # Dates must be within the free-tier 6-month window (last 55 days is well within).
        for i in range(55):
            d = str(date.today() - timedelta(days=(54 - i)))
            client.post(
                "/api/v1/transactions",
                json={
                    "account_id": account["id"],
                    "category_id": str(expense_category.id),
                    "date": d,
                    "type": "expense",
                    "amount_paisa": 100,
                },
                headers=auth_headers,
            )
        # First page
        resp1 = client.get(
            "/api/v1/transactions", params={"sort": "asc"}, headers=auth_headers
        )
        body1 = resp1.json()
        assert len(body1["data"]) == 50
        assert body1["total_count"] == 55
        assert body1["cursor"] is not None

        # Second page via cursor
        resp2 = client.get(
            "/api/v1/transactions",
            params={"sort": "asc", "cursor": body1["cursor"]},
            headers=auth_headers,
        )
        body2 = resp2.json()
        assert len(body2["data"]) == 5
        assert body2["cursor"] is None

        # No duplicates
        ids1 = {t["id"] for t in body1["data"]}
        ids2 = {t["id"] for t in body2["data"]}
        assert ids1.isdisjoint(ids2)

    def test_requires_auth(self, client):
        resp = client.get("/api/v1/transactions")
        assert resp.status_code == 401

    def test_cross_tenant_isolation(self, client, db_session, auth_headers, expense_category):
        headers2 = _make_user2(client, db_session)
        acc2 = client.post(
            "/api/v1/accounts",
            json={"name": "U2", "type": "cash"},
            headers=headers2,
        ).json()
        client.post(
            "/api/v1/transactions",
            json={
                "account_id": acc2["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 999,
            },
            headers=headers2,
        )
        resp = client.get("/api/v1/transactions", headers=auth_headers)
        assert resp.json()["total_count"] == 0


# ---------------------------------------------------------------------------
# GET /transactions/{id}
# ---------------------------------------------------------------------------


class TestGetTransaction:
    def test_get_own(self, client, auth_headers, account, expense_category):
        created = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 7777,
            },
            headers=auth_headers,
        ).json()
        resp = client.get(f"/api/v1/transactions/{created['id']}", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["amount_paisa"] == 7777

    def test_not_found(self, client, auth_headers):
        resp = client.get(f"/api/v1/transactions/{uuid.uuid4()}", headers=auth_headers)
        assert resp.status_code == 404

    def test_cross_tenant_returns_404(self, client, db_session, auth_headers, expense_category):
        headers2 = _make_user2(client, db_session)
        acc2 = client.post(
            "/api/v1/accounts",
            json={"name": "U2", "type": "cash"},
            headers=headers2,
        ).json()
        tx2 = client.post(
            "/api/v1/transactions",
            json={
                "account_id": acc2["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 500,
            },
            headers=headers2,
        ).json()
        resp = client.get(f"/api/v1/transactions/{tx2['id']}", headers=auth_headers)
        assert resp.status_code == 404

    def test_requires_auth(self, client):
        resp = client.get(f"/api/v1/transactions/{uuid.uuid4()}")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# PATCH /transactions/{id}
# ---------------------------------------------------------------------------


class TestUpdateTransaction:
    def test_update_description(self, client, auth_headers, account, expense_category):
        tx = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 500,
            },
            headers=auth_headers,
        ).json()
        resp = client.patch(
            f"/api/v1/transactions/{tx['id']}",
            json={"description": "Updated desc"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["description"] == "Updated desc"

    def test_update_amount(self, client, auth_headers, account, expense_category):
        tx = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 500,
            },
            headers=auth_headers,
        ).json()
        resp = client.patch(
            f"/api/v1/transactions/{tx['id']}",
            json={"amount_paisa": 1200},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["amount_paisa"] == 1200

    def test_update_category(self, client, auth_headers, account, expense_category, db_session):
        tx = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 500,
            },
            headers=auth_headers,
        ).json()
        # Switch to another expense category
        other_cat = (
            db_session.query(Category)
            .filter(
                Category.type == "expense",
                Category.id != expense_category.id,
                Category.is_transfer_category == False,  # noqa
            )
            .first()
        )
        resp = client.patch(
            f"/api/v1/transactions/{tx['id']}",
            json={"category_id": str(other_cat.id)},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["category"]["id"] == str(other_cat.id)

    def test_category_type_mismatch_on_update(
        self, client, auth_headers, account, expense_category, income_category
    ):
        tx = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 500,
            },
            headers=auth_headers,
        ).json()
        resp = client.patch(
            f"/api/v1/transactions/{tx['id']}",
            json={"category_id": str(income_category.id)},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_not_found(self, client, auth_headers):
        resp = client.patch(
            f"/api/v1/transactions/{uuid.uuid4()}",
            json={"description": "x"},
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_cross_tenant_returns_404(self, client, db_session, auth_headers, expense_category):
        headers2 = _make_user2(client, db_session)
        acc2 = client.post(
            "/api/v1/accounts",
            json={"name": "U2", "type": "cash"},
            headers=headers2,
        ).json()
        tx2 = client.post(
            "/api/v1/transactions",
            json={
                "account_id": acc2["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 500,
            },
            headers=headers2,
        ).json()
        resp = client.patch(
            f"/api/v1/transactions/{tx2['id']}",
            json={"description": "hack"},
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_requires_auth(self, client):
        resp = client.patch(
            f"/api/v1/transactions/{uuid.uuid4()}",
            json={"description": "x"},
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# DELETE /transactions/{id}
# ---------------------------------------------------------------------------


class TestDeleteTransaction:
    def test_delete_own(self, client, auth_headers, account, expense_category):
        tx = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 100,
            },
            headers=auth_headers,
        ).json()
        resp = client.delete(f"/api/v1/transactions/{tx['id']}", headers=auth_headers)
        assert resp.status_code == 204
        assert client.get(f"/api/v1/transactions/{tx['id']}", headers=auth_headers).status_code == 404

    def test_not_found(self, client, auth_headers):
        resp = client.delete(f"/api/v1/transactions/{uuid.uuid4()}", headers=auth_headers)
        assert resp.status_code == 404

    def test_cross_tenant_returns_404(self, client, db_session, auth_headers, expense_category):
        headers2 = _make_user2(client, db_session)
        acc2 = client.post(
            "/api/v1/accounts",
            json={"name": "U2", "type": "cash"},
            headers=headers2,
        ).json()
        tx2 = client.post(
            "/api/v1/transactions",
            json={
                "account_id": acc2["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 500,
            },
            headers=headers2,
        ).json()
        resp = client.delete(f"/api/v1/transactions/{tx2['id']}", headers=auth_headers)
        assert resp.status_code == 404

    def test_requires_auth(self, client):
        resp = client.delete(f"/api/v1/transactions/{uuid.uuid4()}")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# POST /transactions/transfers — create transfer
# ---------------------------------------------------------------------------


class TestCreateTransfer:
    def test_create_transfer(self, client, auth_headers, account, second_account):
        resp = client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account["id"],
                "to_account_id": second_account["id"],
                "amount_paisa": 10_000,
                "date": str(date.today()),
            },
            headers=auth_headers,
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["is_transfer"] is True
        assert body["transfer_pair_id"] is not None
        assert body["type"] == "expense"

    def test_reject_same_account(self, client, auth_headers, account):
        resp = client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account["id"],
                "to_account_id": account["id"],
                "amount_paisa": 5000,
                "date": str(date.today()),
            },
            headers=auth_headers,
        )
        assert resp.status_code == 422
        assert resp.json()["detail"]["code"] == "same_account_transfer"

    def test_reject_unknown_source_account(self, client, auth_headers, second_account):
        resp = client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": str(uuid.uuid4()),
                "to_account_id": second_account["id"],
                "amount_paisa": 5000,
                "date": str(date.today()),
            },
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_reject_unknown_dest_account(self, client, auth_headers, account):
        resp = client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account["id"],
                "to_account_id": str(uuid.uuid4()),
                "amount_paisa": 5000,
                "date": str(date.today()),
            },
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_cross_tenant_account_rejected(self, client, db_session, auth_headers, account):
        headers2 = _make_user2(client, db_session)
        acc2 = client.post(
            "/api/v1/accounts",
            json={"name": "U2", "type": "cash"},
            headers=headers2,
        ).json()
        resp = client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account["id"],
                "to_account_id": acc2["id"],
                "amount_paisa": 5000,
                "date": str(date.today()),
            },
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_transfer_idempotency(self, client, auth_headers, account, second_account):
        key = str(uuid.uuid4())
        resp1 = client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account["id"],
                "to_account_id": second_account["id"],
                "amount_paisa": 5000,
                "date": str(date.today()),
            },
            headers={**auth_headers, "Idempotency-Key": key},
        )
        assert resp1.status_code == 201
        resp2 = client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account["id"],
                "to_account_id": second_account["id"],
                "amount_paisa": 5000,
                "date": str(date.today()),
            },
            headers={**auth_headers, "Idempotency-Key": key},
        )
        assert resp2.status_code == 409

    def test_requires_auth(self, client, account, second_account):
        resp = client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account["id"],
                "to_account_id": second_account["id"],
                "amount_paisa": 1000,
                "date": str(date.today()),
            },
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Transfer PATCH / DELETE semantics
# ---------------------------------------------------------------------------


class TestTransferEditDelete:
    def test_transfer_leg_edit_description_allowed(
        self, client, auth_headers, account, second_account
    ):
        tx = client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account["id"],
                "to_account_id": second_account["id"],
                "amount_paisa": 3000,
                "date": str(date.today()),
            },
            headers=auth_headers,
        ).json()
        resp = client.patch(
            f"/api/v1/transactions/{tx['id']}",
            json={"description": "Transfer note"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["description"] == "Transfer note"

    def test_transfer_leg_edit_amount_blocked(
        self, client, auth_headers, account, second_account
    ):
        tx = client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account["id"],
                "to_account_id": second_account["id"],
                "amount_paisa": 3000,
                "date": str(date.today()),
            },
            headers=auth_headers,
        ).json()
        resp = client.patch(
            f"/api/v1/transactions/{tx['id']}",
            json={"amount_paisa": 9999},
            headers=auth_headers,
        )
        assert resp.status_code == 422
        assert resp.json()["detail"]["code"] == "transfer_edit_not_allowed"

    def test_delete_transfer_removes_both_legs(
        self, client, auth_headers, account, second_account
    ):
        tx = client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account["id"],
                "to_account_id": second_account["id"],
                "amount_paisa": 5000,
                "date": str(date.today()),
            },
            headers=auth_headers,
        ).json()
        pair_id = tx["transfer_pair_id"]

        client.delete(f"/api/v1/transactions/{tx['id']}", headers=auth_headers)

        all_txns = client.get("/api/v1/transactions", headers=auth_headers).json()["data"]
        for t in all_txns:
            assert t["transfer_pair_id"] != pair_id


# ---------------------------------------------------------------------------
# FC-002: Account balance calculation
# ---------------------------------------------------------------------------


class TestAccountBalance:
    def test_balance_includes_income(self, client, auth_headers, account, income_category):
        # Opening balance = 50_000, add 10_000 income
        client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(income_category.id),
                "date": str(date.today()),
                "type": "income",
                "amount_paisa": 10_000,
            },
            headers=auth_headers,
        )
        resp = client.get(f"/api/v1/accounts/{account['id']}", headers=auth_headers)
        assert resp.json()["current_balance_paisa"] == 60_000

    def test_balance_includes_expense(self, client, auth_headers, account, expense_category):
        client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 5_000,
            },
            headers=auth_headers,
        )
        resp = client.get(f"/api/v1/accounts/{account['id']}", headers=auth_headers)
        assert resp.json()["current_balance_paisa"] == 45_000

    def test_balance_negative(self, client, auth_headers, auth_headers_for_negative=None):
        # Create a credit card account with zero opening balance
        resp_acc = client.post(
            "/api/v1/accounts",
            json={"name": "CC", "type": "credit_card"},
            headers=auth_headers,
        )
        assert resp_acc.status_code == 201
        acc = resp_acc.json()
        cat = client.get("/api/v1/transactions/categories", headers=auth_headers).json()
        exp_cat = next(c for c in cat if c["type"] == "expense")
        client.post(
            "/api/v1/transactions",
            json={
                "account_id": acc["id"],
                "category_id": exp_cat["id"],
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 3_000,
            },
            headers=auth_headers,
        )
        resp = client.get(f"/api/v1/accounts/{acc['id']}", headers=auth_headers)
        assert resp.json()["current_balance_paisa"] == -3_000

    def test_balance_unaffected_by_delete(self, client, auth_headers, account, expense_category):
        tx = client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 5_000,
            },
            headers=auth_headers,
        ).json()
        client.delete(f"/api/v1/transactions/{tx['id']}", headers=auth_headers)
        resp = client.get(f"/api/v1/accounts/{account['id']}", headers=auth_headers)
        assert resp.json()["current_balance_paisa"] == 50_000  # Back to opening balance

    def test_transfer_affects_both_account_balances(
        self, client, auth_headers, account, second_account
    ):
        # account: 50_000 opening; second_account: 0
        client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account["id"],
                "to_account_id": second_account["id"],
                "amount_paisa": 10_000,
                "date": str(date.today()),
            },
            headers=auth_headers,
        )
        src = client.get(f"/api/v1/accounts/{account['id']}", headers=auth_headers).json()
        dst = client.get(f"/api/v1/accounts/{second_account['id']}", headers=auth_headers).json()
        assert src["current_balance_paisa"] == 40_000
        assert dst["current_balance_paisa"] == 10_000

    def test_transfer_delete_restores_balances(
        self, client, auth_headers, account, second_account
    ):
        tx = client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account["id"],
                "to_account_id": second_account["id"],
                "amount_paisa": 10_000,
                "date": str(date.today()),
            },
            headers=auth_headers,
        ).json()
        client.delete(f"/api/v1/transactions/{tx['id']}", headers=auth_headers)
        src = client.get(f"/api/v1/accounts/{account['id']}", headers=auth_headers).json()
        dst = client.get(f"/api/v1/accounts/{second_account['id']}", headers=auth_headers).json()
        assert src["current_balance_paisa"] == 50_000
        assert dst["current_balance_paisa"] == 0

    def test_transfers_not_isolated_from_balance(
        self, client, auth_headers, account, second_account, expense_category
    ):
        # FC-002: transfers ARE included in balance calculation.
        # Create expense + transfer out; both should reduce source balance.
        client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 5_000,
            },
            headers=auth_headers,
        )
        client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account["id"],
                "to_account_id": second_account["id"],
                "amount_paisa": 5_000,
                "date": str(date.today()),
            },
            headers=auth_headers,
        )
        src = client.get(f"/api/v1/accounts/{account['id']}", headers=auth_headers).json()
        assert src["current_balance_paisa"] == 40_000  # 50_000 - 5_000 expense - 5_000 transfer


# ---------------------------------------------------------------------------
# FC-003: Transfers excluded from monthly totals (implicit test via is_transfer)
# ---------------------------------------------------------------------------


class TestTransferExcludedFromTotals:
    def test_transfer_transactions_flagged(self, client, auth_headers, account, second_account):
        resp = client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account["id"],
                "to_account_id": second_account["id"],
                "amount_paisa": 7_000,
                "date": str(date.today()),
            },
            headers=auth_headers,
        )
        body = resp.json()
        assert body["is_transfer"] is True

    def test_transfer_legs_appear_in_list_with_flag(
        self, client, auth_headers, account, second_account
    ):
        client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account["id"],
                "to_account_id": second_account["id"],
                "amount_paisa": 3_000,
                "date": str(date.today()),
            },
            headers=auth_headers,
        )
        resp = client.get("/api/v1/transactions", headers=auth_headers)
        # Both legs should appear
        transfer_txns = [t for t in resp.json()["data"] if t["is_transfer"]]
        assert len(transfer_txns) == 2


# ---------------------------------------------------------------------------
# Account deletion cascades transactions
# ---------------------------------------------------------------------------


class TestAccountDeletion:
    def test_delete_account_removes_its_transactions(
        self, client, auth_headers, account, expense_category
    ):
        client.post(
            "/api/v1/transactions",
            json={
                "account_id": account["id"],
                "category_id": str(expense_category.id),
                "date": str(date.today()),
                "type": "expense",
                "amount_paisa": 1000,
            },
            headers=auth_headers,
        )
        client.delete(f"/api/v1/accounts/{account['id']}", headers=auth_headers)
        resp = client.get("/api/v1/transactions", headers=auth_headers)
        assert resp.json()["total_count"] == 0

    def test_delete_account_removes_paired_transfer_legs(
        self, client, auth_headers, account, second_account
    ):
        client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account["id"],
                "to_account_id": second_account["id"],
                "amount_paisa": 5_000,
                "date": str(date.today()),
            },
            headers=auth_headers,
        )
        client.delete(f"/api/v1/accounts/{account['id']}", headers=auth_headers)
        # Destination leg on second_account should also be gone
        resp = client.get("/api/v1/transactions", headers=auth_headers)
        assert resp.json()["total_count"] == 0


# ---------------------------------------------------------------------------
# Task 2 regression — SUB-003 free-tier 6-month history limit
# ---------------------------------------------------------------------------


class TestFreeTierHistoryLimit:
    """SUB-003: explicit from_date before the 6-month cutoff must return HTTP 403."""

    def test_explicit_old_from_date_returns_403(
        self, client: TestClient, auth_headers: dict
    ) -> None:
        resp = client.get(
            "/api/v1/transactions",
            headers=auth_headers,
            params={"from_date": "2020-01-01"},
        )
        assert resp.status_code == 403
        assert resp.json()["detail"]["code"] == "free_tier_history_limit"

    def test_no_from_date_does_not_403(
        self, client: TestClient, auth_headers: dict
    ) -> None:
        resp = client.get("/api/v1/transactions", headers=auth_headers)
        assert resp.status_code == 200

    def test_recent_from_date_does_not_403(
        self, client: TestClient, auth_headers: dict
    ) -> None:
        recent = (date.today() - timedelta(days=30)).isoformat()
        resp = client.get(
            "/api/v1/transactions",
            headers=auth_headers,
            params={"from_date": recent},
        )
        assert resp.status_code == 200

    def test_pro_tier_old_from_date_does_not_403(
        self, client: TestClient, db_session: Session, auth_headers: dict
    ) -> None:
        user = db_session.query(User).filter(User.email == "user@example.com").first()
        user.tier = "pro"
        db_session.commit()
        resp = client.get(
            "/api/v1/transactions",
            headers=auth_headers,
            params={"from_date": "2020-01-01"},
        )
        assert resp.status_code == 200

    def test_cutoff_boundary_from_date_does_not_403(
        self, client: TestClient, auth_headers: dict
    ) -> None:
        """from_date exactly at the 6-month cutoff boundary is allowed."""
        today = date.today()
        cutoff_month = today.month - 6
        cutoff_year = today.year
        while cutoff_month <= 0:
            cutoff_month += 12
            cutoff_year -= 1
        boundary = date(cutoff_year, cutoff_month, 1).isoformat()
        resp = client.get(
            "/api/v1/transactions",
            headers=auth_headers,
            params={"from_date": boundary},
        )
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Task 3 regression — SC_CATEGORY_NAME constant and category isolation
# ---------------------------------------------------------------------------


class TestSCCategoryIsolation:
    """Verify SC category remains hidden from user-facing listing and excluded from expenses/budgets."""

    def test_sc_category_absent_from_public_listing(
        self, client: TestClient, auth_headers: dict
    ) -> None:
        from app.models.category import SC_CATEGORY_NAME
        resp = client.get("/api/v1/transactions/categories", headers=auth_headers)
        assert resp.status_code == 200
        names = [c["name"] for c in resp.json()]
        assert SC_CATEGORY_NAME not in names

    def test_sc_category_name_constant_matches_seeded_category(
        self, db_session: Session
    ) -> None:
        from app.models.category import SC_CATEGORY_NAME, Category
        cat = db_session.query(Category).filter(Category.name == SC_CATEGORY_NAME).first()
        assert cat is not None, "SC category missing from seeded DB"
        assert cat.type == "expense"
        assert not cat.is_transfer_category

    def test_sc_category_rejected_for_budget(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ) -> None:
        from app.models.category import SC_CATEGORY_NAME, Category
        sc_cat = db_session.query(Category).filter(Category.name == SC_CATEGORY_NAME).first()
        resp = client.post(
            "/api/v1/budgets",
            json={
                "category_id": str(sc_cat.id),
                "period_year": date.today().year,
                "period_month": date.today().month,
                "limit_paisa": 10_000,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 422
        assert resp.json()["detail"]["code"] == "invalid_budget_category"

    def test_sc_transaction_excluded_from_expense_total(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ) -> None:
        """An SC transaction must not inflate monthly expense totals (FC-003)."""
        acc_resp = client.post(
            "/api/v1/accounts",
            json={"name": "Wallet", "type": "cash"},
            headers=auth_headers,
        )
        acc_id = acc_resp.json()["id"]

        goal_resp = client.post(
            "/api/v1/goals",
            json={"name": "Savings", "target_amount_paisa": 100_000},
            headers=auth_headers,
        )
        goal_id = goal_resp.json()["id"]

        client.post(
            f"/api/v1/goals/{goal_id}/contributions",
            json={"amount_paisa": 5_000, "date": str(date.today()), "account_id": acc_id},
            headers=auth_headers,
        )

        today = date.today()
        summary_resp = client.get(
            f"/api/v1/reports/monthly-summary?year={today.year}&month={today.month}",
            headers=auth_headers,
        )
        assert summary_resp.status_code == 200
        assert summary_resp.json()["total_expenses_paisa"] == 0
