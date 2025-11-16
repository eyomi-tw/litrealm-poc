"""Agent state management for LangGraph."""

from typing import TypedDict, List, Dict, Any, Optional, Annotated
from langchain_core.messages import BaseMessage
import operator


class AgentState(TypedDict):
    """
    State for the LitRPG story generation agent.

    Attributes:
        messages: Conversation history with the agent
        project_context: Current project information (title, genre, settings)
        character_context: List of characters in the project
        chapter_context: Current chapter being worked on
        world_context: World state and rules
        quest_context: Active quests and objectives
        user_input: Latest user request
        agent_response: Agent's response to the user
        tool_results: Results from tool executions
        iteration_count: Number of iterations in the current agent loop
    """
    # Core conversation
    messages: Annotated[List[BaseMessage], operator.add]

    # Project context
    project_context: Optional[Dict[str, Any]]
    character_context: Optional[List[Dict[str, Any]]]
    chapter_context: Optional[Dict[str, Any]]
    world_context: Optional[Dict[str, Any]]
    quest_context: Optional[List[Dict[str, Any]]]

    # User interaction
    user_input: Optional[str]
    agent_response: Optional[str]

    # Tool execution
    tool_results: Optional[Dict[str, Any]]

    # Control flow
    iteration_count: int
