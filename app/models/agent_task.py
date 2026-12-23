import uuid
from datetime import datetime, timezone

from sqlalchemy import String, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from typing import Any
from sqlalchemy.dialects.postgresql import JSONB
from app.db.base import Base

class AgentTask(Base):
    __tablename__="agent_tasks"
    
    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4
    )
    
    conversation_id : Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    
    agent_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )
    
    status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        nullable=False
    )
    
    input: Mapped[dict[str, Any]] = mapped_column(
        JSONB, 
        nullable=False,
        default=dict
    ) 
    
    output: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict
    )
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
