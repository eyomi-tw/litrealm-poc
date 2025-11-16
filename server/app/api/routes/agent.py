"""Agent interaction endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.base import get_db
from app.models.user import User
from app.models.project import Project
from app.models.chapter import Chapter
from app.models.character import Character
from app.schemas.agent import AgentRequest, AgentResponse
from app.utils.auth import get_current_active_user
from app.agents.story_agent import StoryAgent


router = APIRouter(prefix="/agent", tags=["agent"])

# Initialize the agent (singleton)
story_agent = StoryAgent()


@router.post("/chat", response_model=AgentResponse)
async def chat_with_agent(
    request: AgentRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> AgentResponse:
    """
    Chat with the LitRPG story generation agent.

    Args:
        request: Agent request with message and optional context
        current_user: Current authenticated user
        db: Database session

    Returns:
        Agent response with generated content

    Raises:
        HTTPException: If project/chapter not found or user doesn't have access
    """
    context = {}
    context_used = {}

    # Load project context if provided
    if request.project_id:
        result = await db.execute(
            select(Project).where(Project.id == request.project_id)
        )
        project = result.scalar_one_or_none()

        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found"
            )

        if project.owner_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access this project"
            )

        context["project"] = {
            "id": project.id,
            "title": project.title,
            "description": project.description,
            "genre": project.genre,
            "settings": project.settings
        }
        context_used["project"] = True

        # Load characters if requested
        if request.include_characters:
            char_result = await db.execute(
                select(Character).where(Character.project_id == request.project_id)
            )
            characters = char_result.scalars().all()

            context["characters"] = [
                {
                    "id": char.id,
                    "name": char.name,
                    "description": char.description,
                    "level": char.level,
                    "class_name": char.class_name,
                    "stats": char.stats,
                    "skills": char.skills,
                    "personality_traits": char.personality_traits
                }
                for char in characters
            ]
            context_used["characters"] = True

    # Load chapter context if provided
    if request.chapter_id:
        result = await db.execute(
            select(Chapter).where(Chapter.id == request.chapter_id)
        )
        chapter = result.scalar_one_or_none()

        if not chapter:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chapter not found"
            )

        # Verify project access
        if request.project_id and chapter.project_id != request.project_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Chapter does not belong to specified project"
            )

        # Verify user has access to chapter's project
        proj_result = await db.execute(
            select(Project).where(Project.id == chapter.project_id)
        )
        chapter_project = proj_result.scalar_one_or_none()

        if not chapter_project or chapter_project.owner_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access this chapter"
            )

        context["chapter"] = {
            "id": chapter.id,
            "title": chapter.title,
            "content": chapter.content,
            "summary": chapter.summary,
            "order": chapter.order,
            "word_count": chapter.word_count
        }
        context_used["chapter"] = True

    # Call the agent
    agent_result = await story_agent.ainvoke(
        user_input=request.message,
        context=context
    )

    return AgentResponse(
        response=agent_result["response"],
        tool_calls=agent_result.get("tool_calls", []),
        iterations=agent_result.get("iterations", 0),
        context_used=context_used
    )


@router.get("/health")
async def agent_health_check() -> dict:
    """
    Check if the agent is properly initialized.

    Returns:
        Status information
    """
    return {
        "status": "healthy",
        "agent": "StoryAgent",
        "model": "claude-3-5-sonnet-20241022",
        "tools_available": len(story_agent.tools)
    }
