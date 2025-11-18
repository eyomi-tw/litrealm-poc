"""Project model for litRPG story projects."""

from sqlalchemy import Column, String, Text, ForeignKey, DateTime, JSON
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.db.base import Base
import uuid


class Project(Base):
    """Project model representing a litRPG story project."""

    __tablename__ = "projects"

    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Foreign keys
    owner_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)

    # Project fields
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    genre = Column(String(100), nullable=True)  # e.g., "litRPG", "progression fantasy", etc.

    # Project settings (stored as JSON)
    settings = Column(JSON, nullable=True, default=dict)  # Custom project settings

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    owner = relationship("User", back_populates="projects")
    chapters = relationship("Chapter", back_populates="project", cascade="all, delete-orphan")
    characters = relationship("Character", back_populates="project", cascade="all, delete-orphan")
    quests = relationship("Quest", back_populates="project", cascade="all, delete-orphan")
    world_states = relationship("WorldState", back_populates="project", cascade="all, delete-orphan")
    outlines = relationship("Outline", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Project(id={self.id}, title={self.title})>"
