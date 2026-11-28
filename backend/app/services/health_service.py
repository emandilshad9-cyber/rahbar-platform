"""Health service with pluggable readiness checks."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from app.repositories import health_repository

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


# Registry of readiness checks
_readiness_checks: dict[str, Callable[[Session], bool]] = {}


def register_check(name: str, check_fn: Callable[[Session], bool]) -> None:
    """Register a readiness check."""
    _readiness_checks[name] = check_fn


def run_readiness(session: Session) -> dict[str, str]:
    """Run all registered readiness checks.

    Returns:
        Dictionary mapping check name to "ok" or "failed".
    """
    results = {}
    for name, check_fn in _readiness_checks.items():
        try:
            if check_fn(session):
                results[name] = "ok"
            else:
                results[name] = "failed"
        except Exception:
            results[name] = "failed"

    return results


# Register database check by default
register_check("database", health_repository.ping)
