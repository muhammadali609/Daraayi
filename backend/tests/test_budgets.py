"""
Stage 4 — Budget Management tests.

Covers: CRUD, free-tier limits, category validation, budget progress
calculations, budget alerts (FR-056/057/059), notifications, and user isolation.
"""
import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

_EMAIL = "user@example.com"
_EMAIL2 = "other@example.com"
_PASSWORD = "SecureP@ss1"
_TODAY = date.today()
_YEAR = _TODAY.year
_MONTH = _TODAY.month


def _get_expense_category(client: TestClient, headers: dict, name: str) -> str:
    resp = client.get("/api/v1/transactions/categories", headers=headers)
    assert resp.status_code == 200
    for cat in resp.json():
        if cat["name"] == name and cat["type"] == "expense":
            return cat["id"]
    raise ValueError(f"Expense category {name!r} not found")


def _get_income_category(client: TestClient, headers: dict, name: str) -> str:
    resp = client.get("/api/v1/transactions/categories", headers=headers)
    assert resp.status_code == 200
    for cat in resp.json():
        if cat["name"] == name and cat["type"] == "income":
            return cat["id"]
    raise ValueError(f"Income category {name!r} not found")


def _create_account(client: TestClient, headers: dict, name: str = "Main") -> str:
    resp = client.post(
        "/api/v1/accounts",
        json={"name": name, "type": "bank_account", "currency": "PKR", "balance_paisa": 1_000_000_00},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _create_budget(
    client: TestClient,
    headers: dict,
    category_id: str,
    year: int,
    month: int,
    limit_paisa: int,
) -> dict:
    resp = client.post(
        "/api/v1/budgets",
        json={
            "category_id": category_id,
            "period_year": year,
            "period_month": month,
            "limit_paisa": limit_paisa,
        },
        headers=headers,
    )
    return resp


def _create_expense(
    client: TestClient,
    headers: dict,
    account_id: str,
    category_id: str,
    tx_date: date,
    amount_paisa: int,
) -> dict:
    resp = client.post(
        "/api/v1/transactions",
        json={
            "account_id": account_id,
            "category_id": category_id,
            "date": tx_date.isoformat(),
            "type": "expense",
            "amount_paisa": amount_paisa,
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _create_income(
    client: TestClient,
    headers: dict,
    account_id: str,
    category_id: str,
    tx_date: date,
    amount_paisa: int,
) -> dict:
    resp = client.post(
        "/api/v1/transactions",
        json={
            "account_id": account_id,
            "category_id": category_id,
            "date": tx_date.isoformat(),
            "type": "income",
            "amount_paisa": amount_paisa,
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


# ---------------------------------------------------------------------------
# Second user fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="function")
def auth_headers2(client: TestClient, db_session: Session) -> dict:
    client.post(
        "/api/v1/auth/register",
        json={"email": _EMAIL2, "password": _PASSWORD},
    )
    from app.models.user import User
    u = db_session.query(User).filter(User.email == _EMAIL2).first()
    u.is_email_verified = True
    u.email_verification_token_hash = None
    u.email_verification_expires_at = None
    db_session.commit()
    resp = client.post("/api/v1/auth/login", json={"email": _EMAIL2, "password": _PASSWORD})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# ---------------------------------------------------------------------------
# TestCreateBudget
# ---------------------------------------------------------------------------

class TestCreateBudget:
    def test_create_valid(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Food & Groceries")
        resp = _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 50_000)
        assert resp.status_code == 201
        data = resp.json()
        assert data["category"]["id"] == cat_id
        assert data["period_year"] == _YEAR
        assert data["period_month"] == _MONTH
        assert data["limit_paisa"] == 50_000
        assert data["spent_paisa"] == 0
        assert data["remaining_paisa"] == 50_000
        assert data["percentage_spent"] == 0.0
        assert data["is_over_budget"] is False

    def test_create_requires_auth(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Transport")
        resp = _create_budget(client, {}, cat_id, _YEAR, _MONTH, 10_000)
        assert resp.status_code == 401

    def test_duplicate_category_month_rejected(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Transport")
        r1 = _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 10_000)
        assert r1.status_code == 201
        r2 = _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 20_000)
        assert r2.status_code == 409
        assert r2.json()["detail"]["code"] == "duplicate_budget"

    def test_income_category_rejected(self, client: TestClient, auth_headers: dict):
        cat_id = _get_income_category(client, auth_headers, "Salary")
        resp = _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 10_000)
        assert resp.status_code == 422
        assert resp.json()["detail"]["code"] == "invalid_budget_category"

    def test_savings_contribution_rejected(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        from app.models.category import Category
        sc_cat = db_session.query(Category).filter(
            Category.name == "Savings Contribution"
        ).first()
        assert sc_cat is not None, "Savings Contribution category missing from DB"
        resp = _create_budget(client, auth_headers, str(sc_cat.id), _YEAR, _MONTH, 10_000)
        assert resp.status_code == 422
        assert resp.json()["detail"]["code"] == "invalid_budget_category"

    def test_nonexistent_category_rejected(self, client: TestClient, auth_headers: dict):
        resp = _create_budget(client, auth_headers, str(uuid.uuid4()), _YEAR, _MONTH, 10_000)
        assert resp.status_code == 404

    def test_zero_limit_rejected(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Utilities")
        resp = _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 0)
        assert resp.status_code == 422

    def test_negative_limit_rejected(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Utilities")
        resp = _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, -100)
        assert resp.status_code == 422

    def test_invalid_month_rejected(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Healthcare")
        resp = _create_budget(client, auth_headers, cat_id, _YEAR, 13, 10_000)
        assert resp.status_code == 422

    def test_invalid_year_rejected(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Healthcare")
        resp = _create_budget(client, auth_headers, cat_id, 1999, _MONTH, 10_000)
        assert resp.status_code == 422

    def test_different_months_allowed(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Entertainment & Leisure")
        # Same category, different months — both allowed
        r1 = _create_budget(client, auth_headers, cat_id, _YEAR, 1, 10_000)
        r2 = _create_budget(client, auth_headers, cat_id, _YEAR, 2, 10_000)
        assert r1.status_code == 201
        assert r2.status_code == 201

    def test_free_tier_limit_three_per_month(self, client: TestClient, auth_headers: dict):
        cats = ["Food & Groceries", "Transport", "Utilities", "Healthcare"]
        ids = [_get_expense_category(client, auth_headers, c) for c in cats]
        for i in range(3):
            r = _create_budget(client, auth_headers, ids[i], _YEAR, _MONTH, 10_000)
            assert r.status_code == 201
        r4 = _create_budget(client, auth_headers, ids[3], _YEAR, _MONTH, 10_000)
        assert r4.status_code == 403
        assert r4.json()["detail"]["code"] == "free_tier_limit_exceeded"

    def test_pro_tier_unlimited(self, client: TestClient, auth_headers: dict, db_session: Session):
        from app.models.user import User
        user = db_session.query(User).filter(User.email == _EMAIL).first()
        user.tier = "pro"
        db_session.commit()

        cats = ["Food & Groceries", "Transport", "Utilities", "Healthcare",
                "Education", "Clothing & Apparel"]
        for name in cats:
            cat_id = _get_expense_category(client, auth_headers, name)
            r = _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 10_000)
            assert r.status_code == 201, f"Failed for {name}: {r.text}"

    def test_free_tier_limit_per_month_not_total(self, client: TestClient, auth_headers: dict):
        """3 budgets in month 1 and 3 in month 2 is allowed for free tier."""
        next_month = _MONTH % 12 + 1
        next_year = _YEAR + (1 if _MONTH == 12 else 0)
        cats = ["Food & Groceries", "Transport", "Utilities"]
        for name in cats:
            cat_id = _get_expense_category(client, auth_headers, name)
            r1 = _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 10_000)
            r2 = _create_budget(client, auth_headers, cat_id, next_year, next_month, 10_000)
            assert r1.status_code == 201
            assert r2.status_code == 201


# ---------------------------------------------------------------------------
# TestListBudgets
# ---------------------------------------------------------------------------

class TestListBudgets:
    def test_list_current_month_default(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Food & Groceries")
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 50_000)
        resp = client.get("/api/v1/budgets", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["limit_paisa"] == 50_000

    def test_list_specific_month(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Food & Groceries")
        _create_budget(client, auth_headers, cat_id, 2025, 3, 30_000)
        resp = client.get("/api/v1/budgets?year=2025&month=3", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["limit_paisa"] == 30_000

    def test_list_empty_month(self, client: TestClient, auth_headers: dict):
        resp = client.get("/api/v1/budgets?year=2025&month=1", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_requires_auth(self, client: TestClient):
        resp = client.get("/api/v1/budgets")
        assert resp.status_code == 401

    def test_list_isolation(self, client: TestClient, auth_headers: dict, auth_headers2: dict):
        cat_id = _get_expense_category(client, auth_headers, "Transport")
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 20_000)
        resp = client.get("/api/v1/budgets", headers=auth_headers2)
        assert resp.json() == []


# ---------------------------------------------------------------------------
# TestGetBudget
# ---------------------------------------------------------------------------

class TestGetBudget:
    def test_get_budget(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Dining Out")
        create_resp = _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 25_000)
        budget_id = create_resp.json()["id"]
        resp = client.get(f"/api/v1/budgets/{budget_id}", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["id"] == budget_id
        assert resp.json()["limit_paisa"] == 25_000

    def test_get_not_found(self, client: TestClient, auth_headers: dict):
        resp = client.get(f"/api/v1/budgets/{uuid.uuid4()}", headers=auth_headers)
        assert resp.status_code == 404

    def test_get_other_user_budget(
        self, client: TestClient, auth_headers: dict, auth_headers2: dict
    ):
        cat_id = _get_expense_category(client, auth_headers, "Fuel")
        create_resp = _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 15_000)
        budget_id = create_resp.json()["id"]
        resp = client.get(f"/api/v1/budgets/{budget_id}", headers=auth_headers2)
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# TestUpdateBudget
# ---------------------------------------------------------------------------

class TestUpdateBudget:
    def test_update_limit(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Mobile & Internet")
        create_resp = _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 10_000)
        budget_id = create_resp.json()["id"]
        resp = client.patch(
            f"/api/v1/budgets/{budget_id}",
            json={"limit_paisa": 20_000},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["limit_paisa"] == 20_000

    def test_update_past_month_rejected(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Insurance")
        past_year = _YEAR - 1
        create_resp = _create_budget(client, auth_headers, cat_id, past_year, 1, 10_000)
        assert create_resp.status_code == 201
        budget_id = create_resp.json()["id"]
        resp = client.patch(
            f"/api/v1/budgets/{budget_id}",
            json={"limit_paisa": 20_000},
            headers=auth_headers,
        )
        assert resp.status_code == 422
        assert resp.json()["detail"]["code"] == "budget_edit_not_allowed"

    def test_update_zero_limit_rejected(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Subscriptions")
        create_resp = _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 10_000)
        budget_id = create_resp.json()["id"]
        resp = client.patch(
            f"/api/v1/budgets/{budget_id}",
            json={"limit_paisa": 0},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_update_not_found(self, client: TestClient, auth_headers: dict):
        resp = client.patch(
            f"/api/v1/budgets/{uuid.uuid4()}",
            json={"limit_paisa": 10_000},
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_current_month_editable(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Personal Care")
        create_resp = _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 5_000)
        budget_id = create_resp.json()["id"]
        resp = client.patch(
            f"/api/v1/budgets/{budget_id}",
            json={"limit_paisa": 8_000},
            headers=auth_headers,
        )
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# TestDeleteBudget
# ---------------------------------------------------------------------------

class TestDeleteBudget:
    def test_delete_budget(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Children & Family")
        create_resp = _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 10_000)
        budget_id = create_resp.json()["id"]
        resp = client.delete(f"/api/v1/budgets/{budget_id}", headers=auth_headers)
        assert resp.status_code == 204
        get_resp = client.get(f"/api/v1/budgets/{budget_id}", headers=auth_headers)
        assert get_resp.status_code == 404

    def test_delete_not_found(self, client: TestClient, auth_headers: dict):
        resp = client.delete(f"/api/v1/budgets/{uuid.uuid4()}", headers=auth_headers)
        assert resp.status_code == 404

    def test_delete_another_user_budget(
        self, client: TestClient, auth_headers: dict, auth_headers2: dict
    ):
        cat_id = _get_expense_category(client, auth_headers, "Zakat / Sadaqah")
        create_resp = _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 5_000)
        budget_id = create_resp.json()["id"]
        resp = client.delete(f"/api/v1/budgets/{budget_id}", headers=auth_headers2)
        assert resp.status_code == 404

    def test_delete_cascades_alerts(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        from app.models.budget_alert import BudgetAlert
        cat_id = _get_expense_category(client, auth_headers, "Remittances Sent")
        account_id = _create_account(client, auth_headers)
        budget_resp = _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 1_000)
        budget_id = budget_resp.json()["id"]
        # Create expense to trigger alert
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 1_000)
        alerts_before = db_session.query(BudgetAlert).all()
        assert len(alerts_before) == 1
        # Delete budget
        client.delete(f"/api/v1/budgets/{budget_id}", headers=auth_headers)
        alerts_after = db_session.query(BudgetAlert).all()
        assert len(alerts_after) == 0


# ---------------------------------------------------------------------------
# TestBudgetProgress
# ---------------------------------------------------------------------------

class TestBudgetProgress:
    def test_progress_counts_eligible_expenses(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Food & Groceries")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 100_000)
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 30_000)
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 20_000)
        resp = client.get("/api/v1/budgets", headers=auth_headers)
        b = resp.json()[0]
        assert b["spent_paisa"] == 50_000
        assert b["remaining_paisa"] == 50_000
        assert b["percentage_spent"] == 50.0
        assert b["is_over_budget"] is False

    def test_income_excluded_from_progress(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Transport")
        inc_id = _get_income_category(client, auth_headers, "Salary")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 50_000)
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 10_000)
        _create_income(client, auth_headers, account_id, inc_id, _TODAY, 100_000)
        resp = client.get("/api/v1/budgets", headers=auth_headers)
        b = resp.json()[0]
        assert b["spent_paisa"] == 10_000

    def test_different_category_excluded(self, client: TestClient, auth_headers: dict):
        food_id = _get_expense_category(client, auth_headers, "Food & Groceries")
        trans_id = _get_expense_category(client, auth_headers, "Transport")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, food_id, _YEAR, _MONTH, 50_000)
        _create_expense(client, auth_headers, account_id, trans_id, _TODAY, 20_000)
        resp = client.get("/api/v1/budgets", headers=auth_headers)
        assert resp.json()[0]["spent_paisa"] == 0

    def test_different_month_excluded(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Utilities")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 50_000)
        # Expense in a different month
        past_month = _MONTH - 1 if _MONTH > 1 else 12
        past_year = _YEAR if _MONTH > 1 else _YEAR - 1
        import calendar as _cal
        last_day = _cal.monthrange(past_year, past_month)[1]
        past_date = date(past_year, past_month, last_day)
        _create_expense(client, auth_headers, account_id, cat_id, past_date, 20_000)
        resp = client.get("/api/v1/budgets", headers=auth_headers)
        assert resp.json()[0]["spent_paisa"] == 0

    def test_over_budget(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Healthcare")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 10_000)
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 15_000)
        resp = client.get("/api/v1/budgets", headers=auth_headers)
        b = resp.json()[0]
        assert b["spent_paisa"] == 15_000
        assert b["remaining_paisa"] == -5_000
        assert b["percentage_spent"] == 150.0
        assert b["is_over_budget"] is True

    def test_percentage_truncated_to_one_decimal(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Education")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 300)
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 100)
        resp = client.get("/api/v1/budgets", headers=auth_headers)
        b = resp.json()[0]
        # 100/300 * 100 = 33.333... → truncated to 33.3
        assert b["percentage_spent"] == pytest.approx(33.3, abs=0.05)

    def test_transfers_excluded_from_progress(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Food & Groceries")
        account_id = _create_account(client, auth_headers)
        account_id2 = _create_account(client, auth_headers, "Savings")
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 50_000)
        # Create a transfer — should not count toward budget
        client.post(
            "/api/v1/transactions/transfers",
            json={
                "from_account_id": account_id,
                "to_account_id": account_id2,
                "amount_paisa": 20_000,
                "date": _TODAY.isoformat(),
            },
            headers=auth_headers,
        )
        resp = client.get("/api/v1/budgets", headers=auth_headers)
        assert resp.json()[0]["spent_paisa"] == 0


# ---------------------------------------------------------------------------
# TestBudgetAlerts
# ---------------------------------------------------------------------------

class TestBudgetAlerts:
    def test_free_tier_100_percent_alert(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Food & Groceries")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 10_000)
        # 99% — no alert
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 9_900)
        notifications = client.get("/api/v1/notifications", headers=auth_headers).json()
        assert len(notifications) == 0
        # Push to exactly 100%
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 100)
        notifications = client.get("/api/v1/notifications", headers=auth_headers).json()
        assert len(notifications) == 1
        assert notifications[0]["threshold"] == "100"

    def test_free_tier_no_80_percent_alert(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Transport")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 10_000)
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 8_500)
        notifications = client.get("/api/v1/notifications", headers=auth_headers).json()
        # Free tier: no 80% alert
        assert len(notifications) == 0

    def test_pro_tier_80_percent_alert(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        from app.models.user import User
        user = db_session.query(User).filter(User.email == _EMAIL).first()
        user.tier = "pro"
        db_session.commit()

        cat_id = _get_expense_category(client, auth_headers, "Utilities")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 10_000)
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 8_000)

        notifications = client.get("/api/v1/notifications", headers=auth_headers).json()
        thresholds = {n["threshold"] for n in notifications}
        assert "80" in thresholds

    def test_pro_tier_both_alerts(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        from app.models.user import User
        user = db_session.query(User).filter(User.email == _EMAIL).first()
        user.tier = "pro"
        db_session.commit()

        cat_id = _get_expense_category(client, auth_headers, "Healthcare")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 10_000)
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 10_500)

        notifications = client.get("/api/v1/notifications", headers=auth_headers).json()
        thresholds = {n["threshold"] for n in notifications}
        assert "80" in thresholds
        assert "100" in thresholds

    def test_alert_deduplication(self, client: TestClient, auth_headers: dict):
        """FR-059: threshold fires at most once per budget-month."""
        cat_id = _get_expense_category(client, auth_headers, "Education")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 10_000)
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 10_000)
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 5_000)
        notifications = client.get("/api/v1/notifications", headers=auth_headers).json()
        hundred_pct = [n for n in notifications if n["threshold"] == "100"]
        assert len(hundred_pct) == 1

    def test_alert_not_retracted_on_deletion(self, client: TestClient, auth_headers: dict):
        """FR-059: Deleting a transaction does not remove the alert."""
        cat_id = _get_expense_category(client, auth_headers, "Clothing & Apparel")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 10_000)
        txn = _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 10_000)
        # Alert fired
        assert len(client.get("/api/v1/notifications", headers=auth_headers).json()) == 1
        # Delete the expense
        client.delete(f"/api/v1/transactions/{txn['id']}", headers=auth_headers)
        # Alert persists
        assert len(client.get("/api/v1/notifications", headers=auth_headers).json()) == 1

    def test_alert_not_fired_for_income(self, client: TestClient, auth_headers: dict):
        inc_id = _get_income_category(client, auth_headers, "Salary")
        exp_id = _get_expense_category(client, auth_headers, "Dining Out")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, exp_id, _YEAR, _MONTH, 1_000)
        _create_income(client, auth_headers, account_id, inc_id, _TODAY, 50_000)
        notifications = client.get("/api/v1/notifications", headers=auth_headers).json()
        assert len(notifications) == 0

    def test_alert_not_fired_without_budget(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Household & Maintenance")
        account_id = _create_account(client, auth_headers)
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 1_000_000)
        notifications = client.get("/api/v1/notifications", headers=auth_headers).json()
        assert len(notifications) == 0

    def test_alert_isolation_between_users(
        self, client: TestClient, auth_headers: dict, auth_headers2: dict
    ):
        cat_id = _get_expense_category(client, auth_headers, "Shopping (Online/Retail)")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 1_000)
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 1_000)
        notifications_u2 = client.get("/api/v1/notifications", headers=auth_headers2).json()
        assert len(notifications_u2) == 0


