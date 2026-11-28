"""Pure ASGI middleware for request ID, body size limit, and security headers."""

from __future__ import annotations

import logging
import time
import uuid

from fastapi import status
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import ErrorCode, _build_error_response
from app.core.logging import request_id_var

logger = logging.getLogger(__name__)

# Maximum request body size (1 MB)
MAX_REQUEST_BODY_BYTES = 1_048_576


class RequestIDMiddleware:
    """Add request ID to context and response headers."""

    def __init__(self, app: ASGIApp) -> None:
        """Initialize middleware."""
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Process request with request ID."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Extract or generate request ID
        headers = dict(scope.get("headers", []))
        request_id_header = headers.get(b"x-request-id", b"").decode("utf-8")

        # Validate if it's a UUID, otherwise generate new one
        try:
            uuid.UUID(request_id_header)
            request_id = request_id_header
        except (ValueError, AttributeError):
            request_id = str(uuid.uuid4())

        # Store in context
        request_id_var.set(request_id)

        # Store in scope for other middleware/handlers
        scope["state"] = scope.get("state", {})
        scope["state"]["request_id"] = request_id

        # Track request timing
        start_time = time.time()
        status_code = 500

        async def send_with_request_id(message: Message) -> None:
            """Add request ID to response headers."""
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers_list = list(message.get("headers", []))

                # Remove any existing x-request-id headers (case-insensitive)
                headers_list = [
                    (name, value) for name, value in headers_list if name.lower() != b"x-request-id"
                ]

                # Add the current request ID
                headers_list.append((b"x-request-id", request_id.encode("utf-8")))
                message["headers"] = headers_list
            await send(message)

        await self.app(scope, receive, send_with_request_id)

        # Log request
        duration_ms = (time.time() - start_time) * 1000
        logger.info(
            "Request completed",
            extra={
                "method": scope["method"],
                "path": scope["path"],
                "status": status_code,
                "duration_ms": round(duration_ms, 2),
            },
        )


class BodySizeLimitMiddleware:
    """Reject requests with Content-Length exceeding the limit."""

    def __init__(self, app: ASGIApp) -> None:
        """Initialize middleware."""
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Check request body size."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length")

        if content_length:
            try:
                length = int(content_length.decode("utf-8"))
                if length > MAX_REQUEST_BODY_BYTES:
                    # Build error response
                    error_body = _build_error_response(
                        ErrorCode.PAYLOAD_TOO_LARGE,
                        f"Request body exceeds maximum size of {MAX_REQUEST_BODY_BYTES} bytes",
                    )

                    # Send error response
                    await send(
                        {
                            "type": "http.response.start",
                            "status": status.HTTP_413_CONTENT_TOO_LARGE,
                            "headers": [
                                (b"content-type", b"application/json"),
                                (
                                    b"x-request-id",
                                    (
                                        request_id_var.get().encode("utf-8")
                                        if request_id_var.get()
                                        else b""
                                    ),
                                ),
                            ],
                        }
                    )

                    import json

                    await send(
                        {
                            "type": "http.response.body",
                            "body": json.dumps(error_body).encode("utf-8"),
                        }
                    )
                    return
            except (ValueError, UnicodeDecodeError):
                pass  # Invalid Content-Length, let it pass and fail later if needed

        await self.app(scope, receive, send)


class SecurityHeadersMiddleware:
    """Add security headers to responses."""

    def __init__(self, app: ASGIApp, app_env: str = "development") -> None:
        """Initialize middleware."""
        self.app = app
        self.app_env = app_env

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Add security headers."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_security_headers(message: Message) -> None:
            """Add security headers to response."""
            if message["type"] == "http.response.start":
                headers_list = list(message.get("headers", []))

                # Always add these headers
                headers_list.append((b"x-content-type-options", b"nosniff"))
                headers_list.append((b"x-frame-options", b"DENY"))
                headers_list.append((b"referrer-policy", b"no-referrer"))

                # Add HSTS only in production
                if self.app_env == "production":
                    headers_list.append(
                        (b"strict-transport-security", b"max-age=31536000; includeSubDomains")
                    )

                message["headers"] = headers_list

            await send(message)

        await self.app(scope, receive, send_with_security_headers)
