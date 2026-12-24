
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings

# # Understand the request lifecycle
# When a request reaches an endpoint:
# 1. FastAPI calls get_db().
# 2. A new session is created.
# 3. The session obtains a connection from the engine's pool when needed.
# 4. Your repository executes database operations.
# 5. The session closes after the request, returning its connection to the pool.


settings = get_settings()

# database engine create
engine = create_async_engine(
    url=settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_pre_ping=True
)

# session create
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# fastapi database dependency
async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise