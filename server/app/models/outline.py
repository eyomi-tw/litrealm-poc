from sqlalchemy import Column, String, Text, ForeignKey, JSON, DateTime
from datetime import datetime, timezone
from app.db.base import Base
import uuid


class Outline(Base):
    __tablename__ = "outlines"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)

    title = Column(String, nullable=False)
    description = Column(Text)

    # Hierarchical structure: acts/parts -> chapters -> scenes
    structure = Column(JSON, default=list)  # List of acts/parts with nested chapters and scenes

    # Additional metadata
    notes = Column(Text)  # General notes about the outline
    version = Column(String, default="1.0")  # Version tracking for outlines

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