# ---------------------------------------------------------------------------
# TestNotifications
# ---------------------------------------------------------------------------

class TestNotifications:
    def test_list_all_notifications(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Subscriptions")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 500)
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 500)
        resp = client.get("/api/v1/notifications", headers=auth_headers)
        assert resp.status_code == 200
        notifications = resp.json()
        assert len(notifications) >= 1
        n = notifications[0]
        assert "id" in n
        assert "budget_id" in n
        assert "threshold" in n
        assert n["is_read"] is False

    def test_unread_only_filter(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Other Expense")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 500)
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 500)

        notifications = client.get("/api/v1/notifications?unread_only=true", headers=auth_headers).json()
        assert len(notifications) == 1
        notification_id = notifications[0]["id"]

        # Mark as read
        resp = client.patch(f"/api/v1/notifications/{notification_id}", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["is_read"] is True

        unread = client.get("/api/v1/notifications?unread_only=true", headers=auth_headers).json()
        assert len(unread) == 0

        all_notifications = client.get("/api/v1/notifications", headers=auth_headers).json()
        assert len(all_notifications) == 1

    def test_mark_notification_read(self, client: TestClient, auth_headers: dict):
        cat_id = _get_expense_category(client, auth_headers, "Rent / EMI")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 1_000)
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 1_000)

        notification_id = client.get("/api/v1/notifications", headers=auth_headers).json()[0]["id"]
        resp = client.patch(f"/api/v1/notifications/{notification_id}", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["is_read"] is True

    def test_mark_nonexistent_notification(self, client: TestClient, auth_headers: dict):
        resp = client.patch(f"/api/v1/notifications/{uuid.uuid4()}", headers=auth_headers)
        assert resp.status_code == 404

    def test_mark_other_user_notification(
        self, client: TestClient, auth_headers: dict, auth_headers2: dict
    ):
        cat_id = _get_expense_category(client, auth_headers, "Fuel")
        account_id = _create_account(client, auth_headers)
        _create_budget(client, auth_headers, cat_id, _YEAR, _MONTH, 500)
        _create_expense(client, auth_headers, account_id, cat_id, _TODAY, 500)

        notification_id = client.get("/api/v1/notifications", headers=auth_headers).json()[0]["id"]
        resp = client.patch(f"/api/v1/notifications/{notification_id}", headers=auth_headers2)
        assert resp.status_code == 404

    def test_notifications_requires_auth(self, client: TestClient):
        resp = client.get("/api/v1/notifications")
        assert resp.status_code == 401
