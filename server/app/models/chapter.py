"""Chapter model for story chapters."""

from sqlalchemy import Column, String, Text, Integer, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.db.base import Base
import uuid


class Chapter(Base):
    """Chapter model representing a chapter in a story project."""

    __tablename__ = "chapters"

    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Foreign keys
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False, index=True)
    outline_id = Column(String(36), ForeignKey("outlines.id", ondelete="SET NULL"), nullable=True, index=True)

    # Chapter fields
    title = Column(String(500), nullable=False)
    content = Column(Text, nullable=True)  # Main chapter content
    order = Column(Integer, nullable=False, default=0)  # Order within the project
    summary = Column(Text, nullable=True)  # AI-generated or user-provided summary

    # Outline linking fields
    act_number = Column(Integer, nullable=True)  # Which act from outline (1, 2, 3, etc.)
    outline_chapter_number = Column(Integer, nullable=True)  # Chapter number within the outline

    # Word count (can be calculated on save)
    word_count = Column(Integer, default=0, nullable=False)

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    project = relationship("Project", back_populates="chapters")
    snapshots = relationship("ChapterSnapshot", back_populates="chapter", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Chapter(id={self.id}, title={self.title}, order={self.order})>"
