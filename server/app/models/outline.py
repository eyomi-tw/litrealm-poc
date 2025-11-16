from sqlalchemy import Column, String, Text, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import UUID
from app.db.base import Base
import uuid


class Outline(Base):
    __tablename__ = "outlines"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)

    title = Column(String, nullable=False)
    description = Column(Text)

    # Hierarchical structure: acts/parts -> chapters -> scenes
    structure = Column(JSON, default=list)  # List of acts/parts with nested chapters and scenes

    # Additional metadata
    notes = Column(Text)  # General notes about the outline
    version = Column(String, default="1.0")  # Version tracking for outlines
