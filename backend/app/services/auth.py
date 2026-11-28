import hashlib
import uuid
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.exceptions import (
    AccountLockedError,
    DuplicateEmailError,
    InvalidCredentialsError,
    InvalidTokenError,
    InvalidVerificationTokenError,
    UnverifiedEmailError,
)
from app.core.security import (
    create_access_token,
    dummy_verify,
    generate_opaque_token,
    hash_identifier,
    hash_password,
    verify_password,
)
from app.models.login_attempt import LoginAttempt
from app.models.refresh_token import RefreshToken
from app.models.user import User


def _utcnow() -> datetime:
    return datetime.utcnow()


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Public methods
    # ------------------------------------------------------------------

    def register(self, email: str, password: str) -> tuple[User, str]:
        """Create a new account. Returns (user, raw_verification_token)."""
        email = email.lower()

        existing = self.db.execute(
            select(User).where(User.email == email)
        ).scalar_one_or_none()
        if existing:
            raise DuplicateEmailError()

        verification_token, token_hash = generate_opaque_token()

        user = User(
            email=email,
            password_hash=hash_password(password),
            email_verification_token_hash=token_hash,
            email_verification_expires_at=_utcnow() + timedelta(hours=24),
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)

        return user, verification_token

    def verify_email(self, token: str) -> User:
        """Mark email as verified. Raises InvalidVerificationTokenError on bad/expired token."""
        token_hash = hashlib.sha256(token.encode()).hexdigest()

        user = self.db.execute(
            select(User).where(User.email_verification_token_hash == token_hash)
        ).scalar_one_or_none()

        if not user:
            raise InvalidVerificationTokenError()
        if user.email_verification_expires_at and user.email_verification_expires_at < _utcnow():
            raise InvalidVerificationTokenError()

        user.is_email_verified = True
        user.email_verification_token_hash = None
        user.email_verification_expires_at = None
        self.db.commit()
        self.db.refresh(user)

        return user

    def login(self, email: str, password: str, ip_address: str) -> tuple[str, str]:
        """Authenticate and issue tokens. Returns (access_token, raw_refresh_token)."""
        email = email.lower()
        settings = get_settings()

        lockout_seconds = self._check_lockout(email, ip_address)
        if lockout_seconds is not None:
            raise AccountLockedError(lockout_seconds)

        user = self.db.execute(
            select(User).where(User.email == email)
        ).scalar_one_or_none()

        if not user:
            dummy_verify()
            self._record_ip_failure(ip_address, settings)
            self.db.commit()
            raise InvalidCredentialsError()

        if not verify_password(password, user.password_hash):
            self._record_failure(user, ip_address, settings)
            self.db.commit()
            raise InvalidCredentialsError()

        # Successful authentication — reset failure counters.
        user.failed_login_attempts = 0
        user.lockout_until = None

        if not user.is_email_verified:
            self.db.commit()
            raise UnverifiedEmailError()

        access_token = create_access_token(str(user.id))
        refresh_token_value = self._create_refresh_token(user, settings)
        self.db.commit()

        return access_token, refresh_token_value

    def refresh_tokens(self, refresh_token_value: str) -> tuple[str, str]:
        """Rotate refresh token. Returns (new_access_token, new_raw_refresh_token)."""
        settings = get_settings()
        token_hash = hashlib.sha256(refresh_token_value.encode()).hexdigest()

        token_record = self.db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        ).scalar_one_or_none()

        if not token_record or token_record.expires_at < _utcnow():
            raise InvalidTokenError()

        user = self.db.get(User, token_record.user_id)
        if not user:
            raise InvalidTokenError()

        # Rotation: delete old token before issuing new one (AUTH-004).
        self.db.delete(token_record)

        access_token = create_access_token(str(user.id))
        new_refresh_value = self._create_refresh_token(user, settings)
        self.db.commit()

        return access_token, new_refresh_value

    def logout(self, refresh_token_value: str) -> None:
        """Invalidate the refresh token for this session."""
        token_hash = hashlib.sha256(refresh_token_value.encode()).hexdigest()

        token_record = self.db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        ).scalar_one_or_none()

        if token_record:
            self.db.delete(token_record)
            self.db.commit()

    def get_user_by_id(self, user_id: str) -> Optional[User]:
        try:
            uid = uuid.UUID(user_id)
        except ValueError:
            return None
        return self.db.get(User, uid)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _create_refresh_token(self, user: User, settings) -> str:
        """Enforce session cap (AUTH-005), then issue a new refresh token."""
        active_tokens = list(
            self.db.execute(
                select(RefreshToken)
                .where(RefreshToken.user_id == user.id)
                .order_by(RefreshToken.created_at.asc())
            ).scalars()
        )

        while len(active_tokens) >= settings.MAX_SESSIONS_PER_USER:
            self.db.delete(active_tokens.pop(0))

        raw_token, token_hash = generate_opaque_token()
        now = _utcnow()

        self.db.add(
            RefreshToken(
                user_id=user.id,
                token_hash=token_hash,
                expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
                last_used_at=now,
            )
        )
        return raw_token

    def _check_lockout(self, email: str, ip_address: str) -> Optional[int]:
        """Return seconds until lockout expires, or None if not locked."""
        now = _utcnow()

        user = self.db.execute(
            select(User).where(User.email == email)
        ).scalar_one_or_none()
        if user and user.lockout_until and user.lockout_until > now:
            return max(1, int((user.lockout_until - now).total_seconds()))

        ip_hash = hash_identifier(ip_address)
        attempt = self.db.execute(
            select(LoginAttempt).where(LoginAttempt.ip_hash == ip_hash)
        ).scalar_one_or_none()
        if attempt and attempt.lockout_until and attempt.lockout_until > now:
            return max(1, int((attempt.lockout_until - now).total_seconds()))

        return None

    def _record_failure(self, user: User, ip_address: str, settings) -> None:
        """Increment per-email failure counter and lock if threshold reached."""
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.MAX_FAILED_ATTEMPTS:
            user.lockout_until = _utcnow() + timedelta(minutes=settings.LOCKOUT_MINUTES)
        self.db.add(user)
        self._record_ip_failure(ip_address, settings)

    def _record_ip_failure(self, ip_address: str, settings) -> None:
        """Increment per-IP failure counter and lock if threshold reached."""
        now = _utcnow()
        ip_hash = hash_identifier(ip_address)

        attempt = self.db.execute(
            select(LoginAttempt).where(LoginAttempt.ip_hash == ip_hash)
        ).scalar_one_or_none()

        if attempt:
            attempt.failed_attempts += 1
            attempt.last_attempt_at = now
            if attempt.failed_attempts >= settings.MAX_FAILED_ATTEMPTS:
                attempt.lockout_until = now + timedelta(minutes=settings.LOCKOUT_MINUTES)
        else:
            self.db.add(
                LoginAttempt(ip_hash=ip_hash, failed_attempts=1, last_attempt_at=now)
            )
