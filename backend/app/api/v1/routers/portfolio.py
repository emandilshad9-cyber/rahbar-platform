"""Portfolio holdings and valuation endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status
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
from app.schemas.portfolio import (
    HoldingCreateRequest,
    HoldingCreateResponse,
    HoldingsPage,
    PortfolioSummaryResponse,
)
from app.services import portfolio_service
from app.services.adapters.fx_rate import FxAdapter
from app.services.adapters.gold_price import GoldPriceAdapter

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


@router.get("", status_code=status.HTTP_200_OK, response_model=PortfolioSummaryResponse)
def get_portfolio(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    gold_adapter: Annotated[GoldPriceAdapter, Depends(get_gold_adapter)],
    fx_adapter: Annotated[FxAdapter, Depends(get_fx_adapter)],
) -> PortfolioSummaryResponse:
    """Return the caller's portfolio totals, holdings and allocation."""
    return portfolio_service.get_summary(
        session, current_user.id, settings, gold_adapter, fx_adapter
    )


@router.get("/summary", status_code=status.HTTP_200_OK, response_model=PortfolioSummaryResponse)
def get_summary(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    gold_adapter: Annotated[GoldPriceAdapter, Depends(get_gold_adapter)],
    fx_adapter: Annotated[FxAdapter, Depends(get_fx_adapter)],
) -> PortfolioSummaryResponse:
    """Return the caller's portfolio summary."""
    return portfolio_service.get_summary(
        session, current_user.id, settings, gold_adapter, fx_adapter
    )


@router.get("/holdings", status_code=status.HTTP_200_OK, response_model=HoldingsPage)
def list_holdings(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    gold_adapter: Annotated[GoldPriceAdapter, Depends(get_gold_adapter)],
    fx_adapter: Annotated[FxAdapter, Depends(get_fx_adapter)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> HoldingsPage:
    """Return one page of the caller's holdings with valuations."""
    return portfolio_service.list_holdings(
        session,
        current_user.id,
        settings,
        gold_adapter,
        fx_adapter,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/holdings", status_code=status.HTTP_201_CREATED, response_model=HoldingCreateResponse
)
def create_holding(
    payload: HoldingCreateRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
) -> HoldingCreateResponse:
    """Log a gold holding for the caller."""
    return portfolio_service.add_holding(session, current_user.id, payload)


@router.delete(
    "/holdings/{holding_id}",
    status_code=status.HTTP_200_OK,
    response_model=PortfolioSummaryResponse,
)
def delete_holding(
    holding_id: Annotated[uuid.UUID, Path()],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    gold_adapter: Annotated[GoldPriceAdapter, Depends(get_gold_adapter)],
    fx_adapter: Annotated[FxAdapter, Depends(get_fx_adapter)],
) -> PortfolioSummaryResponse:
    """Delete one of the caller's holdings and return the updated summary."""
    return portfolio_service.delete_holding(
        session, current_user.id, holding_id, settings, gold_adapter, fx_adapter
    )
