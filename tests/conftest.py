import asyncio
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-that-is-at-least-32-chars"

from app.db.session import get_db
from app.main import app
from app.models.conversation import Conversation
from app.models.idempotency_records import IdempotencyRecord
from app.models.message import Message
from app.models.refresh_token import RefreshToken
from app.models.user import User


@pytest.fixture
def api_client(tmp_path):
    database_path = tmp_path / "auth-tests.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{database_path}",
        poolclass=NullPool,
    )
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def create_schema():
        async with engine.begin() as connection:
            for table in (
                User.__table__,
                RefreshToken.__table__,
                IdempotencyRecord.__table__,
                Conversation.__table__,
                Message.__table__,
            ):
                await connection.run_sync(table.create)

    asyncio.run(create_schema())

    async def override_get_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)
        asyncio.run(engine.dispose())
