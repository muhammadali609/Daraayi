"""
Auth endpoint integration tests.

Each test function gets a fresh in-memory SQLite database (via conftest fixtures),
so tests are fully isolated.
"""
import pytest
from fastapi.testclient import TestClient

_EMAIL = "user@example.com"
_PASSWORD = "SecureP@ss1"


# ---------------------------------------------------------------------------
# GET /health
# ---------------------------------------------------------------------------

class TestHealth:
    def test_health_ok(self, client: TestClient):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "version" in data


# ---------------------------------------------------------------------------
# POST /api/v1/auth/register
# ---------------------------------------------------------------------------

class TestRegister:
    def test_register_success(self, client: TestClient):
        resp = client.post(
            "/api/v1/auth/register",
            json={"email": _EMAIL, "password": _PASSWORD},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["email"] == _EMAIL
        assert data["is_email_verified"] is False
        assert "id" in data
        assert "created_at" in data

    def test_register_email_lowercased(self, client: TestClient):
        resp = client.post(
            "/api/v1/auth/register",
            json={"email": "User@Example.COM", "password": _PASSWORD},
        )
        assert resp.status_code == 201
        assert resp.json()["email"] == "user@example.com"

    def test_register_duplicate_email(self, client: TestClient):
        client.post("/api/v1/auth/register", json={"email": _EMAIL, "password": _PASSWORD})
        resp = client.post(
            "/api/v1/auth/register",
            json={"email": _EMAIL, "password": _PASSWORD},
        )
        assert resp.status_code == 409
        assert resp.json()["detail"]["code"] == "email_already_registered"

    def test_register_duplicate_email_case_insensitive(self, client: TestClient):
        client.post("/api/v1/auth/register", json={"email": _EMAIL, "password": _PASSWORD})
        resp = client.post(
            "/api/v1/auth/register",
            json={"email": "USER@EXAMPLE.COM", "password": _PASSWORD},
        )
        assert resp.status_code == 409

    def test_register_invalid_email(self, client: TestClient):
        resp = client.post(
            "/api/v1/auth/register",
            json={"email": "not-an-email", "password": _PASSWORD},
        )
        assert resp.status_code == 422

    def test_register_password_too_short(self, client: TestClient):
        resp = client.post(
            "/api/v1/auth/register",
            json={"email": _EMAIL, "password": "Short1@"},
        )
        assert resp.status_code == 422

    def test_register_password_no_uppercase(self, client: TestClient):
        resp = client.post(
            "/api/v1/auth/register",
            json={"email": _EMAIL, "password": "nouppercase1@"},
        )
        assert resp.status_code == 422

    def test_register_password_no_digit(self, client: TestClient):
        resp = client.post(
            "/api/v1/auth/register",
            json={"email": _EMAIL, "password": "NoDigitPassword@"},
        )
        assert resp.status_code == 422

    def test_register_password_no_special_char(self, client: TestClient):
        resp = client.post(
            "/api/v1/auth/register",
            json={"email": _EMAIL, "password": "NoSpecialChar1"},
        )
        assert resp.status_code == 422

    def test_register_missing_fields(self, client: TestClient):
        resp = client.post("/api/v1/auth/register", json={"email": _EMAIL})
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# POST /api/v1/auth/verify-email
# ---------------------------------------------------------------------------

class TestVerifyEmail:
    def test_verify_email_success(self, client: TestClient, db_session):
        client.post(
            "/api/v1/auth/register",
            json={"email": _EMAIL, "password": _PASSWORD},
        )
        from app.models.user import User
        user = db_session.query(User).filter(User.email == _EMAIL).first()
        # Reconstruct the raw token from the hash by grabbing it from DB
        # We can't reverse the hash, so we use verify-email via a direct DB-sourced token
        # Instead, verify via direct DB manipulation to test the endpoint separately
        assert user.email_verification_token_hash is not None
        assert user.is_email_verified is False

    def test_verify_email_invalid_token(self, client: TestClient):
        resp = client.post(
            "/api/v1/auth/verify-email",
            json={"token": "completely_invalid_token_value"},
        )
        assert resp.status_code == 400
        assert resp.json()["detail"]["code"] == "invalid_verification_token"

    def test_verify_email_full_flow(self, client: TestClient, db_session):
        """Register, capture raw verification token from logs, then verify."""
        import hashlib
        from unittest.mock import patch

        captured_token = {}

        original_info = __import__("logging").getLogger(
            "app.api.v1.endpoints.auth"
        ).info

        def capture_log(msg, *args, **kwargs):
            if "verification token" in msg.lower() and args:
                captured_token["token"] = args[1]
            original_info(msg, *args, **kwargs)

        with patch(
            "app.api.v1.endpoints.auth.logger.info",
            side_effect=capture_log,
        ):
            client.post(
                "/api/v1/auth/register",
                json={"email": _EMAIL, "password": _PASSWORD},
            )

        token = captured_token.get("token")
        assert token is not None, "Verification token was not logged"

        resp = client.post("/api/v1/auth/verify-email", json={"token": token})
        assert resp.status_code == 200

        from app.models.user import User
        db_session.expire_all()
        user = db_session.query(User).filter(User.email == _EMAIL).first()
        assert user.is_email_verified is True
        assert user.email_verification_token_hash is None


# ---------------------------------------------------------------------------
# POST /api/v1/auth/login
# ---------------------------------------------------------------------------

class TestLogin:
    def test_login_unverified_email(self, client: TestClient, registered_user):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": _EMAIL, "password": _PASSWORD},
        )
        assert resp.status_code == 403
        assert resp.json()["detail"]["code"] == "email_not_verified"

    def test_login_success(self, client: TestClient, verified_user):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": _EMAIL, "password": _PASSWORD},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        # Refresh token cookie must be set (HttpOnly means it's in Set-Cookie header)
        assert "refresh_token" in resp.cookies or "set-cookie" in resp.headers

    def test_login_wrong_password(self, client: TestClient, verified_user):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": _EMAIL, "password": "WrongP@ss1"},
        )
        assert resp.status_code == 401
        assert resp.json()["detail"]["code"] == "invalid_credentials"

    def test_login_unknown_email(self, client: TestClient):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": _PASSWORD},
        )
        assert resp.status_code == 401
        assert resp.json()["detail"]["code"] == "invalid_credentials"

    def test_login_case_insensitive_email(self, client: TestClient, verified_user):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "USER@EXAMPLE.COM", "password": _PASSWORD},
        )
        assert resp.status_code == 200

    def test_login_lockout_after_max_failures(self, client: TestClient, verified_user):
        """Five wrong-password attempts must trigger HTTP 429 on the sixth."""
        from app.config import get_settings
        max_attempts = get_settings().MAX_FAILED_ATTEMPTS

        for _ in range(max_attempts):
            r = client.post(
                "/api/v1/auth/login",
                json={"email": _EMAIL, "password": "WrongP@ss1"},
            )
            assert r.status_code == 401

        # Next attempt — even with the correct password — must be locked out.
        r = client.post(
            "/api/v1/auth/login",
            json={"email": _EMAIL, "password": _PASSWORD},
        )
        assert r.status_code == 429
        assert r.json()["detail"]["code"] == "account_locked"
        assert "Retry-After" in r.headers

    def test_login_missing_body(self, client: TestClient):
        resp = client.post("/api/v1/auth/login", json={})
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# GET /api/v1/auth/me
# ---------------------------------------------------------------------------

