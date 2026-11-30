"""Portfolio service: holding validation, canonical conversion and unrealised P/L.

Formulas follow Whitepaper 5.6. Totals are summed unrounded and rounded once at
presentation.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from app.core.enums import AssetClass, EntryUnit
from app.core.errors import AppError, ErrorCode, ErrorDetail
from app.repositories import gold_price_history_repository, portfolio_holding_repository
from app.schemas.portfolio import (
    AllocationEntry,
    HoldingCreateRequest,
    HoldingCreateResponse,
    HoldingRecord,
    HoldingsPage,
    HoldingValuation,
    HoldingWarning,
    PortfolioSummaryResponse,
    PriceMeta,
)
from app.services import gold_math, market_service

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from app.core.config import Settings
    from app.models.portfolio_holding import PortfolioHolding
    from app.services.adapters.fx_rate import FxAdapter
    from app.services.adapters.gold_price import GoldPriceAdapter

MAX_QUANTITY_GRAMS = Decimal("100000")
HUNDRED = Decimal("100")
PRICE_DEVIATION_THRESHOLD = Decimal("0.25")
SUPPORTED_UNITS = (EntryUnit.TOLA, EntryUnit.GRAM, EntryUnit.TEN_GRAM)
ZERO = Decimal("0")


def _validation_error(field: str, issue: str) -> AppError:
    """Build a 422 validation error carrying one field detail."""
    return AppError(
        code=ErrorCode.VALIDATION_ERROR,
        status_code=422,
        details=[ErrorDetail(field=field, issue=issue)],
    )


def _quantity_tola(quantity_grams: Decimal) -> Decimal:
    """Convert canonical grams to tola."""
    return quantity_grams / gold_math.TOLA_GRAMS


def _invested(holding: PortfolioHolding) -> Decimal:
    """Invested amount from what the user entered, so it is exact."""
    return holding.entered_price_pkr * holding.entered_quantity


def _to_record(holding: PortfolioHolding) -> HoldingRecord:
    """Map a stored holding to its record DTO."""
    return HoldingRecord(
        id=holding.id,
        asset_class=holding.asset_class,
        entered_quantity=holding.entered_quantity,
        entered_unit=holding.entered_unit,
        entered_price_pkr=holding.entered_price_pkr,
        purchase_date=holding.purchase_date,
        quantity_grams=holding.quantity,
        quantity_tola=_quantity_tola(holding.quantity),
        buy_price_per_gram=holding.buy_price_pkr,
        total_invested=_invested(holding),
        created_at=holding.created_at,
    )


def _validate_request(payload: HoldingCreateRequest, today: date) -> Decimal:
    """Validate a create request and return the canonical quantity in grams."""
    if payload.asset_class is not AssetClass.GOLD:
        raise _validation_error("asset_class", "Only GOLD is supported in this release")

    if payload.unit not in SUPPORTED_UNITS:
        raise _validation_error("unit", "Unit must be one of TOLA, GRAM, TEN_GRAM")

    if payload.purchase_date > today:
        raise _validation_error("purchase_date", "Purchase date cannot be in the future")

    quantity_grams = gold_math.to_grams(payload.quantity, payload.unit)
    if quantity_grams > MAX_QUANTITY_GRAMS:
        raise _validation_error("quantity", "Quantity cannot exceed 100000 grams")

    return quantity_grams


def _price_deviation_warnings(
    session: Session,
    buy_price_per_gram: Decimal,
    purchase_date: date,
) -> list[HoldingWarning]:
    """Warn when the entered price is far from the benchmark on the purchase date.

    Skipped when no benchmark row exists on or before the purchase date.
    """
    benchmark = gold_price_history_repository.get_on_or_before(session, purchase_date)
    if benchmark is None or benchmark.pkr_per_gram <= 0:
        return []

    deviation = abs(buy_price_per_gram - benchmark.pkr_per_gram) / benchmark.pkr_per_gram
    if deviation > PRICE_DEVIATION_THRESHOLD:
        return [HoldingWarning.PRICE_DEVIATION]
    return []


def add_holding(
    session: Session,
    user_id: uuid.UUID,
    payload: HoldingCreateRequest,
    now: datetime | None = None,
) -> HoldingCreateResponse:
    """Validate, convert and persist a holding.

    Services own the transaction: this function commits.
    """
    today = market_service.local_today(now)
    quantity_grams = _validate_request(payload, today)
    buy_price_per_gram = gold_math.price_per_gram(payload.buy_price_pkr, payload.unit)

    warnings = _price_deviation_warnings(session, buy_price_per_gram, payload.purchase_date)

    holding = portfolio_holding_repository.create(
        session,
        user_id=user_id,
        asset_class=payload.asset_class,
        quantity=quantity_grams,
        buy_price_pkr=buy_price_per_gram,
        entered_quantity=payload.quantity,
        entered_price_pkr=payload.buy_price_pkr,
        entered_unit=payload.unit,
        purchase_date=payload.purchase_date,
    )

    response = HoldingCreateResponse(holding=_to_record(holding), warnings=warnings)
    session.commit()
    return response


def _value_holding(
    holding: PortfolioHolding,
    price_per_gram: Decimal,
) -> tuple[Decimal, Decimal, Decimal | None]:
    """Return current value, unrealised P/L and return percent for one holding."""
    invested = _invested(holding)
    current_value = price_per_gram * holding.quantity
    unrealised_pl = current_value - invested
    if invested == 0:
        return current_value, unrealised_pl, None
    return current_value, unrealised_pl, unrealised_pl / invested * HUNDRED


def _to_valuation(
    holding: PortfolioHolding,
    price_per_gram: Decimal,
    total_portfolio_value: Decimal,
) -> HoldingValuation:
    """Map a stored holding to its valuation DTO."""
    current_value, unrealised_pl, return_pct = _value_holding(holding, price_per_gram)
    weight_pct = (
        None if total_portfolio_value == 0 else current_value / total_portfolio_value * HUNDRED
    )

    return HoldingValuation(
        id=holding.id,
        asset_class=holding.asset_class,
        entered_quantity=holding.entered_quantity,
        entered_unit=holding.entered_unit,
        entered_price_pkr=holding.entered_price_pkr,
        purchase_date=holding.purchase_date,
        quantity_grams=holding.quantity,
        quantity_tola=_quantity_tola(holding.quantity),
        buy_price_per_gram=holding.buy_price_pkr,
        total_invested=_invested(holding),
        current_value=current_value,
        unrealised_pl=unrealised_pl,
        unrealised_return_pct=return_pct,
        portfolio_weight_pct=weight_pct,
    )


def _empty_summary() -> PortfolioSummaryResponse:
    """A portfolio with no holdings reports zeros and no price metadata."""
    return PortfolioSummaryResponse(
        total_invested=ZERO,
        current_value=ZERO,
        net_pl=ZERO,
        net_pl_pct=None,
        total_grams=ZERO,
        total_tola=ZERO,
        holdings_count=0,
        holdings=[],
        allocation=[],
        price_meta=None,
    )


def _current_price(
    session: Session,
    settings: Settings,
    gold_adapter: GoldPriceAdapter,
    fx_adapter: FxAdapter,
    now: datetime | None,
) -> tuple[Decimal, PriceMeta]:
    """Fetch the benchmark price for valuation along with its provenance."""
    price = market_service.get_current_gold_price(
        session, settings, gold_adapter, fx_adapter, now=now
    )
    meta = PriceMeta(
        pkr_per_gram=price.pkr_per_gram,
        fetched_at=price.fetched_at,
        source=price.source,
        is_stale=price.is_stale,
    )
    return price.pkr_per_gram, meta


def get_summary(
    session: Session,
    user_id: uuid.UUID,
    settings: Settings,
    gold_adapter: GoldPriceAdapter,
    fx_adapter: FxAdapter,
    now: datetime | None = None,
) -> PortfolioSummaryResponse:
    """Compute totals, per-holding valuations and allocation for one user.

    Raises PRICE_UNAVAILABLE only when holdings exist and no price can be served.
    """
    holdings = portfolio_holding_repository.list_for_user(session, user_id, limit=1000, offset=0)
    if not holdings:
        return _empty_summary()

    price_per_gram, price_meta = _current_price(
        session, settings, gold_adapter, fx_adapter, now
    )

    total_value = sum((price_per_gram * h.quantity for h in holdings), ZERO)
    valuations = [_to_valuation(h, price_per_gram, total_value) for h in holdings]

    total_invested = sum((_invested(h) for h in holdings), ZERO)
    total_grams = sum((h.quantity for h in holdings), ZERO)
    net_pl = total_value - total_invested
    net_pl_pct = None if total_invested == 0 else net_pl / total_invested * HUNDRED

    return PortfolioSummaryResponse(
        total_invested=total_invested,
        current_value=total_value,
        net_pl=net_pl,
        net_pl_pct=net_pl_pct,
        total_grams=total_grams,
        total_tola=_quantity_tola(total_grams),
        holdings_count=len(holdings),
        holdings=valuations,
        allocation=_allocation(valuations, total_value),
        price_meta=price_meta,
    )


def _allocation(
    valuations: list[HoldingValuation], total_value: Decimal
) -> list[AllocationEntry]:
    """Group current value by asset class."""
    totals: dict[AssetClass, Decimal] = {}
    for valuation in valuations:
        totals[valuation.asset_class] = (
            totals.get(valuation.asset_class, ZERO) + valuation.current_value
        )

    return [
        AllocationEntry(
            asset_class=asset_class,
            current_value=value,
            weight_pct=None if total_value == 0 else value / total_value * HUNDRED,
        )
        for asset_class, value in totals.items()
    ]


def list_holdings(
    session: Session,
    user_id: uuid.UUID,
    settings: Settings,
    gold_adapter: GoldPriceAdapter,
    fx_adapter: FxAdapter,
    limit: int = 20,
    offset: int = 0,
    now: datetime | None = None,
) -> HoldingsPage:
    """Return one page of the caller's holdings with valuations."""
    total = portfolio_holding_repository.count_for_user(session, user_id)
    holdings = portfolio_holding_repository.list_for_user(
        session, user_id, limit=limit, offset=offset
    )
    if not holdings:
        return HoldingsPage(items=[], total=total, limit=limit, offset=offset)

    price_per_gram, _ = _current_price(session, settings, gold_adapter, fx_adapter, now)
    page_value = sum((price_per_gram * h.quantity for h in holdings), ZERO)
    items = [_to_valuation(h, price_per_gram, page_value) for h in holdings]

    return HoldingsPage(items=items, total=total, limit=limit, offset=offset)


def delete_holding(
    session: Session,
    user_id: uuid.UUID,
    holding_id: uuid.UUID,
    settings: Settings,
    gold_adapter: GoldPriceAdapter,
    fx_adapter: FxAdapter,
    now: datetime | None = None,
) -> PortfolioSummaryResponse:
    """Delete one owned holding and return the updated summary.

    A holding owned by another user is indistinguishable from a missing one.
    """
    deleted = portfolio_holding_repository.delete_for_user(session, holding_id, user_id)
    if not deleted:
        raise AppError(code=ErrorCode.NOT_FOUND, status_code=404)

    session.commit()
    return get_summary(session, user_id, settings, gold_adapter, fx_adapter, now=now)
