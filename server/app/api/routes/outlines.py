from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from uuid import UUID
import json

from app.db.base import get_db
from app.models import Outline, Project, Character, Quest, WorldState, User
from app.schemas.outline import OutlineCreate, OutlineUpdate, Outline as OutlineSchema
from app.utils.auth import get_current_user
from anthropic import Anthropic
from app.config import settings

router = APIRouter(prefix="/outlines", tags=["outlines"])


@router.post("", response_model=OutlineSchema)
async def create_outline(
    outline_data: OutlineCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new outline"""
    # Verify project ownership
    result = await db.execute(select(Project).where(Project.id == outline_data.project_id))
    project = result.scalar_one_or_none()
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Project not found")

    new_outline = Outline(**outline_data.model_dump())
    db.add(new_outline)
    await db.commit()
    await db.refresh(new_outline)
    return new_outline


@router.get("", response_model=List[OutlineSchema])
async def list_outlines(
    project_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all outlines for a project"""
    # Verify project ownership
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Project not found")

    result = await db.execute(
        select(Outline).where(Outline.project_id == project_id).order_by(Outline.created_at.desc())
    )
    outlines = result.scalars().all()
    return outlines


@router.get("/{outline_id}", response_model=OutlineSchema)
async def get_outline(
    outline_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a specific outline"""
    result = await db.execute(select(Outline).where(Outline.id == outline_id))
    outline = result.scalar_one_or_none()
    if not outline:
        raise HTTPException(status_code=404, detail="Outline not found")

    # Verify project ownership
    result = await db.execute(select(Project).where(Project.id == outline.project_id))
    project = result.scalar_one_or_none()
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    return outline


@router.put("/{outline_id}", response_model=OutlineSchema)
async def update_outline(
    outline_id: UUID,
    outline_data: OutlineUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update an outline"""
    result = await db.execute(select(Outline).where(Outline.id == outline_id))
    outline = result.scalar_one_or_none()
    if not outline:
        raise HTTPException(status_code=404, detail="Outline not found")

    # Verify project ownership
    result = await db.execute(select(Project).where(Project.id == outline.project_id))
    project = result.scalar_one_or_none()
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    update_data = outline_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(outline, key, value)

    await db.commit()
    await db.refresh(outline)
    return outline


@router.delete("/{outline_id}")
async def delete_outline(
    outline_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete an outline"""
    result = await db.execute(select(Outline).where(Outline.id == outline_id))
    outline = result.scalar_one_or_none()
    if not outline:
        raise HTTPException(status_code=404, detail="Outline not found")

    # Verify project ownership
    result = await db.execute(select(Project).where(Project.id == outline.project_id))
    project = result.scalar_one_or_none()
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    await db.delete(outline)
    await db.commit()
    return {"message": "Outline deleted successfully"}


@router.post("/generate-ai", response_model=OutlineSchema)
async def generate_outline_with_ai(
    project_id: UUID,
    prompt: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate an outline using AI based on project's characters, quests, and world states"""
    # Verify project ownership
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Project not found")

    # Fetch all project context
    characters_result = await db.execute(
        select(Character).where(Character.project_id == project_id)
    )
    characters = characters_result.scalars().all()

    quests_result = await db.execute(
        select(Quest).where(Quest.project_id == project_id)
    )
    quests = quests_result.scalars().all()

    world_states_result = await db.execute(
        select(WorldState).where(WorldState.project_id == project_id)
    )
    world_states = world_states_result.scalars().all()

    # Build context for AI
    context = f"""
Project: {project.title}
Genre: {project.genre or 'Not specified'}
Description: {project.description or 'None'}

CHARACTERS:
"""
    for char in characters:
        context += f"\n- {char.name} (Level {char.level} {char.class_name}): {char.description}"
        context += f"\n  Stats: STR {char.stats.get('strength', 0)}, INT {char.stats.get('intelligence', 0)}, AGI {char.stats.get('agility', 0)}, VIT {char.stats.get('vitality', 0)}"
        if char.personality_traits:
            context += f"\n  Personality: {char.personality_traits}"

    context += "\n\nQUESTS:"
    for quest in quests:
        context += f"\n- {quest.title}: {quest.description}"
        if quest.objectives:
            context += "\n  Objectives: " + ", ".join([obj.get('text', '') for obj in quest.objectives if isinstance(obj, dict)])

    context += "\n\nWORLD STATES:"
    for ws in world_states:
        context += f"\n- {ws.name}: {ws.description}"
        if ws.locations:
            context += f"\n  Locations: {len(ws.locations)} locations"
        if ws.factions:
            context += f"\n  Factions: {len(ws.factions)} factions"

    # Generate outline with AI
    client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)

    ai_prompt = f"""{context}

User Request: {prompt}

Based on the characters, quests, and world states above, generate a detailed book outline in JSON format with this structure:
{{
  "title": "Outline title",
  "description": "Brief description of the story arc",
  "structure": [
    {{
      "type": "act",
      "title": "Act/Part title",
      "description": "Act description",
      "chapters": [
        {{
          "number": 1,
          "title": "Chapter title",
          "summary": "What happens in this chapter",
          "scenes": [
            {{
              "title": "Scene title",
              "description": "Scene description",
              "characters": ["Character names involved"],
              "location": "Where it takes place"
            }}
          ],
          "related_quests": ["Quest titles that progress in this chapter"],
          "character_development": "How characters grow or change"
        }}
      ]
    }}
  ],
  "notes": "Overall notes about the story structure, themes, and pacing"
}}

Ensure the outline incorporates the existing characters, weaves in the quests as story elements, and uses the world states for setting and context. Make it cohesive and well-structured."""

    response = client.messages.create(
        model="claude-3-haiku-20240307",
        max_tokens=4000,
        messages=[{"role": "user", "content": ai_prompt}]
    )

    # Parse AI response
    ai_text = response.content[0].text

    # Extract JSON from response
    try:
        # Try to find JSON in the response
        json_start = ai_text.find('{')
        json_end = ai_text.rfind('}') + 1
        if json_start >= 0 and json_end > json_start:
            json_str = ai_text[json_start:json_end]
            outline_data = json.loads(json_str)
        else:
            raise ValueError("No JSON found in response")
    except (json.JSONDecodeError, ValueError) as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to parse AI response: {str(e)}"
        )

    # Create outline from AI response
    new_outline = Outline(
        project_id=project_id,
        title=outline_data.get("title", "AI Generated Outline"),
        description=outline_data.get("description", ""),
        structure=outline_data.get("structure", []),
        notes=outline_data.get("notes", ""),
        version="1.0"
    )

    db.add(new_outline)
    await db.commit()
    await db.refresh(new_outline)
    return new_outline
