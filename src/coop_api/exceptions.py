"""Exceptions for the Coop API library."""


class CoopAPIError(Exception):
    """Base exception for all Coop API errors."""

    def __init__(self, message: str, status_code: int | None = None, response_body: str | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body


class CoopAuthError(CoopAPIError):
    """Raised when authentication fails (invalid/expired credentials)."""


class CoopConnectionError(CoopAPIError):
    """Raised when network/connection issues occur."""


class CoopRateLimitError(CoopAPIError):
    """Raised when API rate limit is exceeded."""


class CoopValidationError(CoopAPIError):
    """Raised when request validation fails."""


class CoopNotFoundError(CoopAPIError):
    """Raised when a resource is not found (404)."""
