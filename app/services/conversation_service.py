import uuid

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from fastapi.encoders import jsonable_encoder
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.message import Message

from app.repositories.conversation_repo import ConversationRepo
from app.repositories.message_repo import MessageRepo
from app.repositories.idempotency_repo import IdempotencyRepo

from app.core.idempotency import generate_request_hash

CREATE_CONVERSATION = "CREATE_CONVERSATION"
SEND_MESSAGE = "SEND_MESSAGE"


class ConversationService:

    def __init__(self, session: AsyncSession):
        self.session = session
        self.conversation_repo = ConversationRepo(session)
        self.message_repo = MessageRepo(session)
        self.idempotency_repo = IdempotencyRepo(session)

    async def create_conversation(
        self,
        user_id: uuid.UUID,
        title: str,
        first_message: str,
        idempotency_key: str,
    ) -> dict[str, Any]:

        payload = {
            "title": title,
            "first_message": first_message,
        }

        request_hash = generate_request_hash(payload)

        # 1. Attempt to reserve the idempotency key.
        is_new = await self.idempotency_repo.create(
            user_id=user_id,
            operation=CREATE_CONVERSATION,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )

        # 2. Handle an existing idempotency key.
        if not is_new:
            record = await self.idempotency_repo.get_by_key(
                user_id=user_id,
                operation=CREATE_CONVERSATION,
                idempotency_key=idempotency_key,
            )

            if record is None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Unable to resolve idempotency key.",
                )

            # Same key, different request payload.
            if record.request_hash != request_hash:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Idempotency key reused with a different request.",
                )

            # The original response must already exist.
            if record.response_status is None or record.response_data is None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Request is still processing. Retry shortly.",
                    headers={"Retry-After": "2"},
                )

            # 3. Replay the original response.
            return record.response_data

        # 4. Create the conversation.
        conversation = await self.conversation_repo.create(
            user_id=user_id,
            title=title,
        )

        # 5. Create the first message.
        message = await self.message_repo.create(
            conversation_id=conversation.id,
            role="user",
            content=first_message,
        )

        await self.session.flush()

        # 6. Serialize and store the original response.
        response_data = jsonable_encoder(
            {
                "conversation": conversation,
                "message": message,
            }
        )

        saved = await self.idempotency_repo.save_response(
            user_id=user_id,
            operation=CREATE_CONVERSATION,
            idempotency_key=idempotency_key,
            response_status=status.HTTP_201_CREATED,
            response_data=response_data,
        )

        if not saved:
            raise RuntimeError("Failed to persist idempotency response.")

        return response_data

    async def get_conversations(
        self,
        user_id: uuid.UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Conversation]:
        return await self.conversation_repo.get_by_user(
            user_id=user_id,
            limit=limit,
            offset=offset,
        )

    async def get_messages(
        self,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        limit: int = 50,
        offset: int = 0,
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

    async def send_message(
        self,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        content: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        payload = {
            "conversation_id": str(conversation_id),
            "content": content,
        }

        request_hash = generate_request_hash(payload)

        # 1. Reserve the idempotency key.
        is_new = await self.idempotency_repo.create(
            user_id=user_id,
            operation=SEND_MESSAGE,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )

        # 2. Handle an existing request.
        if not is_new:
            record = await self.idempotency_repo.get_by_key(
                user_id=user_id,
                operation=SEND_MESSAGE,
                idempotency_key=idempotency_key,
            )

            if record is None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Unable to resolve idempotency key.",
                )

            if record.request_hash != request_hash:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Idempotency key reused with a different request.",
                )

            if record.response_status is None or record.response_data is None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Request is still processing. Retry shortly.",
                    headers={"Retry-After": "2"},
                )

            return record.response_data

        # 3. Verify ownership and lock the conversation.
        conversation = await self.conversation_repo.get_by_id_for_update(
            conversation_id=conversation_id,
            user_id=user_id,
        )

        if conversation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            )

        # 4. Create the user message.
        message = await self.message_repo.create(
            conversation_id=conversation.id,
            role="user",
            content=content,
        )

        await self.session.flush()

        # 5. Store the original response.
        response_data = jsonable_encoder(message)

        saved = await self.idempotency_repo.save_response(
            user_id=user_id,
            operation=SEND_MESSAGE,
            idempotency_key=idempotency_key,
            response_status=status.HTTP_201_CREATED,
            response_data=response_data,
        )

        if not saved:
            raise RuntimeError("Failed to persist idempotency response.")

        return response_data
