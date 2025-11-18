"""Chapter schemas for request/response validation."""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class ChapterBase(BaseModel):
    """Base schema for chapter with common fields."""
    title: str = Field(..., min_length=1, max_length=500)
    content: Optional[str] = None
    order: int = Field(..., ge=0, description="Chapter order in the project")
    summary: Optional[str] = None
    word_count: Optional[int] = Field(None, ge=0)
    outline_id: Optional[str] = None
    act_number: Optional[int] = None
    outline_chapter_number: Optional[int] = None


class ChapterCreate(ChapterBase):
    """Schema for creating a new chapter."""
    project_id: str


class ChapterUpdate(BaseModel):
    """Schema for updating a chapter (all fields optional)."""
    title: Optional[str] = Field(None, min_length=1, max_length=500)
    content: Optional[str] = None
    order: Optional[int] = Field(None, ge=0)
    summary: Optional[str] = None
    word_count: Optional[int] = Field(None, ge=0)


class ChapterResponse(ChapterBase):
    """Schema for chapter response."""
    id: str
    project_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
