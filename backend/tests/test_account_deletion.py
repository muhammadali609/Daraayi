"""
Account self-deletion integration tests (FR-088, MT-008, AC-032).

FR-088 requirements covered:
(a) Password confirmation required
(b) Warning display is a frontend concern; API enforces password check
(c) Sessions revoked immediately
(d) Confirmation email/log triggered
(e) All user-owned data deleted
"""
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

_EMAIL = "user@example.com"
_PASSWORD = "SecureP@ss1"
_DELETE_URL = "/api/v1/auth/me"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _delete_account(client: TestClient, auth_headers: dict, password: str = _PASSWORD):
    return client.request(
        "DELETE",
        _DELETE_URL,
        json={"password": password},
        headers=auth_headers,
    )


def _create_account(client: TestClient, auth_headers: dict) -> dict:
    resp = client.post(
        "/api/v1/accounts",
        json={"name": "Test Account", "type": "cash", "opening_balance_paisa": 0},
        headers=auth_headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

class TestDeleteAccountAuth:
    def test_requires_authentication(self, client: TestClient):
        resp = client.request("DELETE", _DELETE_URL, json={"password": _PASSWORD})
        assert resp.status_code == 401

    def test_invalid_token_rejected(self, client: TestClient):
        resp = client.request(
            "DELETE",
            _DELETE_URL,
            json={"password": _PASSWORD},
            headers={"Authorization": "Bearer bad.token"},
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Password validation
# ---------------------------------------------------------------------------

class TestDeleteAccountPasswordCheck:
    def test_correct_password_returns_200(self, client: TestClient, auth_headers: dict):
        resp = _delete_account(client, auth_headers)
        assert resp.status_code == 200

    def test_wrong_password_returns_422(self, client: TestClient, auth_headers: dict):
        resp = _delete_account(client, auth_headers, password="WrongP@ss1")
        assert resp.status_code == 422
        assert resp.json()["detail"]["code"] == "incorrect_current_password"

    def test_missing_password_field_returns_422(self, client: TestClient, auth_headers: dict):
        resp = client.request("DELETE", _DELETE_URL, json={}, headers=auth_headers)
        assert resp.status_code == 422

    def test_account_not_deleted_on_wrong_password(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        from app.models.user import User

        _delete_account(client, auth_headers, password="WrongP@ss1")

        db_session.expire_all()
        user = db_session.query(User).filter(User.email == _EMAIL).first()
        assert user is not None, "User must still exist after a failed deletion attempt"


# ---------------------------------------------------------------------------
# Session invalidation (FR-088c)
# ---------------------------------------------------------------------------

class TestDeleteAccountSessionInvalidation:
    def test_existing_access_token_rejected_after_deletion(
        self, client: TestClient, auth_headers: dict
    ):
        # Delete the account; access token is still in `auth_headers`.
        _delete_account(client, auth_headers)
        # The old access token must now be rejected (user no longer exists).
        resp = client.get("/api/v1/auth/me", headers=auth_headers)
        assert resp.status_code == 401

    def test_refresh_token_invalidated_after_deletion(
        self, client: TestClient, logged_in_client: TestClient, auth_headers: dict
    ):
        old_refresh = logged_in_client.cookies.get("refresh_token")
        assert old_refresh is not None

        _delete_account(logged_in_client, auth_headers)

        # Inject old refresh token and attempt to get a new access token.
        logged_in_client.cookies.set("refresh_token", old_refresh)
        resp = logged_in_client.post("/api/v1/auth/refresh")
        assert resp.status_code == 401

    def test_cannot_login_after_deletion(self, client: TestClient, auth_headers: dict):
        _delete_account(client, auth_headers)
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": _EMAIL, "password": _PASSWORD},
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Data removal (FR-088e)
# ---------------------------------------------------------------------------

class TestDeleteAccountDataRemoval:
    def test_user_row_deleted(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        from app.models.user import User

        _delete_account(client, auth_headers)

        db_session.expire_all()
        user = db_session.query(User).filter(User.email == _EMAIL).first()
        assert user is None

    def test_accounts_deleted(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        from app.models.account import Account
        from app.models.user import User

        acc = _create_account(client, auth_headers)
        user_id = db_session.query(User).filter(User.email == _EMAIL).first().id

        _delete_account(client, auth_headers)

        db_session.expire_all()
        count = db_session.query(Account).filter(Account.user_id == user_id).count()
        assert count == 0

    def test_transactions_deleted(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        import uuid as _uuid
        from app.models.transaction import Transaction
        from app.models.user import User
        from app.models.category import Category

        acc = _create_account(client, auth_headers)
        user = db_session.query(User).filter(User.email == _EMAIL).first()
        user_id = user.id
        cat = db_session.query(Category).filter(Category.name == "Food & Groceries").first()
        from datetime import date as _date
        db_session.add(Transaction(
            user_id=user_id,
            account_id=_uuid.UUID(acc["id"]),
            category_id=cat.id,
            date=_date.today(),
            type="expense",
            amount_paisa=5000,
        ))
        db_session.commit()

        _delete_account(client, auth_headers)

        db_session.expire_all()
        count = db_session.query(Transaction).filter(Transaction.user_id == user_id).count()
        assert count == 0

    def test_budgets_deleted(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        from app.models.budget import Budget
        from app.models.user import User
        from app.models.category import Category
        from datetime import date as _date

        user = db_session.query(User).filter(User.email == _EMAIL).first()
        user_id = user.id
        cat = db_session.query(Category).filter(Category.name == "Transport").first()
        today = _date.today()
        db_session.add(Budget(
            user_id=user_id,
            category_id=cat.id,
            period_year=today.year,
            period_month=today.month,
            limit_paisa=100000,
        ))
        db_session.commit()

        _delete_account(client, auth_headers)

        db_session.expire_all()
        count = db_session.query(Budget).filter(Budget.user_id == user_id).count()
        assert count == 0

    def test_savings_goals_deleted(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        from app.models.savings_goal import SavingsGoal
        from app.models.user import User

        user = db_session.query(User).filter(User.email == _EMAIL).first()
        user_id = user.id
        db_session.add(SavingsGoal(
            user_id=user_id,
            name="Emergency Fund",
            target_amount_paisa=500000,
            is_completed=False,
        ))
        db_session.commit()

        _delete_account(client, auth_headers)

        db_session.expire_all()
        count = db_session.query(SavingsGoal).filter(SavingsGoal.user_id == user_id).count()
        assert count == 0

    def test_goal_contributions_deleted(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        from app.models.savings_goal import SavingsGoal
        from app.models.goal_contribution import GoalContribution
        from app.models.user import User
        from datetime import date as _date

        user = db_session.query(User).filter(User.email == _EMAIL).first()
        user_id = user.id

        goal = SavingsGoal(
            user_id=user_id,
            name="Vacation",
            target_amount_paisa=200000,
            is_completed=False,
        )
        db_session.add(goal)
        db_session.commit()
        db_session.refresh(goal)

        db_session.add(GoalContribution(
            goal_id=goal.id,
            user_id=user_id,
            amount_paisa=10000,
            date=_date.today(),
        ))
        db_session.commit()

        _delete_account(client, auth_headers)

        db_session.expire_all()
        count = db_session.query(GoalContribution).filter(GoalContribution.user_id == user_id).count()
        assert count == 0

    def test_refresh_tokens_deleted(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        from app.models.refresh_token import RefreshToken
        from app.models.user import User

        user = db_session.query(User).filter(User.email == _EMAIL).first()
        user_id = user.id

        # Log in a second session to have multiple refresh tokens.
        client.post("/api/v1/auth/login", json={"email": _EMAIL, "password": _PASSWORD})

        _delete_account(client, auth_headers)

        db_session.expire_all()
        count = db_session.query(RefreshToken).filter(RefreshToken.user_id == user_id).count()
        assert count == 0

    def test_password_reset_tokens_deleted(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        from app.models.password_reset_token import PasswordResetToken
        from app.models.user import User

        user = db_session.query(User).filter(User.email == _EMAIL).first()
        user_id = user.id

        # Create a pending reset token.
        client.post("/api/v1/auth/forgot-password", json={"email": _EMAIL})

        _delete_account(client, auth_headers)

        db_session.expire_all()
        count = db_session.query(PasswordResetToken).filter(PasswordResetToken.user_id == user_id).count()
        assert count == 0

    def test_zero_data_account_can_be_deleted(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        """Deletion must work even when the user has no accounts or transactions."""
        from app.models.user import User

        resp = _delete_account(client, auth_headers)
        assert resp.status_code == 200

        db_session.expire_all()
        user = db_session.query(User).filter(User.email == _EMAIL).first()
        assert user is None


# ---------------------------------------------------------------------------
# Confirmation notification (FR-088d)
# ---------------------------------------------------------------------------

class TestDeleteAccountNotification:
    def test_confirmation_logged_in_dev_mode(
        self, client: TestClient, auth_headers: dict
    ):
        logged: dict = {}

        def _capture(msg: str, *args, **kwargs):
            if "deletion" in msg.lower():
                logged["fired"] = True

        with patch("app.api.v1.endpoints.auth.logger.info", side_effect=_capture):
            _delete_account(client, auth_headers)

        assert logged.get("fired"), "Deletion confirmation must be logged when EMAIL_ENABLED=false"

    def test_email_failure_does_not_restore_account(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        """
        FR-088: email delivery failure must not roll back the deletion or return a 500.
        The endpoint catches notification exceptions and returns 200 regardless.
        """
        from app.models.user import User

        def _raise(*a, **kw):
            raise RuntimeError("Email provider down")

        with patch("app.api.v1.endpoints.auth.logger.info", side_effect=_raise):
            resp = _delete_account(client, auth_headers)

        # Deletion must succeed (200) even though notification raised.
        assert resp.status_code == 200

        db_session.expire_all()
        user = db_session.query(User).filter(User.email == _EMAIL).first()
        assert user is None, "User must be deleted even if notification fails"


# ---------------------------------------------------------------------------
# Success response
# ---------------------------------------------------------------------------

class TestDeleteAccountResponse:
    def test_success_response_has_message(self, client: TestClient, auth_headers: dict):
        resp = _delete_account(client, auth_headers)
        assert resp.status_code == 200
        assert "message" in resp.json()
