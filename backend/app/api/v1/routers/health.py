"""Health check endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db_session
from app.core.errors import AppError, ErrorCode
from app.schemas import HealthResponse, ReadinessResponse
from app.services import health_service

router = APIRouter(tags=["health"])


@router.get("/health", status_code=status.HTTP_200_OK, response_model=HealthResponse)
def health() -> HealthResponse:
    """Basic health check without database access."""
    return HealthResponse(status="ok")


@router.get("/health/ready", status_code=status.HTTP_200_OK, response_model=ReadinessResponse)
def readiness(session: Session = Depends(get_db_session)) -> ReadinessResponse:
    """Readiness check with pluggable component checks."""
    checks = health_service.run_readiness(session)

    # If any check failed, return 503 with failed check names
    failed_checks = [name for name, result in checks.items() if result == "failed"]
    if failed_checks:
        from app.core.errors import ErrorDetail

        details = [
            ErrorDetail(field="component", issue=f"{check} check failed") for check in failed_checks
        ]
        raise AppError(
            code=ErrorCode.SERVICE_UNAVAILABLE,
            message="One or more components are not ready",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )

    return ReadinessResponse(status="ok", checks=checks)
