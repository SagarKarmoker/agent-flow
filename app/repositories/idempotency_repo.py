
import uuid

from datetime import datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.idempotency_records import IdempotencyRecord


class IdempotencyRepo:

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        user_id: uuid.UUID,
        operation: str,
        idempotency_key: str,
        request_hash: str,
        expires_at: datetime,
    ) -> bool:

        statement = (
            insert(IdempotencyRecord)
            .values(
                user_id=user_id,
                operation=operation,
                idempotency_key=idempotency_key,
                request_hash=request_hash,
                expires_at=expires_at,
            )
            .on_conflict_do_nothing(
                constraint="uq_user_operation_idempotency"
            )
            .returning(IdempotencyRecord.id)
        )

        result = await self.session.execute(statement)

        return result.scalar_one_or_none() is not None

    async def get_by_key(
        self,
        user_id: uuid.UUID,
        operation: str,
        idempotency_key: str,
    ) -> IdempotencyRecord | None:

        statement = select(IdempotencyRecord).where(
            IdempotencyRecord.user_id == user_id,
            IdempotencyRecord.operation == operation,
            IdempotencyRecord.idempotency_key == idempotency_key,
        )

        result = await self.session.execute(statement)

        return result.scalar_one_or_none()

    async def save_response(
        self,
        user_id: uuid.UUID,
        operation: str,
        idempotency_key: str,
        response_status: int,
        response_data: dict[str, Any],
    ) -> bool:

        statement = (
            update(IdempotencyRecord)
            .where(
                IdempotencyRecord.user_id == user_id,
                IdempotencyRecord.operation == operation,
                IdempotencyRecord.idempotency_key == idempotency_key,
                IdempotencyRecord.response_status.is_(None),
            )
            .values(
                response_status=response_status,
                response_data=response_data,
            )
        )

        result = await self.session.execute(statement)

        return result.rowcount > 0
