from pydantic import BaseModel
from typing import List, Optional, Any
from datetime import datetime
from uuid import UUID


class OutlineBase(BaseModel):
    title: str
    description: Optional[str] = None
    structure: List[Any] = []  # Flexible structure for acts/chapters/scenes
    notes: Optional[str] = None
    version: str = "1.0"


class OutlineCreate(OutlineBase):
    project_id: UUID


class OutlineUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    structure: Optional[List[Any]] = None
    notes: Optional[str] = None
    version: Optional[str] = None


class Outline(OutlineBase):
    id: UUID
    project_id: UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
