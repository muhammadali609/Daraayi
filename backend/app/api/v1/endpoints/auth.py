import logging
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse

from app.api.deps import get_auth_service, get_current_user, get_export_service
from app.config import get_settings
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    DeleteAccountRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    RegisterResponse,
    ResetPasswordRequest,
    TokenResponse,
    UpdateProfileRequest,
    UserResponse,
    VerifyEmailRequest,
)
from app.services.auth import AuthService
from app.services.export import ExportService

logger = logging.getLogger(__name__)
router = APIRouter()

_REFRESH_COOKIE = "refresh_token"


def _set_refresh_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=_REFRESH_COOKIE,
        value=token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="strict",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600,
        path="/api/v1/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(key=_REFRESH_COOKIE, path="/api/v1/auth")


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=RegisterResponse)
def register(
    payload: RegisterRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> RegisterResponse:
    user, verification_token = auth_service.register(str(payload.email), payload.password)

    settings = get_settings()
    if settings.EMAIL_ENABLED:
        # TODO: replace with actual email provider call (SRS INT-001)
        pass
    else:
        logger.info("Email verification token for %s: %s", user.email, verification_token)

    return RegisterResponse(
        id=user.id,
        email=user.email,
        is_email_verified=user.is_email_verified,
        created_at=user.created_at,
        message="Registration successful. Please verify your email address.",
    )


@router.post("/verify-email")
def verify_email(
    payload: VerifyEmailRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> dict:
    auth_service.verify_email(payload.token)
    return {"message": "Email verified successfully."}


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    ip = getattr(request.client, "host", "127.0.0.1") if request.client else "127.0.0.1"
    access_token, refresh_token = auth_service.login(str(payload.email), payload.password, ip)
    _set_refresh_cookie(response, refresh_token)
    return TokenResponse(access_token=access_token)


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    request: Request,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    refresh_token = request.cookies.get(_REFRESH_COOKIE)
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "missing_refresh_token", "message": "No refresh token provided."},
        )

    access_token, new_refresh_token = auth_service.refresh_tokens(refresh_token)
    _set_refresh_cookie(response, new_refresh_token)
    return TokenResponse(access_token=access_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
) -> None:
    refresh_token = request.cookies.get(_REFRESH_COOKIE)
    if refresh_token:
        auth_service.logout(refresh_token)
    _clear_refresh_cookie(response)


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


# ---------------------------------------------------------------------------
# FR-018 / FR-020 / FR-021 — Profile management
# ---------------------------------------------------------------------------

@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
) -> User:
    updates = {field: getattr(payload, field) for field in payload.model_fields_set}
    return auth_service.update_profile(current_user, updates)


# ---------------------------------------------------------------------------
# FR-019 — Authenticated password change
# ---------------------------------------------------------------------------

@router.post("/me/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
) -> dict:
    auth_service.change_password(current_user, payload.current_password, payload.new_password)
    return {"message": "Password updated successfully."}


# ---------------------------------------------------------------------------
# FR-015 / FR-016 / FR-017 — Password reset (unauthenticated)
# ---------------------------------------------------------------------------

@router.post("/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> dict:
    raw_token = auth_service.forgot_password(str(payload.email))

    if raw_token is not None:
        settings = get_settings()
        if settings.EMAIL_ENABLED:
            # Production integration point (SRS INT-001, FR-015):
            # Send an email to the user containing a reset link such as:
            #   {settings.FRONTEND_URL}/reset-password?token={raw_token}
            # Replace this block with an actual email-provider call before deployment.
            pass
        else:
            # Development-only behaviour: log the token so manual testing is possible.
            # PRODUCTION REQUIREMENT: This must be replaced with a real email delivery
            # call (see EMAIL_ENABLED setting and SRS INT-001) before going live.
            # Tokens logged here are never sent to any real user.
            logger.info("Password reset token for %s: %s", str(payload.email).lower(), raw_token)

    # FR-015: return the same message whether the email is registered or not.
    return {"message": "If this email is registered, a password reset link has been sent."}


@router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> dict:
    auth_service.reset_password(payload.token, payload.new_password)
    return {"message": "Password reset successful. Please log in with your new password."}


# ---------------------------------------------------------------------------
# FR-087 — Data export
# ---------------------------------------------------------------------------

@router.get("/me/export")
def export_me(
    current_user: User = Depends(get_current_user),
    export_service: ExportService = Depends(get_export_service),
) -> JSONResponse:
    """
    Export all user-owned data as a downloadable JSON file (FR-087).
    No subscription-based date restrictions apply (SUB-003 exemption).
    """
    today = date.today().isoformat()
    data = export_service.export_user_data(current_user)
    return JSONResponse(
        content=data,
        headers={
            "Content-Disposition": f'attachment; filename="daraayi-export-{today}.json"',
        },
    )


# ---------------------------------------------------------------------------
# FR-088 — Account self-deletion
# ---------------------------------------------------------------------------

@router.delete("/me")
def delete_me(
    payload: DeleteAccountRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
) -> dict:
    """
    Permanently delete the authenticated user's account and all associated data (FR-088).
    Requires password confirmation. All sessions are invalidated atomically by the deletion.
    """
    email = auth_service.delete_account(current_user, payload.password)

    # Clear the refresh-token cookie for this session.
    _clear_refresh_cookie(response)

    try:
        settings = get_settings()
        if settings.EMAIL_ENABLED:
            # Production integration point (SRS FR-088d):
            # Send a deletion confirmation email to `email` within 5 minutes.
            # Replace this block with an actual email-provider call before deployment.
            pass
        else:
            # Development-only: log the confirmation so manual testing is possible.
            # PRODUCTION REQUIREMENT: Replace with a real email delivery call before going live.
            logger.info("Account deletion confirmation for: %s", email)
    except Exception:
        # Notification failure must not affect the already-committed deletion (FR-088).
        logger.exception("Failed to send deletion confirmation for %s", email)

    return {"message": "Your account has been permanently deleted."}
