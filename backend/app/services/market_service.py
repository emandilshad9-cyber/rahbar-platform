"""Gold market service: cache-first price retrieval, persistence and analytics."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from app.core.enums import PriceSource
from app.core.errors import AppError, ErrorCode
from app.repositories import gold_price_history_repository
from app.schemas.market import (
    GoldCurrentResponse,
    GoldHistoryPoint,
    GoldHistoryResponse,
    HistoryRange,
    PriceChange,
    PriceOrigin,
)
from app.services import gold_math
from app.services.adapters.provider_http import ProviderError

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from app.core.config import Settings
    from app.models.gold_price_history import GoldPriceHistory
    from app.services.adapters.fx_rate import FxAdapter
    from app.services.adapters.gold_price import GoldPriceAdapter

PAKISTAN_TZ = ZoneInfo("Asia/Karachi")

RANGE_DAYS: dict[HistoryRange, int | None] = {
    HistoryRange.ONE_MONTH: 30,
    HistoryRange.THREE_MONTHS: 90,
    HistoryRange.SIX_MONTHS: 180,
    HistoryRange.ONE_YEAR: 365,
    HistoryRange.ALL: None,
}


def local_today(now: datetime | None = None) -> date:
    """Return the current date in Asia/Karachi, the user-facing trading day."""
    moment = now or datetime.now(tz=UTC)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(PAKISTAN_TZ).date()


def _as_aware(moment: datetime) -> datetime:
    """Treat a naive timestamp as UTC."""
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)


def _per_tola_from_gram(pkr_per_gram: Decimal) -> Decimal:
    """Derive the per-tola price from a stored per-gram price."""
    return pkr_per_gram * gold_math.TOLA_GRAMS


def _per_10g_from_gram(pkr_per_gram: Decimal) -> Decimal:
    """Derive the per-10-gram price from a stored per-gram price."""
    return pkr_per_gram * gold_math.TEN_GRAMS


def _to_price_points(rows: list[GoldPriceHistory]) -> list[gold_math.PricePoint]:
    """Map stored rows to gold_math price points."""
    return [
        gold_math.PricePoint(price_date=row.price_date, pkr_per_gram=row.pkr_per_gram)
        for row in rows
    ]


def _to_change_dtos(results: list[gold_math.ChangeResult]) -> list[PriceChange]:
    """Map gold_math change results to response DTOs."""
    return [
        PriceChange(
            window=result.window.value,
            available=result.available,
            reason=None if result.reason is None else result.reason.value,
            from_date=result.from_date,
            from_price=result.from_price,
            to_price=result.to_price,
            change_pct=result.change_pct,
        )
        for result in results
    ]


def _is_fresh(row: GoldPriceHistory, ttl_seconds: int, now: datetime) -> bool:
    """A row is fresh while it is inside the configured TTL."""
    age = now - _as_aware(row.created_at)
    return age <= timedelta(seconds=ttl_seconds) and age >= timedelta(0)


def _build_response(
    session: Session,
    row: GoldPriceHistory,
    origin: PriceOrigin,
    is_stale: bool,
    today: date,
    pkr_per_tola: Decimal | None = None,
    pkr_per_10g: Decimal | None = None,
) -> GoldCurrentResponse:
    """Assemble the current-price response with change analytics."""
    rows = gold_price_history_repository.list_until(session, today)
    points = _to_price_points(rows)
    changes = _to_change_dtos(gold_math.compute_all_changes(points, today))
    high_low = gold_math.high_low_365d(points, today)

    if pkr_per_tola is None:
        pkr_per_tola = _per_tola_from_gram(row.pkr_per_gram)
    if pkr_per_10g is None:
        pkr_per_10g = _per_10g_from_gram(row.pkr_per_gram)

    return GoldCurrentResponse(
        pkr_per_tola=pkr_per_tola,
        pkr_per_10g=pkr_per_10g,
        pkr_per_gram=row.pkr_per_gram,
        usd_per_oz=row.usd_per_oz,
        usd_pkr=row.usd_pkr,
        price_date=row.price_date,
        fetched_at=_as_aware(row.created_at),
        source=origin,
        is_stale=is_stale,
        changes=changes,
        high_365d=high_low.high,
        low_365d=high_low.low,
    )


def get_current_gold_price(
    session: Session,
    settings: Settings,
    gold_adapter: GoldPriceAdapter,
    fx_adapter: FxAdapter,
    now: datetime | None = None,
) -> GoldCurrentResponse:
    """Return the current indicative gold price using the fallback chain.

    Order: fresh stored snapshot, then live providers, then the stored snapshot
    for today even if stale, then the latest stored row. Raises
    PRICE_UNAVAILABLE only when no price has ever been stored.
    """
    moment = _as_aware(now or datetime.now(tz=UTC))
    today = local_today(moment)

    today_row = gold_price_history_repository.get_by_date(session, today)
    if today_row is not None and _is_fresh(today_row, settings.GOLD_PRICE_TTL_SECONDS, moment):
        return _build_response(
            session, today_row, PriceOrigin.CACHE, is_stale=False, today=today
        )

    try:
        gold_quote = gold_adapter.fetch()
        fx_quote = fx_adapter.fetch()
    except ProviderError:
        return _fallback_response(session, today)

    pkr_per_gram = gold_math.pkr_per_gram(gold_quote.usd_per_oz, fx_quote.usd_pkr)
    pkr_per_tola = gold_math.pkr_per_tola(gold_quote.usd_per_oz, fx_quote.usd_pkr)
    pkr_per_10g = gold_math.pkr_per_10g(gold_quote.usd_per_oz, fx_quote.usd_pkr)

    row = gold_price_history_repository.upsert_by_date(
        session,
        price_date=today,
        pkr_per_gram=pkr_per_gram,
        source=PriceSource.LIVE_API,
        usd_per_oz=gold_quote.usd_per_oz,
        usd_pkr=fx_quote.usd_pkr,
    )
    row.created_at = moment
    session.flush()

    response = _build_response(
        session,
        row,
        PriceOrigin.LIVE_API,
        is_stale=False,
        today=today,
        pkr_per_tola=pkr_per_tola,
        pkr_per_10g=pkr_per_10g,
    )
    session.commit()
    return response


def _fallback_response(session: Session, today: date) -> GoldCurrentResponse:
    """Serve a stale stored price, or fail when the database has none."""
    today_row = gold_price_history_repository.get_by_date(session, today)
    if today_row is not None:
        return _build_response(session, today_row, PriceOrigin.CACHE, is_stale=True, today=today)

    latest = gold_price_history_repository.get_latest(session)
    if latest is None:
        raise AppError(
            code=ErrorCode.PRICE_UNAVAILABLE,
            status_code=503,
        )

    return _build_response(
        session, latest, PriceOrigin.HISTORY_FALLBACK, is_stale=True, today=today
    )


def get_gold_history(
    session: Session,
    history_range: HistoryRange,
    now: datetime | None = None,
) -> GoldHistoryResponse:
    """Return the daily benchmark price series for a range, oldest first."""
    today = local_today(now)
    window_days = RANGE_DAYS[history_range]

    if window_days is None:
        rows = gold_price_history_repository.list_until(session, today)
    else:
        rows = gold_price_history_repository.list_between(
            session, today - timedelta(days=window_days), today
        )

    points = [
        GoldHistoryPoint(
            date=row.price_date,
            pkr_per_tola=_per_tola_from_gram(row.pkr_per_gram),
            pkr_per_10g=_per_10g_from_gram(row.pkr_per_gram),
        )
        for row in rows
    ]

    return GoldHistoryResponse(
        range=history_range,
        start_date=points[0].date if points else None,
        end_date=points[-1].date if points else None,
        count=len(points),
        points=points,
    )
