"""Integration tests for request ID middleware."""

from __future__ import annotations

import uuid


def test_valid_uuid_echoed(client):
    """Test that valid UUID in header is echoed."""
    request_id = str(uuid.uuid4())

    response = client.get("/api/v1/health", headers={"X-Request-ID": request_id})

    assert response.headers.get("X-Request-ID") == request_id


def test_invalid_uuid_replaced(client):
    """Test that invalid UUID is replaced with generated UUID."""
    response = client.get("/api/v1/health", headers={"X-Request-ID": "not-a-uuid"})

    request_id = response.headers.get("X-Request-ID")
    assert request_id != "not-a-uuid"

    # Verify it's a valid UUID
    try:
        uuid.UUID(request_id)
    except ValueError as e:
        raise AssertionError(f"Generated request ID is not a valid UUID: {request_id}") from e


def test_absent_request_id_generated(client):
    """Test that absent request ID is generated."""
    response = client.get("/api/v1/health")

    request_id = response.headers.get("X-Request-ID")
    assert request_id

    # Verify it's a valid UUID
    try:
        uuid.UUID(request_id)
    except ValueError as e:
        raise AssertionError(f"Generated request ID is not a valid UUID: {request_id}") from e


def test_request_id_present_on_success(client):
    """Test that request ID is present on success responses."""
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert "X-Request-ID" in response.headers


def test_request_id_present_on_error(client):
    """Test that request ID is present on error responses."""
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    assert "X-Request-ID" in response.headers

    body = response.json()
    assert body["error"]["request_id"] == response.headers.get("X-Request-ID")
