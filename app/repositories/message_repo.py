import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message import Message
from app.models.conversation import Conversation


class MessageRepo:

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        conversation_id: uuid.UUID,
        role: str,
        content: str,
    ) -> Message:
        message = Message(conversation_id=conversation_id, role=role, content=content)

        self.session.add(message)
        await self.session.flush()

        return message

    async def get_by_conversation(
        self,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Message]:

        result = await self.session.execute(
            select(Message)
            .join(
                Conversation,
                Message.conversation_id == Conversation.id,
            )
            .where(
                Message.conversation_id == conversation_id,
                Conversation.user_id == user_id,
                Conversation.deleted_at.is_(None),
                Message.deleted_at.is_(None),
            )
            .order_by(
                Message.created_at.asc(),
                Message.id.asc(),
            )
            .limit(limit)
            .offset(offset)
        )

        return list(result.scalars().all())
