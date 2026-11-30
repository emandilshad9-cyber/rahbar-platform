"""Shariah-grounded chat endpoints (Whitepaper 7)."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import (
    get_chat_dependencies,
    get_current_user,
    get_db_session,
)
from app.schemas.auth import CurrentUser
from app.schemas.chat import (
    ChatMessageRequest,
    ChatMessageResponse,
    MessageListResponse,
    SessionCreateRequest,
    SessionListResponse,
    SessionResponse,
)
from app.services import chat_service, rag_service
from app.services.rag_service import ChatDependencies

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/sessions", status_code=status.HTTP_201_CREATED, response_model=SessionResponse)
def create_session(
    payload: SessionCreateRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
) -> SessionResponse:
    """Create a chat thread for the caller."""
    return chat_service.create_session(session, current_user.id, payload.title)


@router.get("/sessions", status_code=status.HTTP_200_OK, response_model=SessionListResponse)
def list_sessions(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SessionListResponse:
    """List the caller's chat threads for the sidebar."""
    return chat_service.list_sessions(session, current_user.id, limit=limit, offset=offset)


@router.get(
    "/sessions/{session_id}/messages",
    status_code=status.HTTP_200_OK,
    response_model=MessageListResponse,
)
def list_messages(
    session_id: Annotated[uuid.UUID, Path()],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
) -> MessageListResponse:
    """Return one owned thread's messages with their citations."""
    return chat_service.list_messages(session, current_user.id, session_id)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    session_id: Annotated[uuid.UUID, Path()],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
) -> Response:
    """Delete one owned thread and its messages."""
    chat_service.delete_session(session, current_user.id, session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/message", status_code=status.HTTP_200_OK, response_model=ChatMessageResponse)
def post_message(
    payload: ChatMessageRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
    deps: Annotated[ChatDependencies, Depends(get_chat_dependencies)],
) -> ChatMessageResponse:
    """Answer a question from the cited Shariah corpus."""
    return rag_service.answer(
        session=session,
        user_id=current_user.id,
        session_id=payload.session_id,
        raw_query=payload.query,
        asset_filter=payload.asset_filter.value if payload.asset_filter else None,
        deps=deps,
    )
