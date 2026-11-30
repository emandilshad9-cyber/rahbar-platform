"""Gold market data endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import (
    get_app_settings,
    get_current_user,
    get_db_session,
    get_fx_adapter,
    get_gold_adapter,
)
from app.core.config import Settings
from app.schemas.auth import CurrentUser
from app.schemas.market import GoldCurrentResponse, GoldHistoryResponse, HistoryRange
from app.services import market_service
from app.services.adapters.fx_rate import FxAdapter
from app.services.adapters.gold_price import GoldPriceAdapter

router = APIRouter(prefix="/market/gold", tags=["market"])


@router.get("/current", status_code=status.HTTP_200_OK, response_model=GoldCurrentResponse)
def get_current_price(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    gold_adapter: Annotated[GoldPriceAdapter, Depends(get_gold_adapter)],
    fx_adapter: Annotated[FxAdapter, Depends(get_fx_adapter)],
) -> GoldCurrentResponse:
    """Return the current indicative gold benchmark price and change analytics."""
    return market_service.get_current_gold_price(session, settings, gold_adapter, fx_adapter)


@router.get("/history", status_code=status.HTTP_200_OK, response_model=GoldHistoryResponse)
def get_history(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
    history_range: Annotated[HistoryRange, Query(alias="range")] = HistoryRange.ONE_MONTH,
) -> GoldHistoryResponse:
    """Return the daily indicative benchmark price series for the requested range."""
    return market_service.get_gold_history(session, history_range)
