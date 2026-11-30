"""Pure Decimal gold domain math: benchmark prices, unit conversion and history analytics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import TYPE_CHECKING

from app.core.enums import EntryUnit

if TYPE_CHECKING:
    from collections.abc import Sequence

TROY_OUNCE_GRAMS = Decimal("31.1034768")
TOLA_GRAMS = Decimal("11.6638038")
TEN_GRAMS = Decimal("10")
HUNDRED = Decimal("100")
MONEY_QUANTUM = Decimal("0.01")

UNIT_GRAMS: dict[EntryUnit, Decimal] = {
    EntryUnit.TOLA: TOLA_GRAMS,
    EntryUnit.GRAM: Decimal("1"),
    EntryUnit.TEN_GRAM: TEN_GRAMS,
}


class ChangeWindow(StrEnum):
    """History windows for percentage-change analytics."""

    D7 = "7D"
    D30 = "30D"
    D90 = "90D"
    D180 = "180D"
    D365 = "365D"
    SINCE_START = "SINCE_START"


WINDOW_DAYS: dict[ChangeWindow, int] = {
    ChangeWindow.D7: 7,
    ChangeWindow.D30: 30,
    ChangeWindow.D90: 90,
    ChangeWindow.D180: 180,
    ChangeWindow.D365: 365,
}


class UnavailableReason(StrEnum):
    """Why a change window cannot be computed."""

    NO_HISTORY = "NO_HISTORY"
    HISTORY_TOO_SHORT = "HISTORY_TOO_SHORT"
    ZERO_BASE_PRICE = "ZERO_BASE_PRICE"


@dataclass(frozen=True)
class PricePoint:
    """One daily benchmark price in PKR per gram."""

    price_date: date
    pkr_per_gram: Decimal


@dataclass(frozen=True)
class ChangeResult:
    """Percentage change over one window; values are None when unavailable."""

    window: ChangeWindow
    available: bool
    reason: UnavailableReason | None
    from_date: date | None
    from_price: Decimal | None
    to_price: Decimal | None
    change_pct: Decimal | None


@dataclass(frozen=True)
class HighLow:
    """Highest and lowest PKR-per-gram price in the 365 days up to today."""

    high: Decimal | None
    low: Decimal | None


def _require_decimal(name: str, value: object) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise TypeError(f"{name} must be Decimal, got {type(value).__name__}")
    return value


def _require_date(name: str, value: object) -> date:
    if not isinstance(value, date):
        raise TypeError(f"{name} must be date, got {type(value).__name__}")
    return value


def _unit_factor(unit: EntryUnit) -> Decimal:
    if not isinstance(unit, EntryUnit):
        raise TypeError(f"unit must be EntryUnit, got {type(unit).__name__}")
    factor = UNIT_GRAMS.get(unit)
    if factor is None:
        raise ValueError(f"unit {unit.value} is not valid for gold")
    return factor


def _benchmark(usd_per_oz: Decimal, usd_pkr: Decimal, grams: Decimal) -> Decimal:
    _require_decimal("usd_per_oz", usd_per_oz)
    _require_decimal("usd_pkr", usd_pkr)
    return usd_per_oz * usd_pkr * grams / TROY_OUNCE_GRAMS


def pkr_per_gram(usd_per_oz: Decimal, usd_pkr: Decimal) -> Decimal:
    """Return the indicative PKR price of one gram of 999 fine gold."""
    return _benchmark(usd_per_oz, usd_pkr, Decimal("1"))


def pkr_per_tola(usd_per_oz: Decimal, usd_pkr: Decimal) -> Decimal:
    """Return the indicative PKR price of one tola of 999 fine gold."""
    return _benchmark(usd_per_oz, usd_pkr, TOLA_GRAMS)


def pkr_per_10g(usd_per_oz: Decimal, usd_pkr: Decimal) -> Decimal:
    """Return the indicative PKR price of ten grams of 999 fine gold."""
    return _benchmark(usd_per_oz, usd_pkr, TEN_GRAMS)


def to_grams(quantity: Decimal, unit: EntryUnit) -> Decimal:
    """Convert a quantity in an entry unit to grams."""
    _require_decimal("quantity", quantity)
    return quantity * _unit_factor(unit)


def price_per_gram(price_per_entered_unit: Decimal, unit: EntryUnit) -> Decimal:
    """Convert a PKR price per entry unit to a PKR price per gram."""
    _require_decimal("price_per_entered_unit", price_per_entered_unit)
    return price_per_entered_unit / _unit_factor(unit)


def round_money(value: Decimal) -> Decimal:
    """Round to 2 decimals with ROUND_HALF_UP; use only at the presentation layer."""
    _require_decimal("value", value)
    return value.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def find_on_or_before(points: Sequence[PricePoint], target_date: date) -> PricePoint | None:
    """Return the latest point dated on or before target_date, or None."""
    _require_date("target_date", target_date)
    found: PricePoint | None = None
    for point in points:
        if point.price_date > target_date:
            break
        found = point
    return found


def _unavailable(window: ChangeWindow, reason: UnavailableReason) -> ChangeResult:
    return ChangeResult(
        window=window,
        available=False,
        reason=reason,
        from_date=None,
        from_price=None,
        to_price=None,
        change_pct=None,
    )


def compute_change(points: Sequence[PricePoint], today: date, window: ChangeWindow) -> ChangeResult:
    """Compute the percentage change for one window from history sorted by date ascending."""
    _require_date("today", today)
    if not isinstance(window, ChangeWindow):
        raise TypeError(f"window must be ChangeWindow, got {type(window).__name__}")
    to_point = find_on_or_before(points, today)
    if to_point is None:
        return _unavailable(window, UnavailableReason.NO_HISTORY)
    if window is ChangeWindow.SINCE_START:
        from_point: PricePoint | None = points[0]
    else:
        from_point = find_on_or_before(points, today - timedelta(days=WINDOW_DAYS[window]))
    if from_point is None or from_point.price_date == to_point.price_date:
        return _unavailable(window, UnavailableReason.HISTORY_TOO_SHORT)
    from_price = _require_decimal("pkr_per_gram", from_point.pkr_per_gram)
    to_price = _require_decimal("pkr_per_gram", to_point.pkr_per_gram)
    if from_price == 0:
        return _unavailable(window, UnavailableReason.ZERO_BASE_PRICE)
    return ChangeResult(
        window=window,
        available=True,
        reason=None,
        from_date=from_point.price_date,
        from_price=from_price,
        to_price=to_price,
        change_pct=(to_price - from_price) / from_price * HUNDRED,
    )


def compute_all_changes(points: Sequence[PricePoint], today: date) -> list[ChangeResult]:
    """Compute every change window in display order."""
    return [compute_change(points, today, window) for window in ChangeWindow]


def high_low_365d(points: Sequence[PricePoint], today: date) -> HighLow:
    """Return the high and low price over the 365 days ending on today, inclusive."""
    _require_date("today", today)
    start = today - timedelta(days=WINDOW_DAYS[ChangeWindow.D365])
    prices = [
        _require_decimal("pkr_per_gram", point.pkr_per_gram)
        for point in points
        if start <= point.price_date <= today
    ]
    if not prices:
        return HighLow(high=None, low=None)
    return HighLow(high=max(prices), low=min(prices))
