"""Character schemas for request/response validation."""

from pydantic import BaseModel, Field
from typing import Optional, Dict, List, Any
from datetime import datetime


class CharacterBase(BaseModel):
    """Base schema for character with common fields."""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    level: int = Field(default=1, ge=1)
    class_name: Optional[str] = Field(None, max_length=100)
    stats: Optional[Dict[str, Any]] = None
    skills: Optional[List[Dict[str, Any]]] = None
    inventory: Optional[List[Dict[str, Any]]] = None
    personality_traits: Optional[str] = None


class CharacterCreate(CharacterBase):
    """Schema for creating a new character."""
    project_id: str


class CharacterUpdate(BaseModel):
    """Schema for updating a character (all fields optional)."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    level: Optional[int] = Field(None, ge=1)
    class_name: Optional[str] = Field(None, max_length=100)
    stats: Optional[Dict[str, Any]] = None
    skills: Optional[List[Dict[str, Any]]] = None
    inventory: Optional[List[Dict[str, Any]]] = None
    personality_traits: Optional[str] = None


class CharacterResponse(CharacterBase):
    """Schema for character response."""
    id: str
    project_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
