"""Per-user sliding-window rate limiting for chat.

In-memory by design for Release 1, matching ADR-004: one backend instance, no
Redis. The clock is injectable so tests are deterministic. State is keyed by
user id only, never by query content.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from app.core.errors import AppError, ErrorCode

logger = logging.getLogger(__name__)

MINUTE = timedelta(minutes=1)
DAY = timedelta(days=1)


def _utc_now() -> datetime:
    return datetime.now(tz=UTC)


@dataclass
class RateLimiter:
    """Counts recent calls per user against a minute and a day allowance."""

    per_minute: int
    per_day: int
    clock: Callable[[], datetime] = _utc_now
    _hits: dict[str, list[datetime]] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def _prune(self, key: str, now: datetime) -> list[datetime]:
        kept = [moment for moment in self._hits.get(key, []) if now - moment < DAY]
        self._hits[key] = kept
        return kept

    def check(self, key: str) -> None:
        """Record one call, raising 429 when an allowance is exhausted."""
        now = self.clock()
        with self._lock:
            recent = self._prune(key, now)
            in_minute = sum(1 for moment in recent if now - moment < MINUTE)

            if in_minute >= self.per_minute:
                raise self._limited(60)
            if len(recent) >= self.per_day:
                oldest = min(recent)
                retry_after = max(1, int((oldest + DAY - now).total_seconds()))
                raise self._limited(retry_after)

            recent.append(now)

    def _limited(self, retry_after: int) -> AppError:
        logger.warning("chat rate limit reached", extra={"retry_after": retry_after})
        return AppError(
            code=ErrorCode.RATE_LIMITED,
            status_code=429,
            headers={"Retry-After": str(retry_after)},
        )

    def remaining_this_minute(self, key: str) -> int:
        """Calls still allowed in the current minute window."""
        now = self.clock()
        with self._lock:
            recent = self._prune(key, now)
            used = sum(1 for moment in recent if now - moment < MINUTE)
        return max(0, self.per_minute - used)

    def reset(self, key: str | None = None) -> None:
        """Clear state for one user, or everyone."""
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)