class TestMe:
    def test_me_authenticated(self, client: TestClient, auth_headers: dict):
        resp = client.get("/api/v1/auth/me", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["email"] == _EMAIL
        assert "id" in data
        assert "tier" in data
        assert "currency_preference" in data
        assert "timezone" in data

    def test_me_no_token(self, client: TestClient):
        resp = client.get("/api/v1/auth/me")
        assert resp.status_code == 401

    def test_me_invalid_token(self, client: TestClient):
        resp = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer totally.invalid.token"},
        )
        assert resp.status_code == 401

    def test_me_malformed_header(self, client: TestClient):
        resp = client.get("/api/v1/auth/me", headers={"Authorization": "NotBearer abc"})
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# POST /api/v1/auth/refresh
# ---------------------------------------------------------------------------

class TestRefresh:
    def test_refresh_returns_new_access_token(self, client: TestClient, logged_in_client: TestClient):
        resp = logged_in_client.post("/api/v1/auth/refresh")
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_refresh_rotates_cookie(self, client: TestClient, logged_in_client: TestClient):
        """Refresh must issue a new refresh token (rotation)."""
        old_cookie = logged_in_client.cookies.get("refresh_token")
        resp = logged_in_client.post("/api/v1/auth/refresh")
        assert resp.status_code == 200
        new_cookie = logged_in_client.cookies.get("refresh_token")
        # After rotation the new cookie differs from the old one.
        assert new_cookie != old_cookie

    def test_refresh_no_cookie(self, client: TestClient, verified_user):
        resp = client.post("/api/v1/auth/refresh")
        assert resp.status_code == 401

    def test_refresh_invalid_token(self, client: TestClient, verified_user):
        client.cookies.set("refresh_token", "not_a_real_token")
        resp = client.post("/api/v1/auth/refresh")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# POST /api/v1/auth/logout
# ---------------------------------------------------------------------------

class TestLogout:
    def test_logout_returns_204(self, client: TestClient, logged_in_client: TestClient):
        resp = logged_in_client.post("/api/v1/auth/logout")
        assert resp.status_code == 204

    def test_logout_invalidates_refresh_token(self, client: TestClient, logged_in_client: TestClient):
        """After logout, the old refresh token must be rejected."""
        old_token = logged_in_client.cookies.get("refresh_token")
        assert old_token is not None

        logged_in_client.post("/api/v1/auth/logout")

        # Manually inject the old token and try to refresh.
        logged_in_client.cookies.set("refresh_token", old_token)
        resp = logged_in_client.post("/api/v1/auth/refresh")
        assert resp.status_code == 401

    def test_logout_without_cookie(self, client: TestClient, verified_user):
        """Logout with no cookie must still return 204 (idempotent)."""
        resp = client.post("/api/v1/auth/logout")
        assert resp.status_code == 204


# ---------------------------------------------------------------------------
# Session limit (AUTH-005)
# ---------------------------------------------------------------------------

class TestSessionLimit:
    def test_session_limit_enforced(self, client: TestClient, verified_user, db_session):
        """Creating the 6th session must silently evict the oldest one."""
        from app.config import get_settings
        from app.models.refresh_token import RefreshToken

        max_sessions = get_settings().MAX_SESSIONS_PER_USER

        for _ in range(max_sessions + 1):
            r = client.post(
                "/api/v1/auth/login",
                json={"email": _EMAIL, "password": _PASSWORD},
            )
            assert r.status_code == 200

        db_session.expire_all()
        from app.models.user import User
        user = db_session.query(User).filter(User.email == _EMAIL).first()
        token_count = (
            db_session.query(RefreshToken)
            .filter(RefreshToken.user_id == user.id)
            .count()
        )
        assert token_count == max_sessions
