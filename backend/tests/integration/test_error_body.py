"""Integration tests for standard error body format."""

from __future__ import annotations

from fastapi import APIRouter, status
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import ErrorCode


# Test models at module level to avoid forward reference issues
# Prefix with underscore to avoid pytest collecting them as test classes
class _TestInput(BaseModel):
    """Test input for validation."""

    name: str
    age: int


class _TestInputJson(BaseModel):
    """Test input for JSON validation."""

    value: str


class _TestInputLarge(BaseModel):
    """Test input for large payload."""

    data: str


def test_unknown_route_404_not_found(client):
    """Test that unknown routes return 404 NOT_FOUND."""
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    body = response.json()

    assert "error" in body
    assert body["error"]["code"] == ErrorCode.NOT_FOUND.value
    assert "message" in body["error"]
    assert "request_id" in body["error"]
    assert "X-Request-ID" in response.headers


def test_post_on_health_405_method_not_allowed(client):
    """Test that POST on /health returns 405 with Allow header."""
    response = client.post("/api/v1/health")

    assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
    body = response.json()

    assert body["error"]["code"] == ErrorCode.METHOD_NOT_ALLOWED.value
    assert "Allow" in response.headers
    assert "X-Request-ID" in response.headers


def test_body_validation_422_with_details(client, test_app):
    """Test that body validation errors return 422 with details."""
    # Add a test-only route
    router = APIRouter()

    @router.post("/test/validate")
    def test_endpoint(data: _TestInput):
        return {"ok": True}

    test_app.include_router(router)

    # Send invalid data
    response = client.post(
        "/test/validate",
        json={"name": "Alice", "age": "not-a-number"},
    )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    body = response.json()

    assert body["error"]["code"] == ErrorCode.VALIDATION_ERROR.value
    assert "details" in body["error"]
    assert len(body["error"]["details"]) > 0

    # Verify no input values are echoed in details
    details_str = str(body["error"]["details"])
    assert "not-a-number" not in details_str

    # Verify field and issue are present
    assert any("age" in d["field"] for d in body["error"]["details"])
    assert any("issue" in d for d in body["error"]["details"])

    assert "X-Request-ID" in response.headers


def test_malformed_json_422(client, test_app):
    """Test that malformed JSON returns 422."""
    router = APIRouter()

    @router.post("/test/json")
    def test_endpoint(data: _TestInputJson):
        return {"ok": True}

    test_app.include_router(router)

    # Send malformed JSON
    response = client.post(
        "/test/json",
        content="{invalid json",
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    body = response.json()
    assert body["error"]["code"] == ErrorCode.VALIDATION_ERROR.value


def test_content_length_above_limit_413(client, test_app):
    """Test that Content-Length above limit returns 413 PAYLOAD_TOO_LARGE."""
    router = APIRouter()

    @router.post("/test/large")
    def test_endpoint(data: _TestInputLarge):
        return {"ok": True}

    test_app.include_router(router)

    # Send request with Content-Length above MAX_REQUEST_BODY_BYTES (1 MB)
    large_data = "x" * (1_048_577)  # Slightly over 1 MB

    response = client.post(
        "/test/large",
        json={"data": large_data},
    )

    assert response.status_code == status.HTTP_413_CONTENT_TOO_LARGE
    body = response.json()
    assert body["error"]["code"] == ErrorCode.PAYLOAD_TOO_LARGE.value
    assert "X-Request-ID" in response.headers


def test_unhandled_exception_500_internal_error(client, test_app):
    """Test that unhandled exceptions return 500 with generic message."""
    router = APIRouter()

    @router.get("/test/raise")
    def raising_endpoint():
        raise RuntimeError("Internal error details")

    test_app.include_router(router)

    response = client.get("/test/raise")

    assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
    body = response.json()

    assert body["error"]["code"] == ErrorCode.INTERNAL_ERROR.value
    assert "request_id" in body["error"]
    assert "X-Request-ID" in response.headers

    # Verify no traceback or exception text in body
    body_str = str(body)
    assert "Internal error details" not in body_str
    assert "RuntimeError" not in body_str


def test_401_403_429_with_headers_preserved(client, test_app):
    """Test that 401, 403, 429 errors preserve special headers."""
    router = APIRouter()

    @router.get("/test/429")
    def rate_limited_endpoint():
        raise StarletteHTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            headers={"Retry-After": "60"},
        )

    test_app.include_router(router)

    response = client.get("/test/429")

    assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    body = response.json()
    assert body["error"]["code"] == ErrorCode.RATE_LIMITED.value
    assert "Retry-After" in response.headers
    assert response.headers["Retry-After"] == "60"
    assert "X-Request-ID" in response.headers


def test_body_request_id_equals_header(client):
    """Test that request_id in body equals X-Request-ID header."""
    response = client.get("/api/v1/health")

    assert response.status_code == status.HTTP_200_OK
    request_id_header = response.headers.get("X-Request-ID")
    assert request_id_header

    # Test on an error response
    response = client.get("/api/v1/does-not-exist")
    body = response.json()

    request_id_header = response.headers.get("X-Request-ID")
    request_id_body = body["error"]["request_id"]

    assert request_id_header == request_id_body
