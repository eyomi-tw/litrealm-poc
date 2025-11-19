"""Chapter CRUD endpoints."""

from typing import List, Dict
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db.base import get_db
from app.models.user import User
from app.models.project import Project
from app.models.chapter import Chapter
from app.models.character import Character
from app.models.quest import Quest
from app.models.world_state import WorldState
from app.models.chapter_snapshot import ChapterSnapshot, SnapshotType
from app.models.outline import Outline
from app.schemas.chapter import ChapterCreate, ChapterUpdate, ChapterResponse
from app.utils.auth import get_current_active_user
from app.cache.utils import (
    get_chapter_cache,
    set_chapter_cache,
    delete_chapter_cache,
    serialize_model
)
from app.agents.story_agent import StoryAgent


router = APIRouter(prefix="/chapters", tags=["chapters"])


async def verify_project_access(
    project_id: str,
    current_user: User,
    db: AsyncSession
) -> Project:
    """
    Verify that the current user has access to the project.

    Args:
        project_id: Project ID
        current_user: Current authenticated user
        db: Database session

    Returns:
        Project object if user has access

    Raises:
        HTTPException: If project not found or user doesn't have access
    """
    result = await db.execute(
        select(Project).where(Project.id == project_id)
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

    return project


@router.post("", response_model=ChapterResponse, status_code=status.HTTP_201_CREATED)
async def create_chapter(
    chapter_data: ChapterCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> Chapter:
    """
    Create a new chapter in a project.

    Args:
        chapter_data: Chapter creation data
        current_user: Current authenticated user
        db: Database session

    Returns:
        Created chapter object
    """
    # Verify project access
    await verify_project_access(chapter_data.project_id, current_user, db)

    # Reorder existing chapters if inserting at a specific position
    # Increment the order of all chapters at or after the new chapter's position
    result = await db.execute(
        select(Chapter).where(
            Chapter.project_id == chapter_data.project_id,
            Chapter.order >= chapter_data.order
        )
    )
    chapters_to_reorder = result.scalars().all()

    for chapter in chapters_to_reorder:
        chapter.order += 1

    new_chapter = Chapter(
        project_id=chapter_data.project_id,
        title=chapter_data.title,
        content=chapter_data.content,
        order=chapter_data.order,
        summary=chapter_data.summary,
        word_count=chapter_data.word_count
    )

    db.add(new_chapter)
    await db.commit()
    await db.refresh(new_chapter)

    # Cache the new chapter
    set_chapter_cache(new_chapter.id, serialize_model(new_chapter))

    return new_chapter


@router.get("/project/{project_id}", response_model=List[ChapterResponse])
async def list_chapters_by_project(
    project_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> List[Chapter]:
    """
    Get all chapters for a specific project.

    Args:
        project_id: Project ID
        current_user: Current authenticated user
        db: Database session

    Returns:
        List of chapters in the project
    """
    # Verify project access
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(Chapter)
        .where(Chapter.project_id == project_id)
        .order_by(Chapter.order)
    )
    chapters = result.scalars().all()

    return list(chapters)


@router.get("/{chapter_id}", response_model=ChapterResponse)
async def get_chapter(
    chapter_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> Chapter:
    """
    Get a specific chapter by ID.

    Args:
        chapter_id: Chapter ID
        current_user: Current authenticated user
        db: Database session

    Returns:
        Chapter object

    Raises:
        HTTPException: If chapter not found or user doesn't have access
    """
    # Try to get from cache first
    cached_chapter = get_chapter_cache(chapter_id)
    if cached_chapter:
        chapter = Chapter(**cached_chapter)
        # Verify project access
        await verify_project_access(chapter.project_id, current_user, db)
        return chapter

    # Cache miss - fetch from database
    result = await db.execute(
        select(Chapter).where(Chapter.id == chapter_id)
    )
    chapter = result.scalar_one_or_none()

    if not chapter:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chapter not found"
        )

    # Verify project access
    await verify_project_access(chapter.project_id, current_user, db)

    # Cache the result
    set_chapter_cache(chapter_id, serialize_model(chapter))

    return chapter


@router.put("/{chapter_id}", response_model=ChapterResponse)
async def update_chapter(
    chapter_id: str,
    chapter_data: ChapterUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> Chapter:
    """
    Update a chapter.

    Args:
        chapter_id: Chapter ID
        chapter_data: Chapter update data
        current_user: Current authenticated user
        db: Database session

    Returns:
        Updated chapter object

    Raises:
        HTTPException: If chapter not found or user doesn't have access
    """
    result = await db.execute(
        select(Chapter).where(Chapter.id == chapter_id)
    )
    chapter = result.scalar_one_or_none()

    if not chapter:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chapter not found"
        )

    # Verify project access
    await verify_project_access(chapter.project_id, current_user, db)

    # Update only provided fields
    update_data = chapter_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(chapter, field, value)

    await db.commit()
    await db.refresh(chapter)

    # Update cache
    set_chapter_cache(chapter_id, serialize_model(chapter))

    return chapter


@router.delete("/{chapter_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chapter(
    chapter_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> None:
    """
    Delete a chapter.

    Args:
        chapter_id: Chapter ID
        current_user: Current authenticated user
        db: Database session

    Raises:
        HTTPException: If chapter not found or user doesn't have access
    """
    result = await db.execute(
        select(Chapter).where(Chapter.id == chapter_id)
    )
    chapter = result.scalar_one_or_none()

    if not chapter:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chapter not found"
        )

    # Verify project access
    await verify_project_access(chapter.project_id, current_user, db)

    # Store project_id for cache invalidation
    project_id = chapter.project_id

    await db.delete(chapter)
    await db.commit()

    # Invalidate cache
    delete_chapter_cache(chapter_id, project_id)


@router.post("/{chapter_id}/generate-content", response_model=ChapterResponse)
async def generate_chapter_content(
    chapter_id: str,
    project_id: str,
    target_word_count: int = 450,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> Chapter:
    """
    Generate chapter content using AI based on the chapter summary and project context.

    This endpoint analyzes:
    - Chapter summary and title
    - Previous chapters for continuity
    - Project characters and their development
    - Active quests and progression
    - World states and lore

    Args:
        chapter_id: Chapter ID to generate content for
        project_id: Project ID for context
        current_user: Current authenticated user
        db: Database session

    Returns:
        Updated chapter with generated content
    """
    # Get the chapter
    result = await db.execute(
        select(Chapter).where(Chapter.id == chapter_id)
    )
    chapter = result.scalar_one_or_none()

    if not chapter:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chapter not found"
        )

    # Verify project access
    await verify_project_access(chapter.project_id, current_user, db)

    if not chapter.summary:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Chapter must have a summary to generate content"
        )

    # Get project context
    project_result = await db.execute(
        select(Project).where(Project.id == project_id)
    )
    project = project_result.scalar_one_or_none()

    # Get all chapters in order (for context)
    all_chapters_result = await db.execute(
        select(Chapter)
        .where(Chapter.project_id == project_id)
        .order_by(Chapter.order)
    )
    all_chapters = all_chapters_result.scalars().all()

    # Get characters
    characters_result = await db.execute(
        select(Character).where(Character.project_id == project_id)
    )
    characters = characters_result.scalars().all()

    # Get quests
    quests_result = await db.execute(
        select(Quest).where(Quest.project_id == project_id)
    )
    quests = quests_result.scalars().all()

    # Get world states
    world_states_result = await db.execute(
        select(WorldState).where(WorldState.project_id == project_id)
    )
    world_states = world_states_result.scalars().all()

    # Get outline if chapter is linked to one
    outline = None
    if chapter.outline_id:
        outline_result = await db.execute(
            select(Outline).where(Outline.id == chapter.outline_id)
        )
        outline = outline_result.scalar_one_or_none()

    # Create START snapshot (capture current state before generation)
    character_states = [
        {
            "character_id": char.id,
            "name": char.name,
            "level": char.level,
            "class_name": char.class_name,
            "stats": char.stats,
            "skills": char.skills,
            "inventory": char.inventory,
            "personality_traits": char.personality_traits
        }
        for char in characters
    ]

    quest_states = [
        {
            "quest_id": quest.id,
            "title": quest.title,
            "status": quest.status,
            "objectives": quest.objectives
        }
        for quest in quests
    ]

    world_state_refs = [
        {
            "world_state_id": ws.id,
            "name": ws.name
        }
        for ws in world_states
    ]

    # Check if START snapshot already exists
    existing_start = await db.execute(
        select(ChapterSnapshot).where(
            ChapterSnapshot.chapter_id == chapter_id,
            ChapterSnapshot.snapshot_type == SnapshotType.START
        )
    )
    start_snapshot = existing_start.scalar_one_or_none()

    if not start_snapshot:
        # Create new START snapshot
        start_snapshot = ChapterSnapshot(
            chapter_id=chapter_id,
            snapshot_type=SnapshotType.START,
            character_states=character_states,
            quest_states=quest_states,
            world_state_refs=world_state_refs,
            notes="Snapshot before AI content generation"
        )
        db.add(start_snapshot)
        await db.commit()

    # Build context for AI
    previous_chapters = [ch for ch in all_chapters if ch.order < chapter.order]
    future_chapters = [ch for ch in all_chapters if ch.order > chapter.order]

    # Create detailed context
    context_parts = [
        f"# Project: {project.title}",
        f"Genre: {project.genre}",
        f"Description: {project.description}",
        "",
    ]

    # Add outline structure if available
    if outline:
        context_parts.append(f"# Book Outline: {outline.title}")
        if outline.description:
            context_parts.append(f"{outline.description}")

        # Add act structure from outline
        if outline.structure:
            context_parts.append("\n## Story Structure:")
            for act in outline.structure:
                act_type = act.get('type', 'Act')
                act_title = act.get('title', 'Untitled')
                context_parts.append(f"\n### {act_type}: {act_title}")
                if act.get('description'):
                    context_parts.append(f"{act.get('description')}")

                # Show chapter summaries in this act
                act_chapters = act.get('chapters', [])
                if act_chapters:
                    context_parts.append(f"Chapters in this {act_type.lower()}:")
                    for ch_info in act_chapters[:10]:  # Limit to first 10
                        ch_num = ch_info.get('number', '?')
                        ch_title = ch_info.get('title', 'Untitled')
                        ch_summary = ch_info.get('summary', '')

                        # Highlight the current chapter
                        if chapter.outline_chapter_number == ch_num:
                            context_parts.append(f"  ► Chapter {ch_num}: {ch_title} [CURRENT CHAPTER]")
                        else:
                            context_parts.append(f"  • Chapter {ch_num}: {ch_title}")

                        if ch_summary and len(ch_summary) < 200:
                            context_parts.append(f"    {ch_summary}")
        context_parts.append("")

    context_parts.extend([
        f"# Current Chapter: {chapter.title}",
        f"Chapter Number: {chapter.order + 1}",
        f"Summary: {chapter.summary}",
        "",
    ])

    # Add previous chapters for continuity
    if previous_chapters:
        context_parts.append("# Previous Chapters (for continuity):")
        for prev_ch in previous_chapters[-3:]:  # Last 3 chapters for context
            context_parts.append(f"\n## {prev_ch.title}")
            if prev_ch.summary:
                context_parts.append(f"Summary: {prev_ch.summary}")
            if prev_ch.content and len(prev_ch.content) > 200:
                context_parts.append(f"Excerpt: {prev_ch.content[:200]}...")
        context_parts.append("")

    # Add upcoming chapters for foreshadowing
    if future_chapters:
        context_parts.append("# Upcoming Chapters (for setup and foreshadowing):")
        for future_ch in future_chapters[:3]:  # Next 3 chapters for context
            context_parts.append(f"\n## {future_ch.title}")
            if future_ch.summary:
                context_parts.append(f"Summary: {future_ch.summary}")
        context_parts.append("")

    # Add characters
    if characters:
        context_parts.append("# Characters:")
        for char in characters:
            context_parts.append(f"\n## {char.name} (Level {char.level} {char.class_name})")
            if char.description:
                context_parts.append(f"Description: {char.description}")
            context_parts.append(f"Stats: STR {char.stats.get('strength', 0)}, INT {char.stats.get('intelligence', 0)}, AGI {char.stats.get('agility', 0)}, VIT {char.stats.get('vitality', 0)}")
            if char.personality_traits:
                context_parts.append(f"Personality: {char.personality_traits}")
        context_parts.append("")

    # Add quests
    if quests:
        context_parts.append("# Active Quests:")
        for quest in quests:
            if quest.status in ['not_started', 'in_progress']:
                context_parts.append(f"\n## {quest.title} ({quest.status})")
                if quest.description:
                    context_parts.append(f"Description: {quest.description}")
                if quest.objectives:
                    context_parts.append("Objectives:")
                    for obj in quest.objectives:
                        status_mark = "✓" if obj.get('completed') else "○"
                        context_parts.append(f"  {status_mark} {obj.get('text', '')}")
        context_parts.append("")

    # Add world states
    if world_states:
        context_parts.append("# World Setting:")
        for ws in world_states[:2]:  # Limit to 2 most relevant
            context_parts.append(f"\n## {ws.name}")
            if ws.description:
                context_parts.append(f"{ws.description}")

            if ws.locations:
                context_parts.append(f"\nLocations ({len(ws.locations)}):")
                for loc in ws.locations:
                    if isinstance(loc, dict):
                        loc_name = loc.get('name', 'Unknown')
                        loc_desc = loc.get('description', '')
                        loc_type = loc.get('type', '')
                        loc_info = f"  • {loc_name}"
                        if loc_type:
                            loc_info += f" ({loc_type})"
                        if loc_desc:
                            loc_info += f": {loc_desc}"
                        context_parts.append(loc_info)

            if ws.factions:
                context_parts.append(f"\nFactions ({len(ws.factions)}):")
                for faction in ws.factions:
                    if isinstance(faction, dict):
                        faction_name = faction.get('name', 'Unknown')
                        faction_desc = faction.get('description', '')
                        faction_align = faction.get('alignment', '')
                        faction_info = f"  • {faction_name}"
                        if faction_align:
                            faction_info += f" ({faction_align})"
                        if faction_desc:
                            faction_info += f": {faction_desc}"
                        context_parts.append(faction_info)

            if ws.timeline:
                context_parts.append(f"\nTimeline ({len(ws.timeline)} events):")
                for event in ws.timeline:
                    if isinstance(event, dict):
                        event_date = event.get('date', '')
                        event_name = event.get('event', '')
                        event_desc = event.get('description', '')
                        event_info = f"  • {event_date}: {event_name}"
                        if event_desc:
                            event_info += f" - {event_desc}"
                        context_parts.append(event_info)
        context_parts.append("")

    context = "\n".join(context_parts)

    # Create AI prompt
    outline_instruction = ""
    if outline:
        outline_instruction = f"""
9. Follow the book outline structure and ensure this chapter serves its role in the overall story arc
10. Set up and foreshadow elements that will be important in upcoming chapters"""

    prompt = f"""You are a creative writing assistant for a {project.genre} story.

{context}

# Task:
Write the full content for the chapter "{chapter.title}" based on the summary provided.

# Requirements:
1. Write in a narrative style appropriate for {project.genre}
2. Maintain continuity with previous chapters
3. Develop characters authentically based on their established personalities and stats
4. Progress any relevant quests naturally
5. Use the world setting and locations appropriately
6. Write approximately {target_word_count} words
7. Include dialogue, action, and description
8. Ensure the chapter flows well and ends with a natural conclusion or cliffhanger{outline_instruction}

# Chapter Summary to Base Content On:
{chapter.summary}

Please write the chapter content now:"""

    # Generate content using AI with retry logic
    story_agent = StoryAgent()
    max_retries = 3
    retry_count = 0
    last_error = None

    while retry_count < max_retries:
        try:
            result = await story_agent.ainvoke(prompt, context={})
            break  # Success, exit retry loop
        except Exception as e:
            last_error = e
            retry_count += 1
            error_str = str(e)

            # Check if it's a retryable error (overloaded, rate limit, timeout)
            is_retryable = any(x in error_str.lower() for x in ['overloaded', 'rate_limit', 'timeout', '529'])

            if retry_count < max_retries and is_retryable:
                import asyncio
                wait_time = 2 ** retry_count  # Exponential backoff: 2, 4, 8 seconds
                print(f"AI generation attempt {retry_count} failed: {error_str}. Retrying in {wait_time}s...")
                await asyncio.sleep(wait_time)
            else:
                # Non-retryable error or max retries reached
                print(f"AI generation failed after {retry_count} attempts: {error_str}")
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=f"AI service temporarily unavailable. Please try again in a few moments. Error: {error_str}"
                )

    if not result:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to generate content after multiple retries. Please try again later."
        )

    # Update chapter with generated content
    chapter.content = result["response"]
    chapter.word_count = len(result["response"].split())

    await db.commit()
    await db.refresh(chapter)

    # Update cache
    set_chapter_cache(chapter_id, serialize_model(chapter))

    return chapter


