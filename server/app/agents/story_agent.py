"""LitRPG story generation agent using LangGraph and Claude."""

from typing import Dict, Any, List
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from app.agents.state import AgentState
from app.agents.tools import get_story_tools
from app.config import settings


class StoryAgent:
    """LitRPG story generation agent."""

    def __init__(self):
        """Initialize the story agent with Claude and LangGraph."""
        # Initialize Claude model
        self.llm = ChatAnthropic(
            model="claude-3-haiku-20240307",
            api_key=settings.ANTHROPIC_API_KEY,
            temperature=0.7,
            max_tokens=4096
        )

        # Get tools for the agent
        self.tools = get_story_tools()

        # Bind tools to the LLM
        self.llm_with_tools = self.llm.bind_tools(self.tools)

        # Create the agent graph
        self.graph = self._create_graph()

    def _create_graph(self) -> StateGraph:
        """Create the LangGraph workflow."""
        # Create state graph
        workflow = StateGraph(AgentState)

        # Add nodes
        workflow.add_node("agent", self._call_agent)
        workflow.add_node("tools", ToolNode(self.tools))

        # Set entry point
        workflow.set_entry_point("agent")

        # Add conditional edges
        workflow.add_conditional_edges(
            "agent",
            self._should_continue,
            {
                "continue": "tools",
                "end": END
            }
        )

        # Add edge from tools back to agent
        workflow.add_edge("tools", "agent")

        # Compile the graph
        return workflow.compile()

    def _call_agent(self, state: AgentState) -> AgentState:
        """
        Call the agent with current state.

        Args:
            state: Current agent state

        Returns:
            Updated state with agent response
        """
        # Build system prompt with context
        system_prompt = self._build_system_prompt(state)

        # Prepare messages
        messages = [SystemMessage(content=system_prompt)] + state["messages"]

        # Call LLM with tools
        response = self.llm_with_tools.invoke(messages)

        # Update state
        return {
            **state,
            "messages": [response],
            "iteration_count": state.get("iteration_count", 0) + 1
        }

    def _should_continue(self, state: AgentState) -> str:
        """
        Determine if the agent should continue or end.

        Args:
            state: Current agent state

        Returns:
            "continue" if tools should be called, "end" otherwise
        """
        messages = state["messages"]
        last_message = messages[-1]

        # Check if there are tool calls
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            return "continue"

        return "end"

    def _build_system_prompt(self, state: AgentState) -> str:
        """
        Build system prompt with project context.

        Args:
            state: Current agent state

        Returns:
            System prompt string
        """
        prompt_parts = [
            "You are an expert LitRPG (Literary Role-Playing Game) story writing assistant.",
            "You help authors create engaging litRPG content with game mechanics, character progression, and immersive storytelling.",
            "",
            "Your capabilities include:",
            "- Generating chapter content with appropriate game mechanics",
            "- Creating character development arcs with stat progression",
            "- Designing quests, skills, and items",
            "- Maintaining world consistency and rules",
            "- Balancing narrative with game elements",
            ""
        ]

        # Add project context if available
        if state.get("project_context"):
            project = state["project_context"]
            prompt_parts.extend([
                f"Current Project: {project.get('title', 'Untitled')}",
                f"Genre: {project.get('genre', 'LitRPG')}",
                f"Description: {project.get('description', 'N/A')}",
                ""
            ])

        # Add character context if available
        if state.get("character_context"):
            prompt_parts.append("Characters:")
            for char in state["character_context"]:
                prompt_parts.append(
                    f"- {char.get('name', 'Unknown')} (Level {char.get('level', 1)} {char.get('class_name', 'N/A')})"
                )
            prompt_parts.append("")

        # Add chapter context if available
        if state.get("chapter_context"):
            chapter = state["chapter_context"]
            prompt_parts.extend([
                f"Current Chapter: {chapter.get('title', 'Untitled')}",
                f"Summary: {chapter.get('summary', 'N/A')}",
                ""
            ])

        prompt_parts.extend([
            "Always maintain consistency with the project's established rules, characters, and world state.",
            "When suggesting content, consider game balance, character progression, and narrative pacing.",
            "Be creative but stay true to the litRPG genre conventions."
        ])

        return "\n".join(prompt_parts)

    async def ainvoke(self, user_input: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Invoke the agent asynchronously.

        Args:
            user_input: User's request or question
            context: Optional context (project, characters, etc.)

        Returns:
            Agent response and updated state
        """
        # Initialize state
        initial_state: AgentState = {
            "messages": [HumanMessage(content=user_input)],
            "project_context": context.get("project") if context else None,
            "character_context": context.get("characters") if context else None,
            "chapter_context": context.get("chapter") if context else None,
            "world_context": context.get("world") if context else None,
            "quest_context": context.get("quests") if context else None,
            "user_input": user_input,
            "agent_response": None,
            "tool_results": None,
            "iteration_count": 0
        }

        # Run the graph
        result = await self.graph.ainvoke(initial_state)

        # Extract response
        last_message = result["messages"][-1]

        return {
            "response": last_message.content if hasattr(last_message, "content") else str(last_message),
            "tool_calls": getattr(last_message, "tool_calls", []),
            "iterations": result.get("iteration_count", 0)
        }

    def invoke(self, user_input: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Invoke the agent synchronously.

        Args:
            user_input: User's request or question
            context: Optional context (project, characters, etc.)

        Returns:
            Agent response and updated state
        """
        # Initialize state
        initial_state: AgentState = {
            "messages": [HumanMessage(content=user_input)],
            "project_context": context.get("project") if context else None,
            "character_context": context.get("characters") if context else None,
            "chapter_context": context.get("chapter") if context else None,
            "world_context": context.get("world") if context else None,
            "quest_context": context.get("quests") if context else None,
            "user_input": user_input,
            "agent_response": None,
            "tool_results": None,
            "iteration_count": 0
        }

        # Run the graph
        result = self.graph.invoke(initial_state)

        # Extract response
        last_message = result["messages"][-1]

        return {
            "response": last_message.content if hasattr(last_message, "content") else str(last_message),
            "tool_calls": getattr(last_message, "tool_calls", []),
            "iterations": result.get("iteration_count", 0)
        }
