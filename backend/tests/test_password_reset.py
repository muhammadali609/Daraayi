"""
Password reset integration tests (FR-015 to FR-017).

FR-015 — request reset by email; same response whether email exists or not
FR-016 — token is single-use and expires after 1 hour
FR-017 — all refresh tokens invalidated after successful password reset
"""
from datetime import datetime, timedelta
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

_EMAIL = "user@example.com"
_PASSWORD = "SecureP@ss1"
_NEW_PASSWORD = "NewSecure@Pass9"


def _get_reset_token(client: TestClient) -> str:
    """POST forgot-password and capture the raw token from the dev log."""
    captured: dict = {}

    def _capture(msg: str, *args, **kwargs):
        if "reset" in msg.lower() and len(args) >= 2:
            captured["token"] = args[1]

    with patch("app.api.v1.endpoints.auth.logger.info", side_effect=_capture):
        resp = client.post("/api/v1/auth/forgot-password", json={"email": _EMAIL})
        assert resp.status_code == 200

    assert "token" in captured, "Reset token was not logged — check EMAIL_ENABLED=false"
    return captured["token"]


# ---------------------------------------------------------------------------
# POST /api/v1/auth/forgot-password  (FR-015)
# ---------------------------------------------------------------------------

class TestForgotPassword:
    def test_registered_email_returns_200(self, client: TestClient, registered_user: dict):
        resp = client.post("/api/v1/auth/forgot-password", json={"email": _EMAIL})
        assert resp.status_code == 200

    def test_unregistered_email_returns_200(self, client: TestClient):
        # FR-015: same success response whether email exists or not (no account enumeration).
        resp = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})
        assert resp.status_code == 200

    def test_response_body_identical_for_known_and_unknown_email(
        self, client: TestClient, registered_user: dict
    ):
        resp_known = client.post("/api/v1/auth/forgot-password", json={"email": _EMAIL})
        resp_unknown = client.post(
            "/api/v1/auth/forgot-password", json={"email": "ghost@example.com"}
        )
        assert resp_known.json()["message"] == resp_unknown.json()["message"]

    def test_missing_email_returns_422(self, client: TestClient):
        resp = client.post("/api/v1/auth/forgot-password", json={})
        assert resp.status_code == 422

    def test_invalid_email_format_returns_422(self, client: TestClient):
        resp = client.post("/api/v1/auth/forgot-password", json={"email": "not-an-email"})
        assert resp.status_code == 422

    def test_token_logged_in_dev_mode(self, client: TestClient, registered_user: dict):
        captured: dict = {}

        def _capture(msg: str, *args, **kwargs):
            if "reset" in msg.lower():
                captured["logged"] = True

        with patch("app.api.v1.endpoints.auth.logger.info", side_effect=_capture):
            client.post("/api/v1/auth/forgot-password", json={"email": _EMAIL})

        assert captured.get("logged"), "Token should be logged when EMAIL_ENABLED=false"

    def test_token_not_logged_for_unknown_email(self, client: TestClient):
        captured: dict = {}

        def _capture(msg: str, *args, **kwargs):
            if "reset" in msg.lower():
                captured["logged"] = True

        with patch("app.api.v1.endpoints.auth.logger.info", side_effect=_capture):
            client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})

        assert not captured.get("logged"), "Token must not be logged for unknown email"


# ---------------------------------------------------------------------------
# POST /api/v1/auth/reset-password  (FR-016 / FR-017)
# ---------------------------------------------------------------------------

