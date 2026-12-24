import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.message import Message

from app.repositories.conversation_repo import ConversationRepo
from app.repositories.message_repo import MessageRepo


class ConversationService:

    def __init__(self, session: AsyncSession):
        self.session = session

        self.conversation_repo = ConversationRepo(session)
        self.message_repo = MessageRepo(session)

    async def create_conversation(
        self, user_id: uuid.UUID, title: str, first_message: str
    ) -> tuple[Conversation, Message]:
        conversation = await self.conversation_repo.create(
            user_id=user_id,
            title=title,
        )
        message = await self.message_repo.create(
            conversation_id=conversation.id,
            role="user",
            content=first_message,
        )
        return conversation, message

    async def get_conversations(self, user_id: uuid.UUID) -> list[Conversation]:
        return await self.conversation_repo.get_by_user(user_id)

    async def get_messages(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> list[Message]:
        return await self.message_repo.get_by_conversation(
            conversation_id=conversation_id,
            user_id=user_id,
        )

    async def delete_conversation(
        self,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
    ) -> bool:
        async with self.session.begin():
            return await self.conversation_repo.soft_delete(
                user_id=user_id,
                conversation_id=conversation_id,
            )


    async def get_conversations(self, user_id: uuid.UUID, limit:int = 20, offset:int = 0) -> list[Conversation]:
        return await self.conversation_repo.get_by_user(user_id, limit, offset)
    
    
    async def get_messages(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID, limit:int = 50, offset:int = 0
    ) -> list[Message]:
        return await self.message_repo.get_by_conversation(
            conversation_id=conversation_id,
            user_id=user_id,
            limit=limit,
            offset=offset,
        )
        
    
    
    async def delete_conversation(
        self,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
    ) -> bool:
        return await self.conversation_repo.soft_delete(
            user_id=user_id,
            conversation_id=conversation_id,
        )