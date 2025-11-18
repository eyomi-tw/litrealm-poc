"""Schemas for chapter snapshots and progression tracking."""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from datetime import datetime


class CharacterState(BaseModel):
    """State of a character at a specific point."""
    character_id: str
    name: str
    level: int
    class_name: str
    stats: Dict[str, int]
    skills: List[Dict[str, Any]]
    inventory: List[Dict[str, Any]]


class QuestState(BaseModel):
    """State of a quest at a specific point."""
    quest_id: str
    title: str
    status: str
    objectives: List[Dict[str, Any]]


class WorldStateRef(BaseModel):
    """Reference to world state at a specific point."""
    world_state_id: str
    name: str
    key_changes: Optional[str] = None


class ChapterSnapshotBase(BaseModel):
    """Base schema for chapter snapshots."""
    snapshot_type: str  # "start" or "end"
    character_states: List[Dict[str, Any]]
    quest_states: List[Dict[str, Any]]
    world_state_refs: List[Dict[str, Any]]
    notes: Optional[str] = None


class ChapterSnapshotCreate(ChapterSnapshotBase):
    """Schema for creating a chapter snapshot."""
    chapter_id: str


class ChapterSnapshotUpdate(BaseModel):
    """Schema for updating a chapter snapshot."""
    notes: Optional[str] = None


class ChapterSnapshotResponse(ChapterSnapshotBase):
    """Schema for chapter snapshot responses."""
    id: str
    chapter_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProgressionDiff(BaseModel):
    """Difference between start and end snapshots."""
    character_id: str
    character_name: str
    level_change: int  # e.g., +1, 0
    stat_changes: Dict[str, int]  # e.g., {"strength": +2, "intelligence": +1}
    new_skills: List[str]
    new_items: List[str]


class ChapterProgression(BaseModel):
    """Complete progression data for a chapter."""
    chapter_id: str
    chapter_title: str
    has_start_snapshot: bool
    has_end_snapshot: bool
    character_progressions: List[ProgressionDiff]
    quest_changes: List[Dict[str, Any]]
