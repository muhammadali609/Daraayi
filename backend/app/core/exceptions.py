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


class FreeTierHistoryLimitError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "free_tier_history_limit",
                "message": (
                    "Free tier accounts can only view the last 6 months of transaction history. "
                    "Please upgrade to Pro for full history access."
                ),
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


class BudgetNotFoundError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "budget_not_found", "message": "Budget not found."},
        )


class DuplicateBudgetError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "duplicate_budget",
                "message": "A budget for this category and month already exists.",
            },
        )


class BudgetCategoryError(HTTPException):
    def __init__(self, message: str = "Invalid category for budget.") -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "invalid_budget_category", "message": message},
        )


class BudgetEditNotAllowedError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "budget_edit_not_allowed",
                "message": "Past month budgets cannot be edited.",
            },
        )


class NotificationNotFoundError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "notification_not_found", "message": "Notification not found."},
        )


class GoalNotFoundError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "goal_not_found", "message": "Savings goal not found."},
        )


class ContributionNotFoundError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "contribution_not_found", "message": "Goal contribution not found."},
        )


class GoalSCTransactionProtectedError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "sc_transaction_protected",
                "message": (
                    "This transaction was created automatically for a savings goal contribution. "
                    "To modify it, edit or delete the goal contribution from your savings goals."
                ),
            },
        )


class IncorrectCurrentPasswordError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "incorrect_current_password",
                "message": "Current password is incorrect.",
            },
        )


class InvalidResetTokenError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "invalid_reset_token",
                "message": "Password reset token is invalid or has expired.",
            },
        )