class TestResetPassword:
    def test_valid_token_resets_password(self, client: TestClient, registered_user: dict):
        token = _get_reset_token(client)
        resp = client.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "new_password": _NEW_PASSWORD},
        )
        assert resp.status_code == 200
        assert "message" in resp.json()

    def test_invalid_token_rejected(self, client: TestClient):
        resp = client.post(
            "/api/v1/auth/reset-password",
            json={"token": "completely_invalid_token_value", "new_password": _NEW_PASSWORD},
        )
        assert resp.status_code == 400
        assert resp.json()["detail"]["code"] == "invalid_reset_token"

    def test_expired_token_rejected(
        self, client: TestClient, registered_user: dict, db_session
    ):
        from app.models.password_reset_token import PasswordResetToken

        token = _get_reset_token(client)

        # Manually expire the token in the database.
        prt = db_session.query(PasswordResetToken).first()
        assert prt is not None
        prt.expires_at = datetime.utcnow() - timedelta(hours=2)
        db_session.commit()

        resp = client.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "new_password": _NEW_PASSWORD},
        )
        assert resp.status_code == 400
        assert resp.json()["detail"]["code"] == "invalid_reset_token"

    def test_token_is_single_use(
        self, client: TestClient, registered_user: dict
    ):
        # FR-016: a token used successfully must be rejected on a second attempt.
        token = _get_reset_token(client)
        resp1 = client.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "new_password": _NEW_PASSWORD},
        )
        assert resp1.status_code == 200

        resp2 = client.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "new_password": "AnotherNew@Pass1"},
        )
        assert resp2.status_code == 400
        assert resp2.json()["detail"]["code"] == "invalid_reset_token"

    def test_weak_new_password_rejected(self, client: TestClient, registered_user: dict):
        token = _get_reset_token(client)
        resp = client.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "new_password": "weak"},
        )
        assert resp.status_code == 422

    def test_new_password_no_uppercase_rejected(self, client: TestClient, registered_user: dict):
        token = _get_reset_token(client)
        resp = client.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "new_password": "nouppercase1@"},
        )
        assert resp.status_code == 422

    def test_new_password_no_digit_rejected(self, client: TestClient, registered_user: dict):
        token = _get_reset_token(client)
        resp = client.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "new_password": "NoDigitPassword@"},
        )
        assert resp.status_code == 422

    def test_can_login_with_new_password_after_reset(
        self, client: TestClient, verified_user
    ):
        token = _get_reset_token(client)
        client.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "new_password": _NEW_PASSWORD},
        )
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": _EMAIL, "password": _NEW_PASSWORD},
        )
        assert resp.status_code == 200

    def test_old_password_rejected_after_reset(
        self, client: TestClient, verified_user
    ):
        token = _get_reset_token(client)
        client.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "new_password": _NEW_PASSWORD},
        )
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": _EMAIL, "password": _PASSWORD},
        )
        assert resp.status_code == 401

    def test_refresh_tokens_invalidated_after_reset(
        self, client: TestClient, logged_in_client: TestClient, db_session
    ):
        """FR-017: all refresh tokens must be deleted after a successful password reset."""
        from app.models.refresh_token import RefreshToken
        from app.models.user import User

        # Capture the refresh token cookie before reset
        old_refresh_token = logged_in_client.cookies.get("refresh_token")
        assert old_refresh_token is not None

        token = _get_reset_token(logged_in_client)
        logged_in_client.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "new_password": _NEW_PASSWORD},
        )

        # Verify the refresh token record is gone from the database.
        db_session.expire_all()
        user = db_session.query(User).filter(User.email == _EMAIL).first()
        remaining = (
            db_session.query(RefreshToken)
            .filter(RefreshToken.user_id == user.id)
            .count()
        )
        assert remaining == 0, "All refresh tokens must be invalidated after password reset (FR-017)"

    def test_old_refresh_token_rejected_after_reset(
        self, client: TestClient, logged_in_client: TestClient
    ):
        """After password reset, existing sessions should not be able to refresh."""
        old_refresh_token = logged_in_client.cookies.get("refresh_token")
        assert old_refresh_token is not None

        token = _get_reset_token(logged_in_client)
        logged_in_client.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "new_password": _NEW_PASSWORD},
        )

        # Inject old token and try to use it.
        logged_in_client.cookies.set("refresh_token", old_refresh_token)
        resp = logged_in_client.post("/api/v1/auth/refresh")
        assert resp.status_code == 401

    def test_requesting_new_reset_invalidates_old_token(
        self, client: TestClient, registered_user: dict
    ):
        """Requesting a second reset link must invalidate the first one."""
        first_token = _get_reset_token(client)
        # Request a second token; this should invalidate the first.
        _get_reset_token(client)

        resp = client.post(
            "/api/v1/auth/reset-password",
            json={"token": first_token, "new_password": _NEW_PASSWORD},
        )
        assert resp.status_code == 400
        assert resp.json()["detail"]["code"] == "invalid_reset_token"

    def test_missing_fields_returns_422(self, client: TestClient):
        resp = client.post("/api/v1/auth/reset-password", json={"token": "tok"})
        assert resp.status_code == 422

    def test_empty_token_returns_400(self, client: TestClient):
        resp = client.post(
            "/api/v1/auth/reset-password",
            json={"token": "", "new_password": _NEW_PASSWORD},
        )
        # An empty string token won't match any hash in the database.
        assert resp.status_code == 400
        assert resp.json()["detail"]["code"] == "invalid_reset_token"