@router.get("/{chapter_id}/snapshots", response_model=List[Dict])
async def get_chapter_snapshots(
    chapter_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> List[Dict]:
    """
    Get all snapshots (START and END) for a specific chapter.

    Args:
        chapter_id: Chapter ID
        current_user: Current authenticated user
        db: Database session

    Returns:
        List of snapshot data including character states, quest states, and world state refs
    """
    # First verify the chapter exists and user has access
    result = await db.execute(
        select(Chapter).where(Chapter.id == chapter_id)
    )
    chapter = result.scalar_one_or_none()

    if not chapter:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chapter not found"
        )

    # Verify project access
    await verify_project_access(chapter.project_id, current_user, db)

    # Get all snapshots for this chapter
    snapshots_result = await db.execute(
        select(ChapterSnapshot)
        .where(ChapterSnapshot.chapter_id == chapter_id)
        .order_by(ChapterSnapshot.snapshot_type)  # START before END
    )
    snapshots = snapshots_result.scalars().all()

    # Format response
    response = []
    for snapshot in snapshots:
        response.append({
            "id": snapshot.id,
            "chapter_id": snapshot.chapter_id,
            "snapshot_type": snapshot.snapshot_type.value,
            "character_states": snapshot.character_states,
            "quest_states": snapshot.quest_states,
            "world_state_refs": snapshot.world_state_refs,
            "notes": snapshot.notes,
            "created_at": snapshot.created_at.isoformat(),
            "updated_at": snapshot.updated_at.isoformat()
        })

    return response


