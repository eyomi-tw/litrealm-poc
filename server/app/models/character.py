"""Character model for character management."""

from sqlalchemy import Column, String, Text, Integer, ForeignKey, DateTime, JSON
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.db.base import Base
import uuid


class Character(Base):
    """Character model for tracking story characters and their attributes."""

    __tablename__ = "characters"

    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Foreign keys
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False, index=True)

    # Character fields
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    role = Column(String(100), nullable=True)  # e.g., "protagonist", "antagonist", "supporting"

    # LitRPG-specific fields
    level = Column(Integer, default=1, nullable=False)
    class_name = Column(String(100), nullable=True)  # Character class (e.g., "Warrior", "Mage")

    # Stats stored as JSON for flexibility
    stats = Column(JSON, nullable=True, default=dict)  # e.g., {"strength": 10, "intelligence": 15}
    skills = Column(JSON, nullable=True, default=list)  # e.g., [{"name": "Fireball", "level": 5}]
    inventory = Column(JSON, nullable=True, default=list)  # e.g., [{"item": "Sword", "quantity": 1}]

    # Character voice/personality (for consistency checking)
    personality_traits = Column(Text, nullable=True)

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    project = relationship("Project", back_populates="characters")

    def __repr__(self) -> str:
        return f"<Character(id={self.id}, name={self.name}, level={self.level})>"
