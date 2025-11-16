"""Quest schemas for request/response validation."""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class QuestStatusEnum(str, Enum):
    """Quest status enum."""
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class QuestBase(BaseModel):
    """Base schema for quest with common fields."""
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    objectives: Optional[List[Dict[str, Any]]] = Field(default_factory=list)
    status: QuestStatusEnum = QuestStatusEnum.NOT_STARTED
    rewards: Optional[Dict[str, Any]] = Field(default_factory=dict)
    prerequisites: Optional[List[str]] = Field(default_factory=list)


class QuestCreate(QuestBase):
    """Schema for creating a new quest."""
    project_id: str


class QuestUpdate(BaseModel):
    """Schema for updating a quest (all fields optional)."""
    title: Optional[str] = Field(None, min_length=1, max_length=500)
    description: Optional[str] = None
    objectives: Optional[List[Dict[str, Any]]] = None
    status: Optional[QuestStatusEnum] = None
    rewards: Optional[Dict[str, Any]] = None
    prerequisites: Optional[List[str]] = None


class QuestResponse(QuestBase):
    """Schema for quest response."""
    id: str
    project_id: str
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
