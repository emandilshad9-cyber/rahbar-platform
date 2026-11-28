"""Error codes, exception classes, and global error handlers."""

from __future__ import annotations

import logging
from enum import StrEnum
from typing import Any

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import request_id_var

logger = logging.getLogger(__name__)


class ErrorCode(StrEnum):
    """Standard error codes as per Whitepaper §7.1."""

    # 400-level client errors
    VALIDATION_ERROR = "VALIDATION_ERROR"
    UNAUTHENTICATED = "UNAUTHENTICATED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    PROFILE_REQUIRED = "PROFILE_REQUIRED"
    RATE_LIMITED = "RATE_LIMITED"

    # 500-level server errors
    INTERNAL_ERROR = "INTERNAL_ERROR"
    PRICE_UNAVAILABLE = "PRICE_UNAVAILABLE"

    # Service availability
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"


# Fixed generic messages per error code
ERROR_MESSAGES = {
    ErrorCode.VALIDATION_ERROR: "The request data is invalid or incomplete",
    ErrorCode.UNAUTHENTICATED: "Authentication is required",
    ErrorCode.FORBIDDEN: "You do not have permission to access this resource",
    ErrorCode.NOT_FOUND: "The requested resource was not found",
    ErrorCode.METHOD_NOT_ALLOWED: "This HTTP method is not allowed for this resource",
    ErrorCode.PAYLOAD_TOO_LARGE: "The request body is too large",
    ErrorCode.PROFILE_REQUIRED: "A financial profile is required to access this resource",
    ErrorCode.RATE_LIMITED: "Too many requests. Please try again later",
    ErrorCode.INTERNAL_ERROR: "An internal error occurred. Please try again later",
    ErrorCode.PRICE_UNAVAILABLE: "Price data is temporarily unavailable",
    ErrorCode.SERVICE_UNAVAILABLE: "The service is temporarily unavailable",
}


class ErrorDetail(BaseModel):
    """Individual validation error detail."""

    field: str
    issue: str


class ErrorResponse(BaseModel):
    """Standard error response body."""

    error: dict[str, Any]


class AppError(Exception):
    """Application-level exception with error code and status."""

    def __init__(
        self,
        code: ErrorCode,
        message: str | None = None,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: list[ErrorDetail] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        """Initialize application error."""
        self.code = code
        self.message = message or ERROR_MESSAGES.get(code, "An error occurred")
        self.status_code = status_code
        self.details = details or []
        self.headers = headers or {}
        super().__init__(self.message)


def _build_error_response(
    code: ErrorCode,
    message: str,
    details: list[ErrorDetail] | None = None,
) -> dict[str, Any]:
    """Build standard error response body."""
    request_id = request_id_var.get()
    error_body = {
        "code": code.value,
        "message": message,
        "request_id": request_id,
    }

    if details:
        error_body["details"] = [d.model_dump() for d in details]

    return {"error": error_body}


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    """Handle AppError exceptions."""
    response_body = _build_error_response(exc.code, exc.message, exc.details)
    headers = dict(exc.headers)
    headers["X-Request-ID"] = request_id_var.get() or ""

    return JSONResponse(
        status_code=exc.status_code,
        content=response_body,
        headers=headers,
    )


async def validation_error_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Handle Pydantic validation errors."""
    details = []
    for error in exc.errors():
        # Get field path from location
        field_path = ".".join(str(loc) for loc in error["loc"] if loc != "body")
        if not field_path:
            field_path = "body"

        # Use error message without echoing input values
        details.append(ErrorDetail(field=field_path, issue=error["msg"]))

    response_body = _build_error_response(
        ErrorCode.VALIDATION_ERROR,
        ERROR_MESSAGES[ErrorCode.VALIDATION_ERROR],
        details,
    )
    headers = {"X-Request-ID": request_id_var.get() or ""}

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content=response_body,
        headers=headers,
    )


async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    """Handle Starlette HTTP exceptions."""
    # Map status codes to error codes
    code_map = {
        status.HTTP_401_UNAUTHORIZED: ErrorCode.UNAUTHENTICATED,
        status.HTTP_403_FORBIDDEN: ErrorCode.FORBIDDEN,
        status.HTTP_404_NOT_FOUND: ErrorCode.NOT_FOUND,
        status.HTTP_405_METHOD_NOT_ALLOWED: ErrorCode.METHOD_NOT_ALLOWED,
        status.HTTP_413_CONTENT_TOO_LARGE: ErrorCode.PAYLOAD_TOO_LARGE,
        status.HTTP_429_TOO_MANY_REQUESTS: ErrorCode.RATE_LIMITED,
        status.HTTP_503_SERVICE_UNAVAILABLE: ErrorCode.SERVICE_UNAVAILABLE,
    }

    # Determine error code
    if exc.status_code in code_map:
        error_code = code_map[exc.status_code]
    elif 400 <= exc.status_code < 500:
        error_code = ErrorCode.VALIDATION_ERROR
    else:
        error_code = ErrorCode.INTERNAL_ERROR

    response_body = _build_error_response(error_code, ERROR_MESSAGES[error_code])
    headers = {"X-Request-ID": request_id_var.get() or ""}

    # Copy all headers from the exception
    if hasattr(exc, "headers") and exc.headers:
        for key, value in exc.headers.items():
            headers[key] = value

    return JSONResponse(
        status_code=exc.status_code,
        content=response_body,
        headers=headers,
    )


async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle unhandled exceptions."""
    # Log the full exception server-side
    logger.exception("Unhandled exception", extra={"path": request.url.path})

    response_body = _build_error_response(
        ErrorCode.INTERNAL_ERROR,
        ERROR_MESSAGES[ErrorCode.INTERNAL_ERROR],
    )
    headers = {"X-Request-ID": request_id_var.get() or ""}

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=response_body,
        headers=headers,
    )