@router.post("/{chapter_id}/complete")
async def complete_chapter(
    chapter_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> Dict:
    """
    Mark chapter as complete and create END snapshot capturing final character states.

    Args:
        chapter_id: Chapter ID
        current_user: Current authenticated user
        db: Database session

    Returns:
        Success message with snapshot info
    """
    # Get chapter and verify access
    result = await db.execute(
        select(Chapter).where(Chapter.id == chapter_id)
    )
    chapter = result.scalar_one_or_none()

    if not chapter:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chapter not found"
        )

    await verify_project_access(chapter.project_id, current_user, db)

    # Check if END snapshot already exists
    existing_end_result = await db.execute(
        select(ChapterSnapshot)
        .where(ChapterSnapshot.chapter_id == chapter_id)
        .where(ChapterSnapshot.snapshot_type == SnapshotType.END)
    )
    existing_end_snapshot = existing_end_result.scalar_one_or_none()

    # Get all characters in the project
    characters_result = await db.execute(
        select(Character).where(Character.project_id == chapter.project_id)
    )
    characters = characters_result.scalars().all()

    # Get all quests in the project
    quests_result = await db.execute(
        select(Quest).where(Quest.project_id == chapter.project_id)
    )
    quests = quests_result.scalars().all()

    # Capture character states at END
    character_states = []
    for char in characters:
        character_states.append({
            "character_id": char.id,
            "name": char.name,
            "level": char.level,
            "class_name": char.class_name,
            "stats": char.stats,
            "skills": char.skills or [],
            "inventory": char.inventory or [],
            "personality_traits": char.personality_traits,
            "notes": f"State at end of chapter: {chapter.title}"
        })

    # Capture quest states at END
    quest_states = []
    for quest in quests:
        quest_states.append({
            "quest_id": quest.id,
            "quest_title": quest.title,
            "status": quest.status.value if hasattr(quest.status, 'value') else quest.status,
            "objectives": quest.objectives or [],
            "notes": ""
        })

    # Create or update END snapshot
    if existing_end_snapshot:
        # Update existing END snapshot
        existing_end_snapshot.character_states = character_states
        existing_end_snapshot.quest_states = quest_states
        existing_end_snapshot.world_state_refs = []
        existing_end_snapshot.notes = f"Chapter re-completed - final state updated"
        end_snapshot = existing_end_snapshot
        message = "Chapter END snapshot updated"
    else:
        # Create new END snapshot
        end_snapshot = ChapterSnapshot(
            chapter_id=chapter_id,
            snapshot_type=SnapshotType.END,
            character_states=character_states,
            quest_states=quest_states,
            world_state_refs=[],
            notes=f"Chapter completed - final state captured"
        )
        db.add(end_snapshot)
        message = "Chapter marked as complete"

    await db.commit()
    await db.refresh(end_snapshot)

    return {
        "message": message,
        "snapshot_id": end_snapshot.id,
        "snapshot_type": "END",
        "characters_captured": len(character_states),
        "quests_captured": len(quest_states)
    }


