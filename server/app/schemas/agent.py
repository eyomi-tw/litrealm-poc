"""Agent interaction schemas."""

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List


class AgentRequest(BaseModel):
    """Schema for agent interaction request."""
    message: str = Field(..., min_length=1, description="User's message to the agent")
    project_id: Optional[str] = Field(None, description="Project ID for context")
    chapter_id: Optional[str] = Field(None, description="Chapter ID for context")
    include_characters: bool = Field(default=True, description="Include character context")
    include_world: bool = Field(default=False, description="Include world state context")


class AgentResponse(BaseModel):
    """Schema for agent interaction response."""
    response: str = Field(..., description="Agent's response")
    tool_calls: List[Dict[str, Any]] = Field(default_factory=list, description="Tools called by the agent")
    iterations: int = Field(..., description="Number of agent iterations")
    context_used: Dict[str, bool] = Field(default_factory=dict, description="Context that was provided to agent")
