"""Chapter snapshot model for tracking character/quest state at chapter boundaries."""

import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, JSON, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship
import enum

from app.db.base import Base


class SnapshotType(str, enum.Enum):
    """Type of snapshot."""
    START = "start"
    END = "end"


class ChapterSnapshot(Base):
    """
    Snapshot of game state at chapter boundaries.

    Records the state of characters, quests, and world at the
    start and end of each chapter for progression tracking.
    """
    __tablename__ = "chapter_snapshots"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    chapter_id = Column(String(36), ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False, index=True)
    snapshot_type = Column(SQLEnum(SnapshotType), nullable=False)

    # Character states at this point
    character_states = Column(JSON, nullable=False, default=list)
    # Format: [{"character_id": "...", "name": "...", "level": 5, "stats": {...}, "skills": [...], "inventory": [...]}]

    # Quest states at this point
    quest_states = Column(JSON, nullable=False, default=list)
    # Format: [{"quest_id": "...", "title": "...", "status": "in_progress", "objectives": [...]}]

    # World state references
    world_state_refs = Column(JSON, nullable=False, default=list)
    # Format: [{"world_state_id": "...", "name": "...", "key_changes": "..."}]

    # Additional metadata
    notes = Column(String(1000), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    chapter = relationship("Chapter", back_populates="snapshots")

    def __repr__(self):
        return f"<ChapterSnapshot(id={self.id}, chapter_id={self.chapter_id}, type={self.snapshot_type})>"
