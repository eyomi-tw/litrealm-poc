"""Quest model for quest tracking."""

from sqlalchemy import Column, String, Text, ForeignKey, DateTime, JSON, Enum as SQLEnum
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.db.base import Base
import uuid
import enum


class QuestStatus(str, enum.Enum):
    """Quest status enumeration."""
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class Quest(Base):
    """Quest model for tracking quests in the story."""

    __tablename__ = "quests"

    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Foreign keys
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False, index=True)

    # Quest fields
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    objectives = Column(JSON, nullable=True, default=list)  # e.g., [{"description": "...", "completed": false}]

    # Quest status and metadata
    status = Column(SQLEnum(QuestStatus), default=QuestStatus.NOT_STARTED, nullable=False)
    quest_type = Column(String(100), nullable=True)  # e.g., "main", "side", "hidden"

    # Rewards (stored as JSON)
    rewards = Column(JSON, nullable=True, default=dict)  # e.g., {"xp": 100, "items": [...]}

    # Quest dependencies (for branching storylines)
    prerequisites = Column(JSON, nullable=True, default=list)  # e.g., [quest_id1, quest_id2]

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    project = relationship("Project", back_populates="quests")

    def __repr__(self) -> str:
        return f"<Quest(id={self.id}, title={self.title}, status={self.status})>"