@router.post("/{chapter_id}/verify", status_code=status.HTTP_200_OK)
async def verify_chapter(
    chapter_id: str,
    target_word_count: int = None,
    min_word_count: int = 500,
    enable_ai_agents: bool = True,
    check_sequence: bool = False,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Verify chapter content quality using AI agents.

    This endpoint runs comprehensive validation on chapter content including:
    - Structural integrity (completeness, word count)
    - Content quality (outline alignment, character/quest consistency)
    - Continuity (snapshot validation, sequence checking)
    - Narrative quality (prose, pacing, character voice, show-don't-tell)

    Args:
        chapter_id: ID of chapter to verify
        target_word_count: Expected word count (optional)
        min_word_count: Minimum acceptable word count (default: 500)
        enable_ai_agents: Enable AI-powered narrative quality agents (default: True)
        check_sequence: Validate against previous chapter (default: False)

    Returns:
        Verification results with overall score and agent-specific feedback
    """
    from app.agents.chapter_verification import ChapterVerificationOrchestrator

    # Get chapter with all related data
    result = await db.execute(
        select(Chapter)
        .options(
            selectinload(Chapter.snapshots)
        )
        .where(Chapter.id == chapter_id)
    )
    chapter = result.scalar_one_or_none()

    if not chapter:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chapter not found"
        )

    # Verify user has access to the project
    await verify_project_access(chapter.project_id, current_user, db)

    # Build chapter data dict
    chapter_data = {
        "id": chapter.id,
        "title": chapter.title,
        "content": chapter.content,
        "summary": chapter.summary,
        "word_count": chapter.word_count,
        "order": chapter.order,
        "outline_id": chapter.outline_id,
        "act_number": chapter.act_number,
        "outline_chapter_number": chapter.outline_chapter_number,
        "snapshots": [
            {
                "id": s.id,
                "snapshot_type": s.snapshot_type.value if hasattr(s.snapshot_type, 'value') else s.snapshot_type,
                "character_states": s.character_states,
                "quest_states": s.quest_states,
                "world_state_refs": s.world_state_refs
            }
            for s in chapter.snapshots
        ] if chapter.snapshots else []
    }

    # Get project context
    project_result = await db.execute(
        select(Project).where(Project.id == chapter.project_id)
    )
    project = project_result.scalar_one()

    # Get characters
    char_result = await db.execute(
        select(Character).where(Character.project_id == chapter.project_id)
    )
    characters = char_result.scalars().all()

    # Get quests
    quest_result = await db.execute(
        select(Quest).where(Quest.project_id == chapter.project_id)
    )
    quests = quest_result.scalars().all()

    # Get outline if linked
    outline = None
    if chapter.outline_id:
        outline_result = await db.execute(
            select(Outline).where(Outline.id == chapter.outline_id)
        )
        outline = outline_result.scalar_one_or_none()

    # Get previous chapter if sequence check requested
    previous_chapter = None
    if check_sequence and chapter.order > 0:
        prev_result = await db.execute(
            select(Chapter)
            .options(selectinload(Chapter.snapshots))
            .where(
                Chapter.project_id == chapter.project_id,
                Chapter.order == chapter.order - 1
            )
        )
        prev_chapter = prev_result.scalar_one_or_none()

        if prev_chapter:
            previous_chapter = {
                "id": prev_chapter.id,
                "title": prev_chapter.title,
                "snapshots": [
                    {
                        "id": s.id,
                        "snapshot_type": s.snapshot_type.value if hasattr(s.snapshot_type, 'value') else s.snapshot_type,
                        "character_states": s.character_states,
                        "quest_states": s.quest_states,
                        "world_state_refs": s.world_state_refs
                    }
                    for s in prev_chapter.snapshots
                ] if prev_chapter.snapshots else []
            }

    # Build project data
    project_data = {
        "id": project.id,
        "title": project.title,
        "genre": project.genre,
        "description": project.description,
        "characters": [
            {
                "id": char.id,
                "name": char.name,
                "role": char.role,
                "description": char.description,
                "personality_traits": char.personality_traits,
                "importance": char.role  # Using role as importance proxy
            }
            for char in characters
        ],
        "quests": [
            {
                "id": quest.id,
                "title": quest.title,
                "description": quest.description,
                "status": quest.status.value if hasattr(quest.status, 'value') else quest.status
            }
            for quest in quests
        ],
        "outline": outline.content if outline else None
    }

    if previous_chapter:
        project_data["previous_chapter"] = previous_chapter

    # Run verification
    orchestrator = ChapterVerificationOrchestrator()

    verification_results = orchestrator.verify_chapter(
        chapter_data=chapter_data,
        project_data=project_data,
        target_word_count=target_word_count,
        min_word_count=min_word_count,
        enable_ai_agents=enable_ai_agents,
        check_sequence=check_sequence
    )

    return verification_results
