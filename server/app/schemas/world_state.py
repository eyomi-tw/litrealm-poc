"""WorldState schemas for request/response validation."""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class WorldStateBase(BaseModel):
    """Base schema for world state with common fields."""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    state_data: Optional[Dict[str, Any]] = Field(default_factory=dict)
    rules: Optional[Dict[str, Any]] = Field(default_factory=dict)
    locations: Optional[List[Dict[str, Any]]] = Field(default_factory=list)
    factions: Optional[List[Dict[str, Any]]] = Field(default_factory=list)
    timeline: Optional[List[Dict[str, Any]]] = Field(default_factory=list)


class WorldStateCreate(WorldStateBase):
    """Schema for creating a new world state."""
    project_id: str


class WorldStateUpdate(BaseModel):
    """Schema for updating a world state (all fields optional)."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    state_data: Optional[Dict[str, Any]] = None
    rules: Optional[Dict[str, Any]] = None
    locations: Optional[List[Dict[str, Any]]] = None
    factions: Optional[List[Dict[str, Any]]] = None
    timeline: Optional[List[Dict[str, Any]]] = None


class WorldStateResponse(WorldStateBase):
    """Schema for world state response."""
    id: str
    project_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
