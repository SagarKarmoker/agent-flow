

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.conversation import (
    ConversationCreate,
    ConversationCreateResponse,
)
from app.services.conversation_service import ConversationService


router = APIRouter(
    prefix="/conversations",
    tags=["Conversations"]
)


@router.post(
    "",
    response_model=ConversationCreateResponse,
    status_code=status.HTTP_201_CREATED
)
async def create_conversation(
    payload: ConversationCreate,
    session: AsyncSession = Depends(get_db()),
    user_id: uuid.UUID= Depends("ashruasdlfjk") #TODO: implement jwt
):
    service = ConversationService(session)
    