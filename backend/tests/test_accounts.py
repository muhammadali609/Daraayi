"""
Financial account endpoint integration tests.

Each test gets a fresh in-memory SQLite database via conftest fixtures.
"""
import uuid

import pytest
from fastapi.testclient import TestClient

_EMAIL = "user@example.com"
_EMAIL2 = "other@example.com"
_PASSWORD = "SecureP@ss1"

_VALID_ACCOUNT = {
    "name": "My Bank Account",
    "type": "bank_account",
    "opening_balance_paisa": 500_000,  # Rs 5,000
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _register_and_verify(client: TestClient, email: str = _EMAIL) -> None:
    from unittest.mock import patch

    captured = {}

    def capture_log(msg, *args, **kwargs):
        if "verification token" in msg.lower() and args:
            captured["token"] = args[1]

    with patch("app.api.v1.endpoints.auth.logger.info", side_effect=capture_log):
        client.post("/api/v1/auth/register", json={"email": email, "password": _PASSWORD})

    if captured.get("token"):
        client.post("/api/v1/auth/verify-email", json={"token": captured["token"]})


def _login(client: TestClient, email: str = _EMAIL) -> dict:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": _PASSWORD},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _create_account(client: TestClient, headers: dict, payload: dict = None) -> dict:
    payload = payload or _VALID_ACCOUNT
    resp = client.post("/api/v1/accounts", json=payload, headers=headers)
    return resp


# ---------------------------------------------------------------------------
# POST /api/v1/accounts
# ---------------------------------------------------------------------------

class TestCreateAccount:
    def test_create_success(self, client: TestClient, verified_user, auth_headers):
        resp = _create_account(client, auth_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == _VALID_ACCOUNT["name"]
        assert data["type"] == _VALID_ACCOUNT["type"]
        assert data["opening_balance_paisa"] == _VALID_ACCOUNT["opening_balance_paisa"]
        assert data["current_balance_paisa"] == _VALID_ACCOUNT["opening_balance_paisa"]
        assert "id" in data
        assert "created_at" in data
        assert "updated_at" in data

    def test_create_with_colour_label(self, client: TestClient, verified_user, auth_headers):
        resp = client.post(
            "/api/v1/accounts",
            json={**_VALID_ACCOUNT, "colour_label": "#FF5733"},
            headers=auth_headers,
        )
        assert resp.status_code == 201
        assert resp.json()["colour_label"] == "#FF5733"

    def test_create_default_zero_balance(self, client: TestClient, verified_user, auth_headers):
        resp = client.post(
            "/api/v1/accounts",
            json={"name": "Cash Wallet", "type": "cash"},
            headers=auth_headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["opening_balance_paisa"] == 0
        assert data["current_balance_paisa"] == 0

    def test_create_negative_opening_balance(self, client: TestClient, verified_user, auth_headers):
        resp = client.post(
            "/api/v1/accounts",
            json={"name": "Credit Card", "type": "credit_card", "opening_balance_paisa": -100_000},
            headers=auth_headers,
        )
        assert resp.status_code == 201
        assert resp.json()["opening_balance_paisa"] == -100_000
        assert resp.json()["current_balance_paisa"] == -100_000

    def test_create_unauthenticated(self, client: TestClient):
        resp = _create_account(client, {})
        assert resp.status_code == 401

    def test_create_invalid_type(self, client: TestClient, verified_user, auth_headers):
        resp = client.post(
            "/api/v1/accounts",
            json={"name": "Bad Type", "type": "piggy_bank"},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_create_name_too_long(self, client: TestClient, verified_user, auth_headers):
        resp = client.post(
            "/api/v1/accounts",
            json={"name": "A" * 61, "type": "cash"},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_create_name_empty(self, client: TestClient, verified_user, auth_headers):
        resp = client.post(
            "/api/v1/accounts",
            json={"name": "", "type": "cash"},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_create_missing_name(self, client: TestClient, verified_user, auth_headers):
        resp = client.post(
            "/api/v1/accounts",
            json={"type": "cash"},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_create_missing_type(self, client: TestClient, verified_user, auth_headers):
        resp = client.post(
            "/api/v1/accounts",
            json={"name": "My Account"},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_all_valid_account_types(self, client: TestClient, verified_user, auth_headers, db_session):
        """All five account types must be accepted (FR-022, BR-020)."""
        from app.models.user import User

        user = db_session.query(User).filter(User.email == _EMAIL).first()
        user.tier = "pro"
        db_session.commit()

        types = ["bank_account", "credit_card", "cash", "mobile_wallet", "savings_account"]
        for i, acct_type in enumerate(types):
            resp = client.post(
                "/api/v1/accounts",
                json={"name": f"Account {i}", "type": acct_type},
                headers=auth_headers,
            )
            assert resp.status_code == 201, f"Failed for type: {acct_type}"

    def test_free_tier_limit_at_third(self, client: TestClient, verified_user, auth_headers):
        """Free user can create 3 accounts successfully (FR-023)."""
        for i in range(3):
            resp = client.post(
                "/api/v1/accounts",
                json={"name": f"Account {i}", "type": "cash"},
                headers=auth_headers,
            )
            assert resp.status_code == 201

    def test_free_tier_limit_exceeded(self, client: TestClient, verified_user, auth_headers):
        """Creating a 4th account as a Free user must return 403 (FR-023)."""
        for i in range(3):
            client.post(
                "/api/v1/accounts",
                json={"name": f"Account {i}", "type": "cash"},
                headers=auth_headers,
            )
        resp = client.post(
            "/api/v1/accounts",
            json={"name": "Fourth Account", "type": "cash"},
            headers=auth_headers,
        )
        assert resp.status_code == 403
        assert resp.json()["detail"]["code"] == "free_tier_limit_exceeded"

    def test_pro_tier_no_limit(self, client: TestClient, verified_user, auth_headers, db_session):
        """Pro user can create more than 3 accounts (FR-024)."""
        from app.models.user import User
        user = db_session.query(User).filter(User.email == _EMAIL).first()
        user.tier = "pro"
        db_session.commit()

        for i in range(5):
            resp = client.post(
                "/api/v1/accounts",
                json={"name": f"Account {i}", "type": "cash"},
                headers=auth_headers,
            )
            assert resp.status_code == 201


# ---------------------------------------------------------------------------
# GET /api/v1/accounts
# ---------------------------------------------------------------------------

class TestListAccounts:
    def test_list_empty(self, client: TestClient, verified_user, auth_headers):
        resp = client.get("/api/v1/accounts", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_returns_own_accounts(self, client: TestClient, verified_user, auth_headers):
        client.post("/api/v1/accounts", json=_VALID_ACCOUNT, headers=auth_headers)
        client.post(
            "/api/v1/accounts",
            json={"name": "Mobile Wallet", "type": "mobile_wallet"},
            headers=auth_headers,
        )
        resp = client.get("/api/v1/accounts", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2
        names = {a["name"] for a in data}
        assert "My Bank Account" in names
        assert "Mobile Wallet" in names

    def test_list_unauthenticated(self, client: TestClient):
        resp = client.get("/api/v1/accounts")
        assert resp.status_code == 401

    def test_list_ordered_by_created_at(self, client: TestClient, verified_user, auth_headers):
        """Accounts should be returned in creation order."""
        for i in range(3):
            client.post(
                "/api/v1/accounts",
                json={"name": f"Account {i}", "type": "cash"},
                headers=auth_headers,
            )
        resp = client.get("/api/v1/accounts", headers=auth_headers)
        names = [a["name"] for a in resp.json()]
        assert names == ["Account 0", "Account 1", "Account 2"]


# ---------------------------------------------------------------------------
# GET /api/v1/accounts/{account_id}
# ---------------------------------------------------------------------------

class TestGetAccount:
    def test_get_success(self, client: TestClient, verified_user, auth_headers):
        create_resp = client.post("/api/v1/accounts", json=_VALID_ACCOUNT, headers=auth_headers)
        account_id = create_resp.json()["id"]

        resp = client.get(f"/api/v1/accounts/{account_id}", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["id"] == account_id
        assert resp.json()["name"] == _VALID_ACCOUNT["name"]

    def test_get_not_found(self, client: TestClient, verified_user, auth_headers):
        fake_id = str(uuid.uuid4())
        resp = client.get(f"/api/v1/accounts/{fake_id}", headers=auth_headers)
        assert resp.status_code == 404
        assert resp.json()["detail"]["code"] == "account_not_found"

    def test_get_unauthenticated(self, client: TestClient, verified_user, auth_headers):
        create_resp = client.post("/api/v1/accounts", json=_VALID_ACCOUNT, headers=auth_headers)
        account_id = create_resp.json()["id"]
        resp = client.get(f"/api/v1/accounts/{account_id}")
        assert resp.status_code == 401

    def test_get_other_user_returns_404(self, client: TestClient, db_session):
        """MT-004: cross-tenant probe — user B must not see user A's accounts."""
        _register_and_verify(client, _EMAIL)
        headers_a = _login(client, _EMAIL)
        create_resp = client.post("/api/v1/accounts", json=_VALID_ACCOUNT, headers=headers_a)
        account_id = create_resp.json()["id"]

        _register_and_verify(client, _EMAIL2)
        headers_b = _login(client, _EMAIL2)

        resp = client.get(f"/api/v1/accounts/{account_id}", headers=headers_b)
        assert resp.status_code == 404  # AUTH-011: 404, not 403


# ---------------------------------------------------------------------------
# PATCH /api/v1/accounts/{account_id}
# ---------------------------------------------------------------------------

class TestUpdateAccount:
    def test_rename_success(self, client: TestClient, verified_user, auth_headers):
        create_resp = client.post("/api/v1/accounts", json=_VALID_ACCOUNT, headers=auth_headers)
        account_id = create_resp.json()["id"]

        resp = client.patch(
            f"/api/v1/accounts/{account_id}",
            json={"name": "Renamed Account"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == "Renamed Account"
        assert resp.json()["type"] == _VALID_ACCOUNT["type"]  # type unchanged

    def test_update_colour_label(self, client: TestClient, verified_user, auth_headers):
        create_resp = client.post("/api/v1/accounts", json=_VALID_ACCOUNT, headers=auth_headers)
        account_id = create_resp.json()["id"]

        resp = client.patch(
            f"/api/v1/accounts/{account_id}",
            json={"colour_label": "#00FF00"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["colour_label"] == "#00FF00"

    def test_clear_colour_label(self, client: TestClient, verified_user, auth_headers):
        create_resp = client.post(
            "/api/v1/accounts",
            json={**_VALID_ACCOUNT, "colour_label": "#FF0000"},
            headers=auth_headers,
        )
        account_id = create_resp.json()["id"]

        resp = client.patch(
            f"/api/v1/accounts/{account_id}",
            json={"colour_label": None},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["colour_label"] is None

    def test_empty_patch_body_no_change(self, client: TestClient, verified_user, auth_headers):
        create_resp = client.post("/api/v1/accounts", json=_VALID_ACCOUNT, headers=auth_headers)
        account_id = create_resp.json()["id"]
        original_name = create_resp.json()["name"]

        resp = client.patch(f"/api/v1/accounts/{account_id}", json={}, headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["name"] == original_name

    def test_update_not_found(self, client: TestClient, verified_user, auth_headers):
        fake_id = str(uuid.uuid4())
        resp = client.patch(
            f"/api/v1/accounts/{fake_id}",
            json={"name": "New Name"},
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_update_name_too_long(self, client: TestClient, verified_user, auth_headers):
        create_resp = client.post("/api/v1/accounts", json=_VALID_ACCOUNT, headers=auth_headers)
        account_id = create_resp.json()["id"]

        resp = client.patch(
            f"/api/v1/accounts/{account_id}",
            json={"name": "A" * 61},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_update_other_user_returns_404(self, client: TestClient, db_session):
        """MT-004: cross-tenant probe for update."""
        _register_and_verify(client, _EMAIL)
        headers_a = _login(client, _EMAIL)
        create_resp = client.post("/api/v1/accounts", json=_VALID_ACCOUNT, headers=headers_a)
        account_id = create_resp.json()["id"]

        _register_and_verify(client, _EMAIL2)
        headers_b = _login(client, _EMAIL2)

        resp = client.patch(
            f"/api/v1/accounts/{account_id}",
            json={"name": "Stolen Name"},
            headers=headers_b,
        )
        assert resp.status_code == 404

    def test_update_unauthenticated(self, client: TestClient, verified_user, auth_headers):
        create_resp = client.post("/api/v1/accounts", json=_VALID_ACCOUNT, headers=auth_headers)
        account_id = create_resp.json()["id"]
        resp = client.patch(f"/api/v1/accounts/{account_id}", json={"name": "New Name"})
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# DELETE /api/v1/accounts/{account_id}
# ---------------------------------------------------------------------------

class TestDeleteAccount:
    def test_delete_success(self, client: TestClient, verified_user, auth_headers):
        create_resp = client.post("/api/v1/accounts", json=_VALID_ACCOUNT, headers=auth_headers)
        account_id = create_resp.json()["id"]

        resp = client.delete(f"/api/v1/accounts/{account_id}", headers=auth_headers)
        assert resp.status_code == 204

        # Confirm gone
        get_resp = client.get(f"/api/v1/accounts/{account_id}", headers=auth_headers)
        assert get_resp.status_code == 404

    def test_delete_not_found(self, client: TestClient, verified_user, auth_headers):
        fake_id = str(uuid.uuid4())
        resp = client.delete(f"/api/v1/accounts/{fake_id}", headers=auth_headers)
        assert resp.status_code == 404

    def test_delete_other_user_returns_404(self, client: TestClient, db_session):
        """MT-004: cross-tenant probe for delete."""
        _register_and_verify(client, _EMAIL)
        headers_a = _login(client, _EMAIL)
        create_resp = client.post("/api/v1/accounts", json=_VALID_ACCOUNT, headers=headers_a)
        account_id = create_resp.json()["id"]

        _register_and_verify(client, _EMAIL2)
        headers_b = _login(client, _EMAIL2)

        resp = client.delete(f"/api/v1/accounts/{account_id}", headers=headers_b)
        assert resp.status_code == 404

    def test_delete_removes_from_list(self, client: TestClient, verified_user, auth_headers):
        create_resp = client.post("/api/v1/accounts", json=_VALID_ACCOUNT, headers=auth_headers)
        account_id = create_resp.json()["id"]

        client.delete(f"/api/v1/accounts/{account_id}", headers=auth_headers)

        list_resp = client.get("/api/v1/accounts", headers=auth_headers)
        assert list_resp.status_code == 200
        assert list_resp.json() == []

    def test_delete_allows_creating_new_after_deletion(self, client: TestClient, verified_user, auth_headers):
        """Deleting an account under the free tier limit allows creating a new one."""
        for i in range(3):
            resp = client.post(
                "/api/v1/accounts",
                json={"name": f"Account {i}", "type": "cash"},
                headers=auth_headers,
            )
            assert resp.status_code == 201

        list_resp = client.get("/api/v1/accounts", headers=auth_headers)
        first_id = list_resp.json()[0]["id"]
        client.delete(f"/api/v1/accounts/{first_id}", headers=auth_headers)

        new_resp = client.post(
            "/api/v1/accounts",
            json={"name": "New Account", "type": "bank_account"},
            headers=auth_headers,
        )
        assert new_resp.status_code == 201

    def test_delete_unauthenticated(self, client: TestClient, verified_user, auth_headers):
        create_resp = client.post("/api/v1/accounts", json=_VALID_ACCOUNT, headers=auth_headers)
        account_id = create_resp.json()["id"]
        resp = client.delete(f"/api/v1/accounts/{account_id}")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Balance correctness
# ---------------------------------------------------------------------------

class TestBalanceCorrectness:
    def test_balance_equals_opening_balance(self, client: TestClient, verified_user, auth_headers):
        resp = client.post(
            "/api/v1/accounts",
            json={"name": "Savings", "type": "savings_account", "opening_balance_paisa": 1_000_000},
            headers=auth_headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["current_balance_paisa"] == 1_000_000

    def test_zero_balance(self, client: TestClient, verified_user, auth_headers):
        resp = client.post(
            "/api/v1/accounts",
            json={"name": "Empty", "type": "cash", "opening_balance_paisa": 0},
            headers=auth_headers,
        )
        assert resp.status_code == 201
        assert resp.json()["current_balance_paisa"] == 0

    def test_negative_balance_credit_card(self, client: TestClient, verified_user, auth_headers):
        """Negative opening balance is valid (BR-005: credit card debt)."""
        resp = client.post(
            "/api/v1/accounts",
            json={"name": "Credit Card", "type": "credit_card", "opening_balance_paisa": -50_000},
            headers=auth_headers,
        )
        assert resp.status_code == 201
        assert resp.json()["current_balance_paisa"] == -50_000

    def test_balance_persists_after_rename(self, client: TestClient, verified_user, auth_headers):
        create_resp = client.post(
            "/api/v1/accounts",
            json={"name": "My Account", "type": "bank_account", "opening_balance_paisa": 250_000},
            headers=auth_headers,
        )
        account_id = create_resp.json()["id"]

        patch_resp = client.patch(
            f"/api/v1/accounts/{account_id}",
            json={"name": "Renamed"},
            headers=auth_headers,
        )
        assert patch_resp.json()["current_balance_paisa"] == 250_000
