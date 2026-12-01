from fastapi import HTTPException, status


class DuplicateEmailError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "email_already_registered",
                "message": "An account with this email already exists.",
            },
        )


class InvalidCredentialsError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "invalid_credentials",
                "message": "Invalid email or password.",
            },
        )


class UnverifiedEmailError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "email_not_verified",
                "message": "Please verify your email address before logging in.",
            },
        )


class AccountLockedError(HTTPException):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "code": "account_locked",
                "message": "Too many failed login attempts. Please try again later.",
            },
            headers={"Retry-After": str(retry_after_seconds)},
        )


class InvalidTokenError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "invalid_token",
                "message": "Token is invalid or has expired.",
            },
            headers={"WWW-Authenticate": "Bearer"},
        )


class InvalidVerificationTokenError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "invalid_verification_token",
                "message": "Verification token is invalid or has expired.",
            },
        )


class FreeTierLimitError(HTTPException):
    def __init__(self, resource: str = "resources") -> None:
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "free_tier_limit_exceeded",
                "message": f"Free tier limit reached for {resource}. Please upgrade to Pro.",
            },
        )


class AccountNotFoundError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "account_not_found",
                "message": "Account not found.",
            },
        )


class TransactionNotFoundError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "transaction_not_found",
                "message": "Transaction not found.",
            },
        )


class CategoryNotFoundError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "category_not_found",
                "message": "Category not found.",
            },
        )


class CategoryTypeMismatchError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "category_type_mismatch",
                "message": "Category type must match transaction type.",
            },
        )


class DuplicateIdempotencyKeyError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "duplicate_request",
                "message": "A transaction with this idempotency key already exists.",
            },
        )


class TransferEditNotAllowedError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "transfer_edit_not_allowed",
                "message": "Transfer amount, date, and account cannot be edited directly. Delete and recreate the transfer.",
            },
        )


class SameAccountTransferError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "same_account_transfer",
                "message": "Source and destination accounts must be different.",
            },
        )
