"""Pure ASGI middleware for request ID, body size limit, and security headers."""

from __future__ import annotations

import json
import logging
import time
import uuid

from fastapi import status
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import ErrorCode, _build_error_response
from app.core.logging import request_id_var

logger = logging.getLogger(__name__)

MAX_REQUEST_BODY_BYTES = 1_048_576

INGESTION_STAGE_PATH = "/api/v1/admin/ingestion/stage"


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

        headers = dict(scope.get("headers", []))
        request_id_header = headers.get(b"x-request-id", b"").decode("utf-8")

        try:
            uuid.UUID(request_id_header)
            request_id = request_id_header
        except (ValueError, AttributeError):
            request_id = str(uuid.uuid4())

        request_id_var.set(request_id)

        scope["state"] = scope.get("state", {})
        scope["state"]["request_id"] = request_id

        start_time = time.time()
        status_code = 500

        async def send_with_request_id(message: Message) -> None:
            """Add request ID to response headers."""
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers_list = list(message.get("headers", []))

                headers_list = [
                    (name, value) for name, value in headers_list if name.lower() != b"x-request-id"
                ]

                headers_list.append((b"x-request-id", request_id.encode("utf-8")))
                message["headers"] = headers_list
            await send(message)

        await self.app(scope, receive, send_with_request_id)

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
                max_allowed = self._get_max_body_size(scope)

                if length > max_allowed:
                    error_body = _build_error_response(
                        ErrorCode.PAYLOAD_TOO_LARGE,
                        f"Request body exceeds maximum size of {max_allowed} bytes",
                    )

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

                    await send(
                        {
                            "type": "http.response.body",
                            "body": json.dumps(error_body).encode("utf-8"),
                        }
                    )
                    return
            except (ValueError, UnicodeDecodeError):
                pass

        await self.app(scope, receive, send)

    def _get_max_body_size(self, scope: Scope) -> int:
        """Return max body size based on route."""
        path = scope.get("path", "")
        method = scope.get("method", "")

        if method == "POST" and path == INGESTION_STAGE_PATH:
            settings = getattr(scope.get("app"), "state", None)
            if settings is not None:
                settings = getattr(settings, "settings", None)

            if settings is not None:
                ingestion_max_mb = getattr(settings, "INGESTION_MAX_FILE_SIZE_MB", 10)
            else:
                ingestion_max_mb = 10

            return (ingestion_max_mb * 1024 * 1024) + MAX_REQUEST_BODY_BYTES

        return MAX_REQUEST_BODY_BYTES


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

                headers_list.append((b"x-content-type-options", b"nosniff"))
                headers_list.append((b"x-frame-options", b"DENY"))
                headers_list.append((b"referrer-policy", b"no-referrer"))

                if self.app_env == "production":
                    headers_list.append(
                        (b"strict-transport-security", b"max-age=31536000; includeSubDomains")
                    )

                message["headers"] = headers_list

            await send(message)

        await self.app(scope, receive, send_with_security_headers)
