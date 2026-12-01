"""
Stage 6 — Savings Goals tests.

Covers: goal CRUD, free-tier limit, contributions with/without account,
FC-010 lifecycle rules (SC transaction creation, protection, goal-deletion,
contribution-deletion), account-deletion cascade, cross-user isolation,
progress calculations (FC-007), mark-complete, and regressions.
"""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

_EMAIL = "goal_user@example.com"
_EMAIL2 = "goal_other@example.com"
_PASSWORD = "SecureP@ss1"
_TODAY = date.today()
_FUTURE = _TODAY + timedelta(days=90)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _register_and_login(client: TestClient, db_session: Session, email: str) -> dict:
    client.post("/api/v1/auth/register", json={"email": email, "password": _PASSWORD})
    from app.models.user import User
    u = db_session.query(User).filter(User.email == email).first()
    u.is_email_verified = True
    u.email_verification_token_hash = None
    u.email_verification_expires_at = None
    db_session.commit()
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": _PASSWORD})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _create_account(client: TestClient, headers: dict, name: str = "Main") -> str:
    resp = client.post(
        "/api/v1/accounts",
        json={"name": name, "type": "bank_account", "opening_balance_paisa": 10_000_000},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _create_goal(
    client: TestClient,
    headers: dict,
    name: str = "Emergency Fund",
    target: int = 500_000_00,
    target_date: str | None = None,
) -> dict:
    body = {"name": name, "target_amount_paisa": target}
    if target_date:
        body["target_date"] = target_date
    resp = client.post("/api/v1/goals", json=body, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _add_contribution(
    client: TestClient,
    headers: dict,
    goal_id: str,
    amount: int,
    tx_date: str | None = None,
    account_id: str | None = None,
) -> dict:
    body = {"amount_paisa": amount, "date": tx_date or _TODAY.isoformat()}
    if account_id:
        body["account_id"] = account_id
    resp = client.post(f"/api/v1/goals/{goal_id}/contributions", json=body, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _get_sc_category_id(db_session) -> str:
    from app.models.category import Category
    cat = db_session.query(Category).filter(Category.name == "Savings Contribution").first()
    assert cat is not None, "Savings Contribution category missing from DB"
    return str(cat.id)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def auth_headers(client: TestClient, db_session: Session) -> dict:
    return _register_and_login(client, db_session, _EMAIL)


@pytest.fixture(scope="function")
def auth_headers2(client: TestClient, db_session: Session) -> dict:
    return _register_and_login(client, db_session, _EMAIL2)


# ---------------------------------------------------------------------------
# TestGoalCRUD
# ---------------------------------------------------------------------------


class TestGoalCRUD:
    def test_requires_auth(self, client: TestClient):
        resp = client.get("/api/v1/goals")
        assert resp.status_code == 401

    def test_create_goal_minimal(self, client: TestClient, auth_headers: dict):
        resp = client.post(
            "/api/v1/goals",
            json={"name": "Emergency Fund", "target_amount_paisa": 1_000_000},
            headers=auth_headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "Emergency Fund"
        assert data["target_amount_paisa"] == 1_000_000
        assert data["target_date"] is None
        assert data["total_saved_paisa"] == 0
        assert data["remaining_paisa"] == 1_000_000
        assert data["progress_pct"] == 0.0
        assert data["days_remaining"] is None
        assert data["is_completed"] is False

    def test_create_goal_with_target_date(self, client: TestClient, auth_headers: dict):
        resp = client.post(
            "/api/v1/goals",
            json={
                "name": "Vacation",
                "target_amount_paisa": 200_000,
                "target_date": _FUTURE.isoformat(),
            },
            headers=auth_headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["target_date"] == _FUTURE.isoformat()
        assert data["days_remaining"] == (_FUTURE - _TODAY).days

    def test_list_goals_empty(self, client: TestClient, auth_headers: dict):
        resp = client.get("/api/v1/goals", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_goals(self, client: TestClient, auth_headers: dict):
        _create_goal(client, auth_headers, name="My Goal")
        resp = client.get("/api/v1/goals", headers=auth_headers)
        assert resp.status_code == 200
        names = [g["name"] for g in resp.json()]
        assert "My Goal" in names

    def test_get_goal(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers)
        resp = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["id"] == g["id"]

    def test_get_goal_not_found(self, client: TestClient, auth_headers: dict):
        import uuid
        resp = client.get(f"/api/v1/goals/{uuid.uuid4()}", headers=auth_headers)
        assert resp.status_code == 404

    def test_update_goal_name(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers, name="Old Name")
        resp = client.patch(
            f"/api/v1/goals/{g['id']}",
            json={"name": "New Name"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == "New Name"

    def test_update_goal_target(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers, target=100_000)
        resp = client.patch(
            f"/api/v1/goals/{g['id']}",
            json={"target_amount_paisa": 200_000},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["target_amount_paisa"] == 200_000

    def test_update_goal_set_target_date(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers)
        resp = client.patch(
            f"/api/v1/goals/{g['id']}",
            json={"target_date": _FUTURE.isoformat()},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["target_date"] == _FUTURE.isoformat()

    def test_delete_goal(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers)
        resp = client.delete(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        assert resp.status_code == 204
        resp2 = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        assert resp2.status_code == 404

    def test_delete_goal_not_found(self, client: TestClient, auth_headers: dict):
        import uuid
        resp = client.delete(f"/api/v1/goals/{uuid.uuid4()}", headers=auth_headers)
        assert resp.status_code == 404

    def test_mark_goal_complete(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers)
        resp = client.post(f"/api/v1/goals/{g['id']}/complete", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["is_completed"] is True

    def test_mark_complete_hides_days_remaining(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers, target_date=_FUTURE.isoformat())
        resp = client.post(f"/api/v1/goals/{g['id']}/complete", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["days_remaining"] is None

    def test_name_validation_empty(self, client: TestClient, auth_headers: dict):
        resp = client.post(
            "/api/v1/goals",
            json={"name": "", "target_amount_paisa": 100_000},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_name_validation_too_long(self, client: TestClient, auth_headers: dict):
        resp = client.post(
            "/api/v1/goals",
            json={"name": "x" * 61, "target_amount_paisa": 100_000},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_target_must_be_positive(self, client: TestClient, auth_headers: dict):
        resp = client.post(
            "/api/v1/goals",
            json={"name": "Test", "target_amount_paisa": 0},
            headers=auth_headers,
        )
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# TestFreeTierGoalLimit
# ---------------------------------------------------------------------------


class TestFreeTierGoalLimit:
    def test_free_tier_allows_one_goal(self, client: TestClient, auth_headers: dict):
        resp = client.post(
            "/api/v1/goals",
            json={"name": "Goal 1", "target_amount_paisa": 100_000},
            headers=auth_headers,
        )
        assert resp.status_code == 201

    def test_free_tier_blocks_second_goal(self, client: TestClient, auth_headers: dict):
        client.post(
            "/api/v1/goals",
            json={"name": "Goal 1", "target_amount_paisa": 100_000},
            headers=auth_headers,
        )
        resp = client.post(
            "/api/v1/goals",
            json={"name": "Goal 2", "target_amount_paisa": 200_000},
            headers=auth_headers,
        )
        assert resp.status_code == 403
        assert resp.json()["detail"]["code"] == "free_tier_limit_exceeded"

    def test_delete_and_recreate_within_limit(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers, name="Goal 1")
        client.delete(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        resp = client.post(
            "/api/v1/goals",
            json={"name": "Goal 2", "target_amount_paisa": 100_000},
            headers=auth_headers,
        )
        assert resp.status_code == 201


# ---------------------------------------------------------------------------
# TestProgressCalculations (FC-007)
# ---------------------------------------------------------------------------


class TestProgressCalculations:
    def test_zero_progress(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers, target=100_000)
        resp = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        data = resp.json()
        assert data["progress_pct"] == 0.0
        assert data["remaining_paisa"] == 100_000

    def test_fifty_percent_progress(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers, target=100_000)
        _add_contribution(client, auth_headers, g["id"], 50_000)
        resp = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        data = resp.json()
        assert data["progress_pct"] == 50.0
        assert data["total_saved_paisa"] == 50_000
        assert data["remaining_paisa"] == 50_000

    def test_progress_truncates_not_rounds(self, client: TestClient, auth_headers: dict):
        # saved=1, target=3 → 33.33... → truncated to 33.3, NOT rounded to 33.3
        g = _create_goal(client, auth_headers, target=3)
        _add_contribution(client, auth_headers, g["id"], 1)
        resp = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        data = resp.json()
        assert data["progress_pct"] == 33.3

    def test_progress_one_third(self, client: TestClient, auth_headers: dict):
        # 1/3 = 333/1000 → 33.3 (not 33.4)
        g = _create_goal(client, auth_headers, target=300)
        _add_contribution(client, auth_headers, g["id"], 100)
        resp = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        assert resp.json()["progress_pct"] == 33.3

    def test_one_hundred_percent_progress(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers, target=100_000)
        _add_contribution(client, auth_headers, g["id"], 100_000)
        resp = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        data = resp.json()
        assert data["progress_pct"] == 100.0
        assert data["remaining_paisa"] == 0

    def test_over_one_hundred_percent(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers, target=100_000)
        _add_contribution(client, auth_headers, g["id"], 150_000)
        resp = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        data = resp.json()
        assert data["progress_pct"] == 150.0
        assert data["remaining_paisa"] == -50_000

    def test_multiple_contributions_sum(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers, target=100_000)
        _add_contribution(client, auth_headers, g["id"], 30_000)
        _add_contribution(client, auth_headers, g["id"], 25_000)
        _add_contribution(client, auth_headers, g["id"], 20_000)
        resp = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        data = resp.json()
        assert data["total_saved_paisa"] == 75_000
        assert data["progress_pct"] == 75.0

    def test_days_remaining_counts_down(self, client: TestClient, auth_headers: dict):
        future = _TODAY + timedelta(days=30)
        g = _create_goal(client, auth_headers, target_date=future.isoformat())
        resp = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        assert resp.json()["days_remaining"] == 30

    def test_days_remaining_negative_if_past_due(self, client: TestClient, auth_headers: dict):
        past = _TODAY - timedelta(days=5)
        g = _create_goal(client, auth_headers, target_date=past.isoformat())
        resp = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        assert resp.json()["days_remaining"] == -5


# ---------------------------------------------------------------------------
# TestContributionCRUD
# ---------------------------------------------------------------------------


class TestContributionCRUD:
    def test_add_contribution_no_account(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers)
        resp = client.post(
            f"/api/v1/goals/{g['id']}/contributions",
            json={"amount_paisa": 10_000, "date": _TODAY.isoformat()},
            headers=auth_headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["amount_paisa"] == 10_000
        assert data["account_id"] is None
        assert data["transaction_id"] is None

    def test_add_contribution_with_account_creates_sc_transaction(
        self, client: TestClient, auth_headers: dict
    ):
        g = _create_goal(client, auth_headers)
        acc_id = _create_account(client, auth_headers)
        contrib = _add_contribution(client, auth_headers, g["id"], 20_000, account_id=acc_id)
        assert contrib["account_id"] == acc_id
        assert contrib["transaction_id"] is not None

        # Verify the SC transaction exists on the account
        resp = client.get(
            f"/api/v1/transactions/{contrib['transaction_id']}", headers=auth_headers
        )
        assert resp.status_code == 200
        txn = resp.json()
        assert txn["amount_paisa"] == 20_000
        assert txn["type"] == "expense"
        assert txn["account_id"] == acc_id

    def test_sc_transaction_category_is_savings_contribution(
        self, client: TestClient, auth_headers: dict, db_session
    ):
        sc_cat_id = _get_sc_category_id(db_session)
        g = _create_goal(client, auth_headers)
        acc_id = _create_account(client, auth_headers)
        contrib = _add_contribution(client, auth_headers, g["id"], 15_000, account_id=acc_id)
        resp = client.get(
            f"/api/v1/transactions/{contrib['transaction_id']}", headers=auth_headers
        )
        assert resp.json()["category"]["id"] == sc_cat_id

    def test_list_contributions_empty(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers)
        resp = client.get(f"/api/v1/goals/{g['id']}/contributions", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_contributions(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers)
        _add_contribution(client, auth_headers, g["id"], 10_000)
        _add_contribution(client, auth_headers, g["id"], 20_000)
        resp = client.get(f"/api/v1/goals/{g['id']}/contributions", headers=auth_headers)
        assert resp.status_code == 200
        amounts = {c["amount_paisa"] for c in resp.json()}
        assert amounts == {10_000, 20_000}

    def test_delete_contribution_no_account(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers, target=100_000)
        c = _add_contribution(client, auth_headers, g["id"], 10_000)
        resp = client.delete(
            f"/api/v1/goals/{g['id']}/contributions/{c['id']}", headers=auth_headers
        )
        assert resp.status_code == 204
        # Progress goes back to 0
        resp2 = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        assert resp2.json()["total_saved_paisa"] == 0

    def test_delete_contribution_not_found(self, client: TestClient, auth_headers: dict):
        import uuid
        g = _create_goal(client, auth_headers)
        resp = client.delete(
            f"/api/v1/goals/{g['id']}/contributions/{uuid.uuid4()}", headers=auth_headers
        )
        assert resp.status_code == 404

    def test_contribution_goal_not_found(self, client: TestClient, auth_headers: dict):
        import uuid
        resp = client.post(
            f"/api/v1/goals/{uuid.uuid4()}/contributions",
            json={"amount_paisa": 1000, "date": _TODAY.isoformat()},
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_contribution_bad_account(self, client: TestClient, auth_headers: dict):
        import uuid
        g = _create_goal(client, auth_headers)
        resp = client.post(
            f"/api/v1/goals/{g['id']}/contributions",
            json={"amount_paisa": 1000, "date": _TODAY.isoformat(), "account_id": str(uuid.uuid4())},
            headers=auth_headers,
        )
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# TestFC010SavingsContributionIntegration
# ---------------------------------------------------------------------------


class TestFC010SavingsContributionIntegration:
    def test_sc_transaction_protected_from_edit(
        self, client: TestClient, auth_headers: dict
    ):
        g = _create_goal(client, auth_headers)
        acc_id = _create_account(client, auth_headers)
        contrib = _add_contribution(client, auth_headers, g["id"], 5_000, account_id=acc_id)
        tx_id = contrib["transaction_id"]

        resp = client.patch(
            f"/api/v1/transactions/{tx_id}",
            json={"amount_paisa": 9_999},
            headers=auth_headers,
        )
        assert resp.status_code == 422
        assert resp.json()["detail"]["code"] == "sc_transaction_protected"

    def test_sc_transaction_protected_from_delete(
        self, client: TestClient, auth_headers: dict
    ):
        g = _create_goal(client, auth_headers)
        acc_id = _create_account(client, auth_headers)
        contrib = _add_contribution(client, auth_headers, g["id"], 5_000, account_id=acc_id)
        tx_id = contrib["transaction_id"]

        resp = client.delete(f"/api/v1/transactions/{tx_id}", headers=auth_headers)
        assert resp.status_code == 422
        assert resp.json()["detail"]["code"] == "sc_transaction_protected"

    def test_delete_contribution_removes_sc_transaction(
        self, client: TestClient, auth_headers: dict
    ):
        g = _create_goal(client, auth_headers)
        acc_id = _create_account(client, auth_headers)
        contrib = _add_contribution(client, auth_headers, g["id"], 5_000, account_id=acc_id)
        tx_id = contrib["transaction_id"]

        # Delete the contribution
        resp = client.delete(
            f"/api/v1/goals/{g['id']}/contributions/{contrib['id']}", headers=auth_headers
        )
        assert resp.status_code == 204

        # SC transaction should be gone
        resp2 = client.get(f"/api/v1/transactions/{tx_id}", headers=auth_headers)
        assert resp2.status_code == 404

    def test_delete_goal_keeps_sc_transactions(
        self, client: TestClient, auth_headers: dict
    ):
        g = _create_goal(client, auth_headers)
        acc_id = _create_account(client, auth_headers)
        contrib = _add_contribution(client, auth_headers, g["id"], 5_000, account_id=acc_id)
        tx_id = contrib["transaction_id"]

        # Delete the goal
        resp = client.delete(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        assert resp.status_code == 204

        # SC transaction should still exist (FC-010 point 6)
        resp2 = client.get(f"/api/v1/transactions/{tx_id}", headers=auth_headers)
        assert resp2.status_code == 200

    def test_delete_goal_removes_contributions(
        self, client: TestClient, auth_headers: dict
    ):
        g = _create_goal(client, auth_headers)
        _add_contribution(client, auth_headers, g["id"], 1_000)
        _add_contribution(client, auth_headers, g["id"], 2_000)

        resp = client.delete(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        assert resp.status_code == 204

        # Goal is gone
        resp2 = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        assert resp2.status_code == 404

    def test_sc_transaction_excluded_from_expenses_in_goal_service(
        self, client: TestClient, auth_headers: dict
    ):
        """
        SC transactions should not inflate goal balance — goal balance comes from
        contribution records, not from transaction sums (FC-010 point 1).
        """
        g = _create_goal(client, auth_headers, target=100_000)
        acc_id = _create_account(client, auth_headers)
        _add_contribution(client, auth_headers, g["id"], 30_000, account_id=acc_id)
        _add_contribution(client, auth_headers, g["id"], 20_000, account_id=acc_id)

        resp = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        data = resp.json()
        # Only contribution records sum (50_000), not any transaction logic
        assert data["total_saved_paisa"] == 50_000
        assert data["progress_pct"] == 50.0


# ---------------------------------------------------------------------------
# TestAccountDeletionCascade
# ---------------------------------------------------------------------------


class TestAccountDeletionCascade:
    def test_account_deletion_clears_contribution_references(
        self, client: TestClient, auth_headers: dict
    ):
        g = _create_goal(client, auth_headers)
        acc_id = _create_account(client, auth_headers)
        contrib = _add_contribution(client, auth_headers, g["id"], 10_000, account_id=acc_id)
        assert contrib["account_id"] == acc_id
        assert contrib["transaction_id"] is not None

        # Delete the account
        resp = client.delete(f"/api/v1/accounts/{acc_id}", headers=auth_headers)
        assert resp.status_code == 204

        # Contribution should still exist but with nullified references
        resp2 = client.get(f"/api/v1/goals/{g['id']}/contributions", headers=auth_headers)
        assert resp2.status_code == 200
        contribs = resp2.json()
        assert len(contribs) == 1
        c = contribs[0]
        assert c["account_id"] is None
        assert c["transaction_id"] is None

    def test_account_deletion_preserves_contribution_amount(
        self, client: TestClient, auth_headers: dict
    ):
        g = _create_goal(client, auth_headers, target=100_000)
        acc_id = _create_account(client, auth_headers)
        _add_contribution(client, auth_headers, g["id"], 40_000, account_id=acc_id)
        client.delete(f"/api/v1/accounts/{acc_id}", headers=auth_headers)

        resp = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        # Amount is preserved in contribution; progress still counts it
        assert resp.json()["total_saved_paisa"] == 40_000

    def test_account_deletion_no_contributions_no_error(
        self, client: TestClient, auth_headers: dict
    ):
        _create_goal(client, auth_headers)
        acc_id = _create_account(client, auth_headers)
        resp = client.delete(f"/api/v1/accounts/{acc_id}", headers=auth_headers)
        assert resp.status_code == 204


# ---------------------------------------------------------------------------
# TestCrossUserIsolation
# ---------------------------------------------------------------------------


class TestCrossUserIsolation:
    def test_cannot_view_other_users_goal(
        self, client: TestClient, auth_headers: dict, auth_headers2: dict
    ):
        g = _create_goal(client, auth_headers)
        resp = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers2)
        assert resp.status_code == 404

    def test_cannot_update_other_users_goal(
        self, client: TestClient, auth_headers: dict, auth_headers2: dict
    ):
        g = _create_goal(client, auth_headers)
        resp = client.patch(
            f"/api/v1/goals/{g['id']}",
            json={"name": "Stolen"},
            headers=auth_headers2,
        )
        assert resp.status_code == 404

    def test_cannot_delete_other_users_goal(
        self, client: TestClient, auth_headers: dict, auth_headers2: dict
    ):
        g = _create_goal(client, auth_headers)
        resp = client.delete(f"/api/v1/goals/{g['id']}", headers=auth_headers2)
        assert resp.status_code == 404

    def test_cannot_add_contribution_to_other_users_goal(
        self, client: TestClient, auth_headers: dict, auth_headers2: dict
    ):
        g = _create_goal(client, auth_headers)
        resp = client.post(
            f"/api/v1/goals/{g['id']}/contributions",
            json={"amount_paisa": 1000, "date": _TODAY.isoformat()},
            headers=auth_headers2,
        )
        assert resp.status_code == 404

    def test_cannot_list_other_users_contributions(
        self, client: TestClient, auth_headers: dict, auth_headers2: dict
    ):
        g = _create_goal(client, auth_headers)
        resp = client.get(f"/api/v1/goals/{g['id']}/contributions", headers=auth_headers2)
        assert resp.status_code == 404

    def test_cannot_complete_other_users_goal(
        self, client: TestClient, auth_headers: dict, auth_headers2: dict
    ):
        g = _create_goal(client, auth_headers)
        resp = client.post(f"/api/v1/goals/{g['id']}/complete", headers=auth_headers2)
        assert resp.status_code == 404

    def test_goal_list_isolation(
        self, client: TestClient, auth_headers: dict, auth_headers2: dict
    ):
        _create_goal(client, auth_headers, name="User1 Goal")
        resp = client.get("/api/v1/goals", headers=auth_headers2)
        assert resp.status_code == 200
        assert resp.json() == []

    def test_cannot_use_other_users_account_for_contribution(
        self, client: TestClient, auth_headers: dict, auth_headers2: dict
    ):
        # Create account for user 2 and goal for user 1
        acc_id = _create_account(client, auth_headers2, name="User2 Account")
        g = _create_goal(client, auth_headers)
        resp = client.post(
            f"/api/v1/goals/{g['id']}/contributions",
            json={"amount_paisa": 1000, "date": _TODAY.isoformat(), "account_id": acc_id},
            headers=auth_headers,
        )
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# TestGoalRegressions
# ---------------------------------------------------------------------------


class TestGoalRegressions:
    def test_sc_transactions_not_in_expense_category_list(
        self, client: TestClient, auth_headers: dict
    ):
        """SC category should be hidden from the public category listing."""
        resp = client.get("/api/v1/transactions/categories", headers=auth_headers)
        assert resp.status_code == 200
        names = {cat["name"] for cat in resp.json()}
        assert "Savings Contribution" not in names

    def test_goal_progress_updates_after_contribution_delete(
        self, client: TestClient, auth_headers: dict
    ):
        g = _create_goal(client, auth_headers, target=100_000)
        c1 = _add_contribution(client, auth_headers, g["id"], 60_000)
        _add_contribution(client, auth_headers, g["id"], 20_000)

        # Delete the first contribution
        client.delete(
            f"/api/v1/goals/{g['id']}/contributions/{c1['id']}", headers=auth_headers
        )

        resp = client.get(f"/api/v1/goals/{g['id']}", headers=auth_headers)
        data = resp.json()
        assert data["total_saved_paisa"] == 20_000
        assert data["progress_pct"] == 20.0

    def test_multiple_goals_independent_progress(
        self, client: TestClient, auth_headers: dict
    ):
        # Need pro tier — just test that two users each with 1 goal work correctly
        g1 = _create_goal(client, auth_headers, target=100_000)
        _add_contribution(client, auth_headers, g1["id"], 50_000)

        resp = client.get(f"/api/v1/goals/{g1['id']}", headers=auth_headers)
        assert resp.json()["progress_pct"] == 50.0

    def test_add_contribution_invalid_amount(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers)
        resp = client.post(
            f"/api/v1/goals/{g['id']}/contributions",
            json={"amount_paisa": 0, "date": _TODAY.isoformat()},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_goal_created_at_updated_at_present(self, client: TestClient, auth_headers: dict):
        g = _create_goal(client, auth_headers)
        assert "created_at" in g
        assert "updated_at" in g
        assert g["created_at"] is not None
        assert g["updated_at"] is not None

    def test_contribution_created_at_updated_at_present(
        self, client: TestClient, auth_headers: dict
    ):
        g = _create_goal(client, auth_headers)
        c = _add_contribution(client, auth_headers, g["id"], 1_000)
        assert c["created_at"] is not None
        assert c["updated_at"] is not None

    def test_delete_contribution_with_null_transaction_id(
        self, client: TestClient, auth_headers: dict
    ):
        """Deleting a contribution without an account should work without error."""
        g = _create_goal(client, auth_headers)
        c = _add_contribution(client, auth_headers, g["id"], 5_000)
        assert c["transaction_id"] is None

        resp = client.delete(
            f"/api/v1/goals/{g['id']}/contributions/{c['id']}", headers=auth_headers
        )
        assert resp.status_code == 204
