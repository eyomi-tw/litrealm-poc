"""Chapter CRUD endpoints."""

from typing import List, Dict
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
import asyncio
import json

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
from app.utils.auth import get_current_active_user, get_current_user_from_query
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


@router.put("/{chapter_id}")
async def update_chapter(
    chapter_id: str,
    chapter_data: ChapterUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> Dict:
    """
    Update a chapter with quick validation checks.

    Performs fast, rule-based validation on save to catch obvious issues like:
    - Anachronisms (modern terms in fantasy settings)
    - Real-world locations in fictional worlds
    - Genre inconsistencies

    For comprehensive AI-powered validation, use the /verify endpoint.

    Args:
        chapter_id: Chapter ID
        chapter_data: Chapter update data
        current_user: Current authenticated user
        db: Database session

    Returns:
        Dict with updated chapter and validation warnings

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

    # Verify project access and get project for genre
    project_result = await db.execute(
        select(Project).where(Project.id == chapter.project_id)
    )
    project = project_result.scalar_one_or_none()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    await verify_project_access(chapter.project_id, current_user, db)

    # Update only provided fields
    update_data = chapter_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(chapter, field, value)

    # Run quick validation if content was updated
    validation_result = None
    if 'content' in update_data and chapter.content:
        from app.utils.quick_validation import QuickValidator
        validator = QuickValidator(genre=project.genre)
        validation_result = validator.validate(
            content=chapter.content,
            title=chapter.title
        )

    await db.commit()
    await db.refresh(chapter)

    # Update cache
    set_chapter_cache(chapter_id, serialize_model(chapter))

    # Return chapter with validation warnings
    response = {
        "id": chapter.id,
        "project_id": chapter.project_id,
        "title": chapter.title,
        "content": chapter.content,
        "order": chapter.order,
        "summary": chapter.summary,
        "word_count": chapter.word_count,
        "outline_id": chapter.outline_id,
        "act_number": chapter.act_number,
        "outline_chapter_number": chapter.outline_chapter_number,
        "created_at": chapter.created_at.isoformat() if chapter.created_at else None,
        "updated_at": chapter.updated_at.isoformat() if chapter.updated_at else None,
    }

    if validation_result:
        response["validation"] = validation_result

    return response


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


@router.delete("/project/{project_id}/all", status_code=status.HTTP_200_OK)
async def delete_all_chapters(
    project_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> Dict:
    """
    Delete all chapters for a project.

    Args:
        project_id: Project ID
        current_user: Current authenticated user
        db: Database session

    Returns:
        Dictionary with deletion count

    Raises:
        HTTPException: If project not found or user doesn't have access
    """
    # Verify project access
    await verify_project_access(project_id, current_user, db)

    # Get all chapters for the project
    result = await db.execute(
        select(Chapter).where(Chapter.project_id == project_id)
    )
    chapters = result.scalars().all()

    chapter_count = len(chapters)

    # Delete all chapters
    for chapter in chapters:
        delete_chapter_cache(str(chapter.id), project_id)
        await db.delete(chapter)

    await db.commit()

    return {
        "message": f"Successfully deleted {chapter_count} chapters",
        "deleted_count": chapter_count
    }


@router.post("/{chapter_id}/generate-content", response_model=ChapterResponse)
async def generate_chapter_content(
    chapter_id: str,
    project_id: str,
    target_word_count: int = 2500,  # Updated default: 2500 words per chapter (40K / 16 chapters = 2500)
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

    **Word Count**: Default target is 2,500 words per chapter. For a 16-chapter book, this yields 40,000 total words.

    Args:
        chapter_id: Chapter ID to generate content for
        project_id: Project ID for context
        target_word_count: Target word count for chapter (default: 2500)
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
6. **CRITICAL: Write EXACTLY {target_word_count} words** (minimum {int(target_word_count * 0.9)} words, maximum {int(target_word_count * 1.1)} words)
7. Include dialogue, action, and description
8. Ensure the chapter flows well and ends with a natural conclusion or cliffhanger{outline_instruction}

# Chapter Summary to Base Content On:
{chapter.summary}

**IMPORTANT**: This chapter must contain at least {int(target_word_count * 0.9)} words. The target is {target_word_count} words. Write a complete, well-developed chapter that meets this requirement.

Please write the chapter content now:"""

    # Generate content using AI with retry logic
    story_agent = StoryAgent()
    max_retries = 5  # Increased from 3 to allow for word count retries
    retry_count = 0
    last_error = None

    # Minimum acceptable word count (90% of target, aligned with validation)
    min_acceptable_words = int(target_word_count * 0.9)
    max_acceptable_words = int(target_word_count * 1.1)

    while retry_count < max_retries:
        try:
            result = await story_agent.ainvoke(prompt, context={})

            # STRICT WORD COUNT VALIDATION
            if result and result.get("response"):
                generated_content = result["response"]
                from app.utils.text import count_words
                actual_word_count = count_words(generated_content)

                # Check if word count meets minimum requirement
                if actual_word_count < min_acceptable_words:
                    retry_count += 1
                    word_shortage = target_word_count - actual_word_count

                    if retry_count < max_retries:
                        print(f"Generated content too short: {actual_word_count} words (target: {target_word_count}, min: {min_acceptable_words}). Retry {retry_count}/{max_retries}")

                        # Update prompt to emphasize word count requirement
                        prompt = f"""You are a creative writing assistant for a {project.genre} story.

{context}

# Task:
Write the full content for the chapter "{chapter.title}" based on the summary provided.

# CRITICAL REQUIREMENTS:
**YOUR PREVIOUS ATTEMPT WAS TOO SHORT ({actual_word_count} words). YOU MUST WRITE AT LEAST {min_acceptable_words} WORDS.**

The target is {target_word_count} words. You MUST write between {min_acceptable_words} and {max_acceptable_words} words.

DO NOT write a short summary or abbreviated version. Write the COMPLETE, FULL chapter with:
- Detailed scene descriptions and world-building
- Extended character dialogue and interactions
- Inner thoughts and character development
- Action sequences described in detail
- Proper pacing with scene transitions
- Rich sensory details (sights, sounds, smells, feelings)

# Additional Requirements:
1. Write in a narrative style appropriate for {project.genre}
2. Maintain continuity with previous chapters
3. Develop characters authentically based on their established personalities and stats
4. Progress any relevant quests naturally
5. Use the world setting and locations appropriately
6. Include extensive dialogue, action, and description
7. Ensure the chapter flows well and ends with a natural conclusion or cliffhanger{outline_instruction}

# Chapter Summary to Base Content On:
{chapter.summary}

**YOU MUST ADD {word_shortage} MORE WORDS TO REACH THE MINIMUM REQUIREMENT OF {min_acceptable_words} WORDS.**

Write the COMPLETE, FULL-LENGTH chapter now (minimum {min_acceptable_words} words):"""

                        import asyncio
                        await asyncio.sleep(2)  # Brief pause before retry
                        continue  # Retry with updated prompt
                    else:
                        # Max retries reached, but content is too short
                        raise HTTPException(
                            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail=f"AI generated content is too short: {actual_word_count} words (minimum required: {min_acceptable_words} words, target: {target_word_count} words). Please try generating again or adjust the target word count."
                        )

                # Word count is acceptable, break out of retry loop
                print(f"Content generation successful: {actual_word_count} words (target: {target_word_count})")
                break
            else:
                raise ValueError("No response generated from AI")

        except HTTPException:
            # Re-raise HTTP exceptions directly
            raise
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

    if not result or not result.get("response"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to generate content after multiple retries. Please try again later."
        )

    # Update chapter with generated content
    from app.utils.text import count_words
    chapter.content = result["response"]
    chapter.word_count = count_words(result["response"])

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

    # Get project for genre context
    project_result = await db.execute(
        select(Project).where(Project.id == chapter.project_id)
    )
    project = project_result.scalar_one()

    # Get START snapshot to see initial states
    start_snapshot_result = await db.execute(
        select(ChapterSnapshot)
        .where(ChapterSnapshot.chapter_id == chapter_id)
        .where(ChapterSnapshot.snapshot_type == SnapshotType.START)
    )
    start_snapshot = start_snapshot_result.scalar_one_or_none()

    # Use AI to analyze chapter content and derive progression
    character_states = []
    quest_states = []
    analysis_notes = ""

    if chapter.content and start_snapshot:
        try:
            # Import the progression analyzer
            from app.agents.character_progression_analyzer import CharacterProgressionAnalyzer

            analyzer = CharacterProgressionAnalyzer()

            # Analyze chapter for progression
            progression_result = analyzer.analyze_chapter(
                chapter_content=chapter.content,
                chapter_title=chapter.title,
                start_character_states=start_snapshot.character_states,
                start_quest_states=start_snapshot.quest_states,
                genre=project.genre
            )

            # Use AI-derived states
            character_states = progression_result.get("character_states", [])
            quest_states = progression_result.get("quest_states", [])
            analysis_notes = progression_result.get("analysis_notes", "AI progression analysis completed")

        except Exception as e:
            print(f"Error in AI progression analysis: {e}")
            # Fallback: use current database states
            analysis_notes = f"AI analysis failed, using current states: {str(e)}"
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
                    "notes": f"State at end of chapter: {chapter.title} (fallback)"
                })

            for quest in quests:
                quest_states.append({
                    "quest_id": quest.id,
                    "quest_title": quest.title,
                    "status": quest.status.value if hasattr(quest.status, 'value') else quest.status,
                    "objectives": quest.objectives or [],
                    "notes": ""
                })
    else:
        # No content or no START snapshot - use current states
        analysis_notes = "No chapter content or START snapshot - using current states"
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

        for quest in quests:
            quest_states.append({
                "quest_id": quest.id,
                "quest_title": quest.title,
                "status": quest.status.value if hasattr(quest.status, 'value') else quest.status,
                "objectives": quest.objectives or [],
                "notes": ""
            })

    # Create or update END snapshot
    snapshot_notes = f"{analysis_notes}" if analysis_notes else "Chapter completed - final state captured"

    if existing_end_snapshot:
        # Update existing END snapshot
        existing_end_snapshot.character_states = character_states
        existing_end_snapshot.quest_states = quest_states
        existing_end_snapshot.world_state_refs = []
        existing_end_snapshot.notes = f"Chapter re-completed - {snapshot_notes}"
        end_snapshot = existing_end_snapshot
        message = "Chapter END snapshot updated (AI-analyzed progression)"
    else:
        # Create new END snapshot
        end_snapshot = ChapterSnapshot(
            chapter_id=chapter_id,
            snapshot_type=SnapshotType.END,
            character_states=character_states,
            quest_states=quest_states,
            world_state_refs=[],
            notes=snapshot_notes
        )
        db.add(end_snapshot)
        message = "Chapter marked as complete (AI-analyzed progression)"

    await db.commit()
    await db.refresh(end_snapshot)

    # Update the actual character records with the END snapshot states
    # This propagates character progression to subsequent chapters
    characters_updated = 0
    for char_state in character_states:
        char_id = char_state.get("character_id")
        if char_id:
            # Get the character from the database
            char_result = await db.execute(
                select(Character).where(Character.id == char_id)
            )
            character = char_result.scalar_one_or_none()

            if character:
                # Update character with END snapshot state
                character.level = char_state.get("level", character.level)
                character.class_name = char_state.get("class_name", character.class_name)
                character.stats = char_state.get("stats", character.stats)
                character.skills = char_state.get("skills", character.skills)
                character.inventory = char_state.get("inventory", character.inventory)
                character.personality_traits = char_state.get("personality_traits", character.personality_traits)
                characters_updated += 1

    # Update quest states as well
    quests_updated = 0
    for quest_state in quest_states:
        quest_id = quest_state.get("quest_id")
        if quest_id:
            quest_result = await db.execute(
                select(Quest).where(Quest.id == quest_id)
            )
            quest = quest_result.scalar_one_or_none()

            if quest:
                # Update quest status and objectives
                quest_status = quest_state.get("status")
                if quest_status:
                    quest.status = quest_status
                quest_objectives = quest_state.get("objectives")
                if quest_objectives is not None:
                    quest.objectives = quest_objectives
                quests_updated += 1

    await db.commit()

    return {
        "message": f"{message}. Updated {characters_updated} characters and {quests_updated} quests.",
        "snapshot_id": end_snapshot.id,
        "snapshot_type": "END",
        "characters_captured": len(character_states),
        "quests_captured": len(quest_states),
        "characters_updated": characters_updated,
        "quests_updated": quests_updated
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
        "outline": {
            "title": outline.title,
            "description": outline.description,
            "structure": outline.structure
        } if outline else None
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


@router.post("/project/{project_id}/generate-all-empty", status_code=status.HTTP_200_OK)
async def generate_all_empty_chapters(
    project_id: str,
    min_total_words: int = 40000,
    target_word_count_per_chapter: int = None,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Generate content for ALL empty chapters in a project, ensuring the book reaches minimum 40K words.

    This endpoint:
    1. Calculates how many words are needed to reach 40K minimum
    2. Distributes those words evenly across empty chapters
    3. Generates content for each empty chapter sequentially
    4. Verifies the book meets the 40K minimum after generation

    **Use Case**: When you want to complete your entire book and ensure it meets publishing standards (40K minimum).

    Args:
        project_id: Project ID
        min_total_words: Minimum total words for book (default: 40,000)
        target_word_count_per_chapter: Optional fixed word count per chapter (overrides calculation)
        current_user: Current authenticated user
        db: Database session

    Returns:
        Summary of generation results with total words, chapters generated, and validation status
    """
    import asyncio

    # Verify project access
    project = await verify_project_access(project_id, current_user, db)

    # Get all chapters for the project
    result = await db.execute(
        select(Chapter)
        .where(Chapter.project_id == project_id)
        .order_by(Chapter.order)
    )
    all_chapters = result.scalars().all()

    if not all_chapters:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No chapters found for this project. Create chapters first."
        )

    # Identify empty chapters
    empty_chapters = []
    current_total_words = 0

    for chapter in all_chapters:
        content = chapter.content
        if not content or not content.strip():
            empty_chapters.append(chapter)
        else:
            current_total_words += len(content.split())

    if not empty_chapters:
        return {
            "message": "No empty chapters to generate",
            "total_words": current_total_words,
            "empty_chapters": 0,
            "generated_chapters": 0,
            "meets_minimum": current_total_words >= min_total_words
        }

    # Calculate words needed to reach minimum
    words_needed = max(0, min_total_words - current_total_words)

    # Calculate target words per empty chapter
    if target_word_count_per_chapter:
        # Use fixed target if specified
        words_per_chapter = target_word_count_per_chapter
    else:
        # Calculate distribution to meet minimum
        if words_needed > 0:
            # Distribute words needed across empty chapters
            # Add 10% buffer to account for AI variance (may generate slightly less than requested)
            words_per_chapter = int((words_needed / len(empty_chapters)) * 1.1)
            # Ensure minimum of 500 words per chapter (very short chapter)
            words_per_chapter = max(500, words_per_chapter)
        else:
            # Already meet minimum, use standard chapter length
            words_per_chapter = 2500

    # Generate content for each empty chapter
    generated_count = 0
    failed_chapters = []
    generated_words = 0

    for chapter in empty_chapters:
        try:
            # Generate content using the single chapter endpoint logic
            # We'll reuse the same logic but inline here for bulk processing

            if not chapter.summary:
                failed_chapters.append({
                    "chapter_id": chapter.id,
                    "chapter_title": chapter.title,
                    "reason": "No summary - skipped"
                })
                continue

            # Get project context (characters, quests, world states, outline)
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
                    ChapterSnapshot.chapter_id == chapter.id,
                    ChapterSnapshot.snapshot_type == SnapshotType.START
                )
            )
            start_snapshot = existing_start.scalar_one_or_none()

            if not start_snapshot:
                # Create new START snapshot
                start_snapshot = ChapterSnapshot(
                    chapter_id=chapter.id,
                    snapshot_type=SnapshotType.START,
                    character_states=character_states,
                    quest_states=quest_states,
                    world_state_refs=world_state_refs,
                    notes="Snapshot before AI content generation (bulk)"
                )
                db.add(start_snapshot)
                await db.commit()
                await db.refresh(start_snapshot)

            # Build context
            previous_chapters = [ch for ch in all_chapters if ch.order < chapter.order]

            context_parts = [
                f"# Project: {project.title}",
                f"Genre: {project.genre}",
                f"Description: {project.description}",
                "",
                f"# Current Chapter: {chapter.title}",
                f"Chapter Number: {chapter.order + 1}",
                f"Summary: {chapter.summary}",
                ""
            ]

            # Add previous chapters for continuity
            if previous_chapters:
                context_parts.append("# Previous Chapters (for continuity):")
                for prev_ch in previous_chapters[-2:]:  # Last 2 chapters
                    context_parts.append(f"\n## {prev_ch.title}")
                    if prev_ch.content and len(prev_ch.content) > 150:
                        context_parts.append(f"Excerpt: {prev_ch.content[:150]}...")
                context_parts.append("")

            # Add characters
            if characters:
                context_parts.append("# Characters:")
                for char in characters[:5]:  # Limit to 5 main characters
                    context_parts.append(f"• {char.name} (Level {char.level} {char.class_name})")
                context_parts.append("")

            # Add active quests
            if quests:
                context_parts.append("# Active Quests:")
                for quest in quests[:3]:  # Limit to 3 quests
                    if quest.status in ['not_started', 'in_progress']:
                        context_parts.append(f"• {quest.title} ({quest.status})")
                context_parts.append("")

            context = "\n".join(context_parts)

            # Create AI prompt
            prompt = f"""You are a creative writing assistant for a {project.genre} story.

{context}

# Task:
Write the full content for the chapter "{chapter.title}" based on the summary provided.

# Requirements:
1. Write in a narrative style appropriate for {project.genre}
2. Maintain continuity with previous chapters
3. Include dialogue, action, and description
4. **CRITICAL: Write EXACTLY {words_per_chapter} words** (minimum {int(words_per_chapter * 0.9)} words)

# Chapter Summary:
{chapter.summary}

**IMPORTANT**: This chapter must contain at least {int(words_per_chapter * 0.9)} words. The target is {words_per_chapter} words.

Please write the chapter content now:"""

            # Generate content using AI with word count validation
            story_agent = StoryAgent()
            min_acceptable_words = int(words_per_chapter * 0.9)
            max_acceptable_words = int(words_per_chapter * 1.1)

            # Try up to 3 times to get acceptable word count
            generation_attempts = 0
            max_generation_attempts = 3
            generation_successful = False

            while generation_attempts < max_generation_attempts:
                try:
                    result = await story_agent.ainvoke(prompt, context={})

                    if result and result.get("response"):
                        from app.utils.text import count_words
                        actual_word_count = count_words(result["response"])

                        # Check if word count meets minimum
                        if actual_word_count >= min_acceptable_words:
                            # Success!
                            chapter.content = result["response"]
                            chapter.word_count = actual_word_count
                            generated_words += actual_word_count
                            generation_successful = True
                            break
                        else:
                            # Too short, retry with stronger emphasis
                            generation_attempts += 1
                            if generation_attempts < max_generation_attempts:
                                word_shortage = words_per_chapter - actual_word_count
                                prompt = f"""You are a creative writing assistant for a {project.genre} story.

{context}

# Task:
Write the full content for the chapter "{chapter.title}" based on the summary provided.

# CRITICAL REQUIREMENTS:
**YOUR PREVIOUS ATTEMPT WAS TOO SHORT ({actual_word_count} words). YOU MUST WRITE AT LEAST {min_acceptable_words} WORDS.**

The target is {words_per_chapter} words. Write the COMPLETE, FULL chapter with detailed descriptions, dialogue, and action.

**YOU MUST ADD {word_shortage} MORE WORDS.**

# Chapter Summary:
{chapter.summary}

Write the COMPLETE chapter now (minimum {min_acceptable_words} words):"""
                                await asyncio.sleep(2)
                                continue
                    else:
                        raise ValueError("No response from AI")

                except Exception as gen_error:
                    generation_attempts += 1
                    if generation_attempts >= max_generation_attempts:
                        raise gen_error
                    await asyncio.sleep(2)

            if not generation_successful:
                raise ValueError(f"Failed to generate content meeting minimum {min_acceptable_words} words after {max_generation_attempts} attempts")

            await db.commit()
            await db.refresh(chapter)

            generated_count += 1

            # Update cache
            set_chapter_cache(chapter.id, serialize_model(chapter))

        except Exception as e:
            failed_chapters.append({
                "chapter_id": chapter.id,
                "chapter_title": chapter.title,
                "reason": f"Generation failed: {str(e)}"
            })
            continue

    # Calculate final total
    final_total_words = current_total_words + generated_words

    # Run project verification to check 40K minimum
    from app.agents.project_verification import ProjectVerificationOrchestrator

    verification_orchestrator = ProjectVerificationOrchestrator()
    verification_results = verification_orchestrator.verify_project(
        project_data={
            "id": project.id,
            "title": project.title,
            "chapters": [
                {
                    "id": ch.id,
                    "title": ch.title,
                    "content": ch.content,
                    "order": ch.order,
                    "word_count": ch.word_count
                }
                for ch in all_chapters
            ]
        },
        min_total_words=min_total_words
    )

    # Determine success message based on results
    meets_minimum = final_total_words >= min_total_words
    if meets_minimum:
        message = f"Successfully generated content for {generated_count}/{len(empty_chapters)} chapters. Book now has {final_total_words:,} words (meets {min_total_words:,} minimum)."
    else:
        shortage = min_total_words - final_total_words
        message = f"Generated {generated_count}/{len(empty_chapters)} chapters ({generated_words:,} words), but book is still {shortage:,} words short of {min_total_words:,} minimum. Consider expanding existing chapters or adding more content."

    return {
        "message": message,
        "initial_total_words": current_total_words,
        "generated_words": generated_words,
        "final_total_words": final_total_words,
        "min_total_words": min_total_words,
        "meets_minimum": meets_minimum,
        "target_words_per_chapter": words_per_chapter,
        "empty_chapters_found": len(empty_chapters),
        "chapters_generated": generated_count,
        "failed_chapters": failed_chapters,
        "verification": verification_results
    }


@router.get("/project/{project_id}/generate-all-empty-stream")
async def generate_all_empty_chapters_stream(
    project_id: str,
    min_total_words: int = 40000,
    target_word_count_per_chapter: int = None,
    current_user: User = Depends(get_current_user_from_query),
    db: AsyncSession = Depends(get_db)
):
    """
    Stream chapter generation progress using Server-Sent Events (SSE).

    This endpoint generates content for all empty chapters and sends real-time updates
    as each chapter is completed. Perfect for showing progress in the UI.

    Event types:
    - "start": Initial event with total chapters to generate
    - "progress": Sent after each chapter is generated
    - "complete": Final event with summary
    - "error": Sent if generation fails

    Example usage in frontend:
    ```javascript
    const eventSource = new EventSource('/api/chapters/project/{id}/generate-all-empty-stream?min_total_words=40000');
    eventSource.addEventListener('progress', (e) => {
        const data = JSON.parse(e.data);
        console.log(`Generated chapter ${data.current}/${data.total}`);
    });
    ```
    """

    async def event_generator():
        """Generate SSE events for chapter generation progress."""
        try:
            # Verify project access
            project = await verify_project_access(project_id, current_user, db)

            # Get all chapters
            result = await db.execute(
                select(Chapter)
                .where(Chapter.project_id == project_id)
                .order_by(Chapter.order)
            )
            all_chapters = result.scalars().all()

            if not all_chapters:
                yield f"event: error\ndata: {json.dumps({'error': 'No chapters found'})}\n\n"
                return

            # Identify empty chapters (matching frontend logic: < 100 characters)
            empty_chapters = []
            current_total_words = 0

            for chapter in all_chapters:
                content = chapter.content
                if not content or len(content.strip()) < 100:
                    # Chapter is considered empty if no content or less than 100 characters
                    empty_chapters.append(chapter)
                else:
                    from app.utils.text import count_words
                    current_total_words += count_words(content)

            if not empty_chapters:
                yield f"event: complete\ndata: {json.dumps({'generated_count': 0, 'total': 0, 'failed_count': 0, 'initial_words': current_total_words, 'generated_words': 0, 'final_total_words': current_total_words, 'min_total_words': min_total_words, 'meets_minimum': current_total_words >= min_total_words, 'failed_chapters': [], 'message': 'No empty chapters to generate'})}\n\n"
                return

            # Calculate words per chapter
            words_needed = max(0, min_total_words - current_total_words)

            if target_word_count_per_chapter:
                words_per_chapter = target_word_count_per_chapter
            else:
                if words_needed > 0:
                    words_per_chapter = int((words_needed / len(empty_chapters)) * 1.1)
                    words_per_chapter = max(500, words_per_chapter)
                else:
                    words_per_chapter = 2500

            # Send start event
            yield f"event: start\ndata: {json.dumps({'total_chapters': len(empty_chapters), 'total': len(empty_chapters), 'target_words_per_chapter': words_per_chapter, 'current_total_words': current_total_words, 'min_total_words': min_total_words})}\n\n"

            # Generate each chapter
            generated_count = 0
            failed_chapters = []
            generated_words = 0

            for idx, chapter in enumerate(empty_chapters, 1):
                try:
                    # Skip chapters without summary
                    if not chapter.summary:
                        failed_chapters.append({
                            "chapter_id": str(chapter.id),
                            "chapter_title": chapter.title,
                            "reason": "No summary"
                        })
                        yield f"event: progress\ndata: {json.dumps({'current': idx, 'total': len(empty_chapters), 'chapter_title': chapter.title, 'status': 'skipped', 'reason': 'No summary'})}\n\n"
                        continue

                    # Get project context (simplified - reuse from bulk generation)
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
                            ChapterSnapshot.chapter_id == chapter.id,
                            ChapterSnapshot.snapshot_type == SnapshotType.START
                        )
                    )
                    start_snapshot = existing_start.scalar_one_or_none()

                    if not start_snapshot:
                        # Create new START snapshot
                        start_snapshot = ChapterSnapshot(
                            chapter_id=chapter.id,
                            snapshot_type=SnapshotType.START,
                            character_states=character_states,
                            quest_states=quest_states,
                            world_state_refs=world_state_refs,
                            notes="Snapshot before AI content generation (streaming)"
                        )
                        db.add(start_snapshot)
                        await db.commit()
                        await db.refresh(start_snapshot)

                    # Build context
                    previous_chapters = [ch for ch in all_chapters if ch.order < chapter.order]

                    context_parts = [
                        f"# Project: {project.title}",
                        f"Genre: {project.genre}",
                        f"Description: {project.description}",
                        "",
                        f"# Current Chapter: {chapter.title}",
                        f"Chapter Number: {chapter.order + 1}",
                        f"Summary: {chapter.summary}",
                        ""
                    ]

                    # Add previous chapters context
                    if previous_chapters:
                        context_parts.append("# Previous Chapters (for continuity):")
                        for prev_ch in previous_chapters[-2:]:
                            context_parts.append(f"\n## {prev_ch.title}")
                            if prev_ch.content and len(prev_ch.content) > 150:
                                context_parts.append(f"Excerpt: {prev_ch.content[:150]}...")
                        context_parts.append("")

                    # Add characters
                    if characters:
                        context_parts.append("# Characters:")
                        for char in characters[:5]:
                            context_parts.append(f"• {char.name} (Level {char.level} {char.class_name})")
                        context_parts.append("")

                    # Add quests
                    if quests:
                        context_parts.append("# Active Quests:")
                        for quest in quests[:3]:
                            if quest.status in ['not_started', 'in_progress']:
                                context_parts.append(f"• {quest.title} ({quest.status})")
                        context_parts.append("")

                    # Build project context for LangGraph generator
                    project_context = {
                        "title": project.title,
                        "genre": project.genre,
                        "description": project.description,
                        "characters": [
                            {
                                "name": char.name,
                                "level": char.level,
                                "class_name": char.class_name,
                                "description": char.description
                            }
                            for char in characters[:5]
                        ],
                        "quests": [
                            {
                                "title": quest.title,
                                "description": quest.description,
                                "status": quest.status
                            }
                            for quest in quests[:3]
                            if quest.status in ['not_started', 'in_progress']
                        ],
                        "previous_chapters": [
                            {
                                "title": prev_ch.title,
                                "content": prev_ch.content
                            }
                            for prev_ch in previous_chapters[-3:]  # Last 3 chapters
                            if prev_ch.content
                        ]
                    }

                    # Use LangGraph-based chapter generator with validation loop
                    from app.agents.chapter_generation_graph import create_chapter_generator

                    generator = create_chapter_generator(
                        max_iterations=3,  # Allow up to 3 refinement iterations
                        min_acceptable_score=0.8  # Require 80% validation score
                    )

                    # Generate chapter content with automatic validation and refinement
                    generation_result = generator.generate_chapter_content(
                        chapter_title=chapter.title,
                        chapter_summary=chapter.summary,
                        target_word_count=words_per_chapter,
                        project_context=project_context
                    )

                    # Extract results
                    generated_content = generation_result["content"]
                    word_count = generation_result["word_count"]
                    iterations_used = generation_result["metadata"]["iterations"]
                    final_score = generation_result["metadata"]["final_score"]
                    target_achieved = generation_result["metadata"]["target_achieved"]

                    # Update chapter
                    chapter.content = generated_content
                    chapter.word_count = word_count
                    generated_words += word_count

                    # Track if validation failed even after retries
                    if not target_achieved:
                        failed_chapters.append({
                            "chapter_id": str(chapter.id),
                            "chapter_title": chapter.title,
                            "reason": f"Word count validation did not achieve target after {iterations_used} iterations: {word_count} words (target: {words_per_chapter}, score: {final_score:.2%})",
                            "validation_score": final_score
                        })

                    await db.commit()
                    await db.refresh(chapter)

                    # Update cache
                    set_chapter_cache(chapter.id, serialize_model(chapter))

                    generated_count += 1

                    # Send progress event
                    yield f"event: progress\ndata: {json.dumps({'current': idx, 'total': len(empty_chapters), 'chapter_id': str(chapter.id), 'chapter_title': chapter.title, 'word_count': chapter.word_count, 'status': 'completed', 'generated_words': generated_words, 'current_total': current_total_words + generated_words, 'iterations': iterations_used, 'validation_score': final_score})}\n\n"

                except Exception as e:
                    error_msg = str(e)
                    failed_chapters.append({
                        "chapter_id": str(chapter.id),
                        "chapter_title": chapter.title,
                        "reason": error_msg
                    })
                    yield f"event: progress\ndata: {json.dumps({'current': idx, 'total': len(empty_chapters), 'chapter_title': chapter.title, 'status': 'failed', 'error': error_msg})}\n\n"

            # Calculate final total
            final_total_words = current_total_words + generated_words
            meets_minimum = final_total_words >= min_total_words

            # Run project-level validation after generation completes
            from app.agents.project_verification import ProjectVerificationOrchestrator

            # Refresh chapters from database to get latest content
            result = await db.execute(
                select(Chapter)
                .where(Chapter.project_id == project_id)
                .order_by(Chapter.order)
            )
            all_chapters_refreshed = result.scalars().all()

            # Build project data for validation
            project_data = {
                "id": project.id,
                "title": project.title,
                "genre": project.genre,
                "description": project.description,
                "chapters": [
                    {
                        "id": str(ch.id),
                        "title": ch.title,
                        "content": ch.content or "",
                        "order": ch.order,
                        "word_count": ch.word_count or 0
                    }
                    for ch in all_chapters_refreshed
                ]
            }

            # Run project verification
            verification_orchestrator = ProjectVerificationOrchestrator()
            verification_results = verification_orchestrator.verify_project(
                project_data=project_data,
                min_total_words=min_total_words,
                min_chapter_words=500
            )

            # Send verification event with results
            yield f"event: verification\ndata: {json.dumps(verification_results)}\n\n"

            # Send complete event
            yield f"event: complete\ndata: {json.dumps({'generated_count': generated_count, 'total': len(empty_chapters), 'failed_count': len(failed_chapters), 'initial_words': current_total_words, 'generated_words': generated_words, 'final_total_words': final_total_words, 'min_total_words': min_total_words, 'meets_minimum': meets_minimum, 'failed_chapters': failed_chapters, 'verification': verification_results})}\n\n"

        except Exception as e:
            yield f"event: error\ndata: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # Disable nginx buffering
        }
    )
