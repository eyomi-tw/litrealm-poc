"""WorldState model for world building and state management."""

from sqlalchemy import Column, String, Text, ForeignKey, DateTime, JSON
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.db.base import Base
import uuid


class WorldState(Base):
    """WorldState model for tracking world state and progression."""

    __tablename__ = "world_states"

    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Foreign keys
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False, index=True)

    # World state fields
    name = Column(String(255), nullable=False)  # e.g., "Current Timeline", "Main World"
    description = Column(Text, nullable=True)

    # World state data (stored as JSON for flexibility)
    state_data = Column(JSON, nullable=True, default=dict)  # e.g., {"time": "...", "season": "..."}

    # World rules and systems
    rules = Column(JSON, nullable=True, default=dict)  # e.g., {"magic_system": {...}, "power_levels": {...}}

    # Locations and geography
    locations = Column(JSON, nullable=True, default=list)  # e.g., [{"name": "City", "description": "..."}]

    # Factions and organizations
    factions = Column(JSON, nullable=True, default=list)  # e.g., [{"name": "Guild", "relation": "..."}]

    # Major events timeline
    timeline = Column(JSON, nullable=True, default=list)  # e.g., [{"event": "...", "chapter": 1}]

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    project = relationship("Project", back_populates="world_states")

    def __repr__(self) -> str:
        return f"<WorldState(id={self.id}, name={self.name})>"
