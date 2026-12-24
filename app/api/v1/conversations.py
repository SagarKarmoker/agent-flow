from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.conversation import (
    ConversationCreate,
    ConversationCreateResponse,
    ConversationResponse,
)
from app.services.conversation_service import ConversationService

router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.post(
    "", response_model=ConversationCreateResponse, status_code=status.HTTP_201_CREATED
)
async def create_conversation(
    payload: ConversationCreate,
    session: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = ConversationService(session)
    conversation, message = await service.create_conversation(
        user_id=user.id,
        title=payload.title,
        first_message=payload.first_message,
    )
    return {"conversation": conversation, "message": message}


@router.get(
    "", response_model=list[ConversationResponse], status_code=status.HTTP_200_OK
)
async def get_conversations(
    session: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    limit: int = 20,
    offset: int = 0,
):
    service = ConversationService(session)
    conversations = await service.get_conversations(
        user_id=user.id, limit=limit, offset=offset
    )
    return conversations
