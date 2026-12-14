"""
Profile management integration tests (FR-018 to FR-021).

FR-018 — view/update display name
FR-019 — change password (requires current password; enforces FR-004/FR-005)
FR-020 — update currency display preference (Rs or PKR only)
FR-021 — update timezone (IANA identifiers only)
"""
import pytest
from fastapi.testclient import TestClient

_EMAIL = "user@example.com"
_PASSWORD = "SecureP@ss1"
_NEW_PASSWORD = "NewSecure@Pass9"


# ---------------------------------------------------------------------------
# PATCH /api/v1/auth/me  (FR-018 / FR-020 / FR-021)
# ---------------------------------------------------------------------------

class TestUpdateProfile:
    def test_update_display_name(self, client: TestClient, auth_headers: dict):
        resp = client.patch("/api/v1/auth/me", json={"display_name": "John Doe"}, headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["display_name"] == "John Doe"

    def test_clear_display_name_with_null(self, client: TestClient, auth_headers: dict):
        # First set a name
        client.patch("/api/v1/auth/me", json={"display_name": "John"}, headers=auth_headers)
        # Then clear it
        resp = client.patch("/api/v1/auth/me", json={"display_name": None}, headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["display_name"] is None

    def test_display_name_empty_string_rejected(self, client: TestClient, auth_headers: dict):
        resp = client.patch("/api/v1/auth/me", json={"display_name": ""}, headers=auth_headers)
        assert resp.status_code == 422

    def test_display_name_max_length_enforced(self, client: TestClient, auth_headers: dict):
        resp = client.patch("/api/v1/auth/me", json={"display_name": "A" * 101}, headers=auth_headers)
        assert resp.status_code == 422

    def test_display_name_exactly_100_chars_accepted(self, client: TestClient, auth_headers: dict):
        resp = client.patch("/api/v1/auth/me", json={"display_name": "A" * 100}, headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["display_name"] == "A" * 100

    def test_update_currency_to_rs(self, client: TestClient, auth_headers: dict):
        resp = client.patch("/api/v1/auth/me", json={"currency_preference": "Rs"}, headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["currency_preference"] == "Rs"

    def test_update_currency_to_pkr(self, client: TestClient, auth_headers: dict):
        resp = client.patch("/api/v1/auth/me", json={"currency_preference": "PKR"}, headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["currency_preference"] == "PKR"

    def test_invalid_currency_rejected(self, client: TestClient, auth_headers: dict):
        resp = client.patch("/api/v1/auth/me", json={"currency_preference": "USD"}, headers=auth_headers)
        assert resp.status_code == 422

    def test_invalid_currency_lowercase_rejected(self, client: TestClient, auth_headers: dict):
        resp = client.patch("/api/v1/auth/me", json={"currency_preference": "rs"}, headers=auth_headers)
        assert resp.status_code == 422

    def test_update_timezone_valid_karachi(self, client: TestClient, auth_headers: dict):
        resp = client.patch("/api/v1/auth/me", json={"timezone": "Asia/Karachi"}, headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["timezone"] == "Asia/Karachi"

    def test_update_timezone_valid_utc(self, client: TestClient, auth_headers: dict):
        resp = client.patch("/api/v1/auth/me", json={"timezone": "UTC"}, headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["timezone"] == "UTC"

    def test_update_timezone_valid_new_york(self, client: TestClient, auth_headers: dict):
        resp = client.patch("/api/v1/auth/me", json={"timezone": "America/New_York"}, headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["timezone"] == "America/New_York"

    def test_invalid_timezone_rejected(self, client: TestClient, auth_headers: dict):
        resp = client.patch("/api/v1/auth/me", json={"timezone": "Not/A_Timezone"}, headers=auth_headers)
        assert resp.status_code == 422

    def test_invalid_timezone_arbitrary_string_rejected(self, client: TestClient, auth_headers: dict):
        resp = client.patch("/api/v1/auth/me", json={"timezone": "bogus"}, headers=auth_headers)
        assert resp.status_code == 422

    def test_update_multiple_fields_at_once(self, client: TestClient, auth_headers: dict):
        resp = client.patch(
            "/api/v1/auth/me",
            json={"display_name": "Ali", "currency_preference": "PKR", "timezone": "Asia/Karachi"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["display_name"] == "Ali"
        assert data["currency_preference"] == "PKR"
        assert data["timezone"] == "Asia/Karachi"

    def test_empty_patch_is_no_op(self, client: TestClient, auth_headers: dict):
        # GET current state
        before = client.get("/api/v1/auth/me", headers=auth_headers).json()
        resp = client.patch("/api/v1/auth/me", json={}, headers=auth_headers)
        assert resp.status_code == 200
        after = resp.json()
        assert after["display_name"] == before["display_name"]
        assert after["currency_preference"] == before["currency_preference"]
        assert after["timezone"] == before["timezone"]

    def test_patch_me_requires_auth(self, client: TestClient):
        resp = client.patch("/api/v1/auth/me", json={"display_name": "test"})
        assert resp.status_code == 401

    def test_get_me_reflects_updated_values(self, client: TestClient, auth_headers: dict):
        client.patch(
            "/api/v1/auth/me",
            json={"display_name": "Updated Name", "currency_preference": "PKR"},
            headers=auth_headers,
        )
        resp = client.get("/api/v1/auth/me", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["display_name"] == "Updated Name"
        assert data["currency_preference"] == "PKR"

    def test_update_does_not_change_unmentioned_fields(self, client: TestClient, auth_headers: dict):
        # Update only currency; timezone should be unchanged
        before = client.get("/api/v1/auth/me", headers=auth_headers).json()
        client.patch("/api/v1/auth/me", json={"currency_preference": "PKR"}, headers=auth_headers)
        after = client.get("/api/v1/auth/me", headers=auth_headers).json()
        assert after["timezone"] == before["timezone"]
        assert after["email"] == before["email"]


# ---------------------------------------------------------------------------
# POST /api/v1/auth/me/change-password  (FR-019)
# ---------------------------------------------------------------------------

class TestChangePassword:
    def test_change_password_success(self, client: TestClient, auth_headers: dict):
        resp = client.post(
            "/api/v1/auth/me/change-password",
            json={"current_password": _PASSWORD, "new_password": _NEW_PASSWORD},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert "message" in resp.json()

    def test_wrong_current_password_rejected(self, client: TestClient, auth_headers: dict):
        resp = client.post(
            "/api/v1/auth/me/change-password",
            json={"current_password": "WrongP@ss1", "new_password": _NEW_PASSWORD},
            headers=auth_headers,
        )
        assert resp.status_code == 422
        assert resp.json()["detail"]["code"] == "incorrect_current_password"

    def test_new_password_too_short(self, client: TestClient, auth_headers: dict):
        resp = client.post(
            "/api/v1/auth/me/change-password",
            json={"current_password": _PASSWORD, "new_password": "Short1@"},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_new_password_no_uppercase(self, client: TestClient, auth_headers: dict):
        resp = client.post(
            "/api/v1/auth/me/change-password",
            json={"current_password": _PASSWORD, "new_password": "nouppercase1@"},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_new_password_no_lowercase(self, client: TestClient, auth_headers: dict):
        resp = client.post(
            "/api/v1/auth/me/change-password",
            json={"current_password": _PASSWORD, "new_password": "NOLOWERCASE1@"},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_new_password_no_digit(self, client: TestClient, auth_headers: dict):
        resp = client.post(
            "/api/v1/auth/me/change-password",
            json={"current_password": _PASSWORD, "new_password": "NoDigitPassword@"},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_new_password_no_special_char(self, client: TestClient, auth_headers: dict):
        resp = client.post(
            "/api/v1/auth/me/change-password",
            json={"current_password": _PASSWORD, "new_password": "NoSpecialChar1"},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_change_password_requires_auth(self, client: TestClient):
        resp = client.post(
            "/api/v1/auth/me/change-password",
            json={"current_password": _PASSWORD, "new_password": _NEW_PASSWORD},
        )
        assert resp.status_code == 401

    def test_can_login_with_new_password_after_change(self, client: TestClient, auth_headers: dict):
        client.post(
            "/api/v1/auth/me/change-password",
            json={"current_password": _PASSWORD, "new_password": _NEW_PASSWORD},
            headers=auth_headers,
        )
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": _EMAIL, "password": _NEW_PASSWORD},
        )
        assert resp.status_code == 200

    def test_old_password_rejected_after_change(self, client: TestClient, auth_headers: dict):
        client.post(
            "/api/v1/auth/me/change-password",
            json={"current_password": _PASSWORD, "new_password": _NEW_PASSWORD},
            headers=auth_headers,
        )
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": _EMAIL, "password": _PASSWORD},
        )
        assert resp.status_code == 401

    def test_change_password_does_not_invalidate_session(
        self, client: TestClient, auth_headers: dict
    ):
        # Existing access token should still work immediately after a password change.
        client.post(
            "/api/v1/auth/me/change-password",
            json={"current_password": _PASSWORD, "new_password": _NEW_PASSWORD},
            headers=auth_headers,
        )
        resp = client.get("/api/v1/auth/me", headers=auth_headers)
        assert resp.status_code == 200
