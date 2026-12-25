from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Header, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.conversation import (
    ConversationCreate,
    ConversationCreateResponse,
    ConversationResponse,
    MessageResponse,
)
from app.services.conversation_service import ConversationService
from app.schemas.message import MessageCreate

router = APIRouter(prefix="/conversations", tags=["Conversations"])


# Idempotency-Key will be given by the client to ensure that the same request is not processed multiple times.
@router.post(
    "",
    response_model=ConversationCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    payload: ConversationCreate,
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=1,
        max_length=255,
    ),
    session: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = ConversationService(session)

    return await service.create_conversation(
        user_id=user.id,
        title=payload.title,
        first_message=payload.first_message,
        idempotency_key=idempotency_key,
    )


@router.post(
    "/{conversation_id}/messages",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def send_message(
    conversation_id: UUID,
    payload: MessageCreate,
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=1,
        max_length=255,
    ),
    session: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = ConversationService(session)

    return await service.send_message(
        user_id=user.id,
        conversation_id=conversation_id,
        content=payload.content,
        idempotency_key=idempotency_key,
    )

@router.get(
    "", response_model=list[ConversationResponse], status_code=status.HTTP_200_OK
)
async def get_conversations(
    session: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    service = ConversationService(session)
    conversations = await service.get_conversations(
        user_id=user.id, limit=limit, offset=offset
    )
    return conversations

@router.get(
    "/{conversation_id}/messages",
    response_model=list[MessageResponse],
    status_code=status.HTTP_200_OK,
)
async def get_messages(
    conversation_id: UUID,
    session: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    service = ConversationService(session)
    messages = await service.get_messages(
        user_id=user.id, conversation_id=conversation_id, limit=limit, offset=offset
    )
    return messages


@router.delete(
    "/{conversation_id}",
    status_code=status.HTTP_200_OK,
)
async def delete_conversation(
    conversation_id: UUID,
    session: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = ConversationService(session)
    success = await service.delete_conversation(
        user_id=user.id, conversation_id=conversation_id
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found or already deleted.",
        )
    return {"detail": "Conversation deleted successfully."}