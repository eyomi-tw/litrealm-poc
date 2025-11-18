from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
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
    project_id: str,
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
    outline_id: str,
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
    outline_id: str,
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
    outline_id: str,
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


@router.post("/{outline_id}/verify", response_model=dict)
async def verify_outline_quality(
    outline_id: str,
    requested_chapters: int = 10,
    enable_ai_agents: bool = True,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Verify the quality of an existing outline (manual or AI-generated).

    This endpoint runs all verification agents to assess:
    - Structural integrity (schema, completeness, consistency)
    - Content quality (character usage, quest integration, world state coherence, pacing)
    - Narrative quality (plot coherence, character development, conflicts, themes)
    - Technical quality (length validation, duplicate detection)

    Returns detailed verification results with scores and suggestions.
    """
    # Get the outline
    result = await db.execute(select(Outline).where(Outline.id == outline_id))
    outline = result.scalar_one_or_none()

    if not outline:
        raise HTTPException(status_code=404, detail="Outline not found")

    # Verify project ownership
    project_result = await db.execute(select(Project).where(Project.id == outline.project_id))
    project = project_result.scalar_one_or_none()

    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    # Fetch project context
    characters_result = await db.execute(
        select(Character).where(Character.project_id == project.id)
    )
    characters = characters_result.scalars().all()

    quests_result = await db.execute(
        select(Quest).where(Quest.project_id == project.id)
    )
    quests = quests_result.scalars().all()

    world_states_result = await db.execute(
        select(WorldState).where(WorldState.project_id == project.id)
    )
    world_states = world_states_result.scalars().all()

    # Prepare project data
    project_data = {
        "title": project.title,
        "genre": project.genre,
        "description": project.description,
        "characters": [
            {
                "name": char.name,
                "level": char.level,
                "class": char.class_name,
                "description": char.description
            }
            for char in characters
        ],
        "quests": [
            {
                "title": quest.title,
                "description": quest.description
            }
            for quest in quests
        ],
        "world_states": [
            {
                "name": ws.name,
                "description": ws.description,
                "locations": ws.locations or [],
                "factions": ws.factions or []
            }
            for ws in world_states
        ]
    }

    # Run verification
    from app.agents.outline_refinement_graph import create_refinement_graph

    graph = create_refinement_graph(enable_ai_agents=enable_ai_agents)

    verification_result = graph.verify_existing_outline(
        outline_data=outline.structure if isinstance(outline.structure, dict) else {"structure": outline.structure},
        project_data=project_data,
        user_context=outline.description or "",
        requested_chapters=requested_chapters
    )

    return {
        "outline_id": outline_id,
        "outline_title": outline.title,
        **verification_result
    }


@router.post("/generate-ai", response_model=dict)
async def generate_outline_with_ai(
    project_id: str,
    prompt: str,
    num_chapters: int = 10,
    max_refinement_iterations: int = 3,
    target_quality_score: float = 0.75,
    enable_ai_verification: bool = True,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Generate an outline using AI with automatic quality verification and refinement.

    This endpoint:
    1. Generates an initial outline based on project context
    2. Runs quality verification agents
    3. Iteratively refines the outline until target quality is achieved (max 3 iterations)
    4. Saves the final outline to the database

    Parameters:
    - max_refinement_iterations: Maximum number of refinement cycles (default: 3, prevents infinite loops)
    - target_quality_score: Target quality score 0.0-1.0 (default: 0.75)
    - enable_ai_verification: Use AI-powered narrative analysis agents (default: True)
    """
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

    # Prepare project data for refinement graph
    project_data = {
        "title": project.title,
        "genre": project.genre,
        "description": project.description,
        "characters": [
            {
                "name": char.name,
                "level": char.level,
                "class": char.class_name,
                "description": char.description
            }
            for char in characters
        ],
        "quests": [
            {
                "title": quest.title,
                "description": quest.description
            }
            for quest in quests
        ],
        "world_states": [
            {
                "name": ws.name,
                "description": ws.description,
                "locations": ws.locations or [],
                "factions": ws.factions or []
            }
            for ws in world_states
        ]
    }

    # Generate outline with AI verification and refinement
    if not settings.ANTHROPIC_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="Anthropic API key not configured. Please set ANTHROPIC_API_KEY environment variable."
        )

    import logging
    logger = logging.getLogger(__name__)

    from app.agents.outline_refinement_graph import create_refinement_graph

    try:
        logger.info(f"Starting AI outline generation and refinement (max {max_refinement_iterations} iterations, target score: {target_quality_score:.2%})")

        # Create refinement graph
        graph = create_refinement_graph(
            max_iterations=max_refinement_iterations,
            target_score=target_quality_score,
            enable_ai_agents=enable_ai_verification
        )

        # Generate and refine outline
        result = graph.generate_and_refine_outline(
            project_data=project_data,
            user_prompt=prompt,
            requested_chapters=num_chapters
        )

        outline_data = result["outline"]
        verification = result["verification"]
        metadata = result["metadata"]

        logger.info(f"Outline generation complete after {metadata['iterations']} iterations")
        logger.info(f"Final quality score: {metadata['final_score']:.2%} ({metadata['quality_tier']})")

        # Create verification summary for notes
        verification_summary = f"""
OUTLINE QUALITY REPORT
======================
Quality Tier: {metadata['quality_tier']}
Final Score: {metadata['final_score']:.2%}
Target Achieved: {'Yes' if metadata['target_achieved'] else 'No'}
Refinement Iterations: {metadata['iterations']}/{max_refinement_iterations}

Iteration History:
{chr(10).join(f"  Iteration {h['iteration']}: {h['score']:.2%} ({h['quality_tier']}) - {h['passed_agents']}/{h['total_agents']} agents passed" for h in metadata['iteration_history'])}

Top Issues:
{chr(10).join(f"  - {issue}" for issue in verification['overall']['issues'][:5]) if verification['overall']['issues'] else '  None'}

Top Suggestions:
{chr(10).join(f"  - {suggestion}" for suggestion in verification['overall']['suggestions'][:5]) if verification['overall']['suggestions'] else '  None'}

---
Original Notes:
{outline_data.get("notes", "")}
"""

        # Create outline from refined AI response
        new_outline = Outline(
            project_id=project_id,
            title=outline_data.get("title", "AI Generated Outline"),
            description=outline_data.get("description", ""),
            structure=outline_data.get("structure", []),
            notes=verification_summary,
            version="1.0"
        )

        db.add(new_outline)
        await db.commit()
        await db.refresh(new_outline)

        logger.info(f"Created outline {new_outline.id} with verification results")

        # Return outline with metadata
        return {
            "outline": {
                "id": str(new_outline.id),
                "project_id": str(new_outline.project_id),
                "title": new_outline.title,
                "description": new_outline.description,
                "structure": new_outline.structure,
                "notes": new_outline.notes,
                "version": new_outline.version,
                "created_at": new_outline.created_at.isoformat() if new_outline.created_at else None,
                "updated_at": new_outline.updated_at.isoformat() if new_outline.updated_at else None
            },
            "verification": verification,
            "metadata": metadata
        }

    except Exception as e:
        logger.error(f"Error generating outline: {type(e).__name__}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate outline with AI: {str(e)}"
        )



@router.post("/{outline_id}/generate-chapters", response_model=dict)
async def generate_chapters_from_outline(
    outline_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate chapter records from an outline structure."""
    from app.models.chapter import Chapter

    # Get the outline
    result = await db.execute(select(Outline).where(Outline.id == outline_id))
    outline = result.scalar_one_or_none()

    if not outline:
        raise HTTPException(status_code=404, detail="Outline not found")

    # Verify user owns the project
    project_result = await db.execute(select(Project).where(Project.id == outline.project_id))
    project = project_result.scalar_one_or_none()

    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    # Get the highest existing chapter order
    max_order_result = await db.execute(
        select(Chapter.order).where(Chapter.project_id == outline.project_id).order_by(Chapter.order.desc()).limit(1)
    )
    max_order = max_order_result.scalar()
    current_order = (max_order or -1) + 1

    created_chapters = []

    # Iterate through outline structure
    for act_idx, act in enumerate(outline.structure, start=1):
        if not isinstance(act, dict):
            continue

        chapters = act.get("chapters", [])
        for chapter_data in chapters:
            if not isinstance(chapter_data, dict):
                continue

            # Create chapter record
            chapter_number = chapter_data.get("number", "?")
            default_title = f"Chapter {chapter_number}"
            new_chapter = Chapter(
                project_id=outline.project_id,
                outline_id=outline.id,
                act_number=act_idx,
                outline_chapter_number=chapter_data.get("number", 0),
                title=chapter_data.get("title", default_title),
                summary=chapter_data.get("summary", ""),
                content="",  # Empty content, user will fill in
                order=current_order,
                word_count=0
            )

            db.add(new_chapter)
            created_chapters.append(new_chapter)
            current_order += 1

    await db.commit()

    # Refresh all created chapters
    for chapter in created_chapters:
        await db.refresh(chapter)

    return {
        "message": f"Successfully created {len(created_chapters)} chapters from outline",
        "chapters_created": len(created_chapters),
        "chapter_ids": [ch.id for ch in created_chapters]
    }


@router.post("/{outline_id}/generate-all-content", response_model=dict)
async def generate_all_chapter_content(
    outline_id: str,
    total_word_count: int = 40000,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Generate AI content for all empty chapters linked to this outline.

    This endpoint will:
    1. Find all chapters linked to the outline with empty content
    2. Generate content for each chapter using AI (distributed evenly across chapters)
    3. Create START snapshots for each chapter
    4. Return summary of generation results

    Args:
        outline_id: ID of the outline to generate chapters for
        total_word_count: Total target word count for all chapters (default: 40000)
    """
    from app.models.chapter import Chapter
    from app.models.chapter_snapshot import ChapterSnapshot, SnapshotType
    from app.agents.story_agent import StoryAgent

    # Get the outline
    result = await db.execute(select(Outline).where(Outline.id == outline_id))
    outline = result.scalar_one_or_none()

    if not outline:
        raise HTTPException(status_code=404, detail="Outline not found")

    # Verify user owns the project
    project_result = await db.execute(select(Project).where(Project.id == outline.project_id))
    project = project_result.scalar_one_or_none()

    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    # Get all chapters linked to this outline with empty or minimal content
    chapters_result = await db.execute(
        select(Chapter)
        .where(Chapter.outline_id == outline_id)
        .order_by(Chapter.order)
    )
    all_outline_chapters = chapters_result.scalars().all()

    # Filter for chapters that need content (empty or very short)
    empty_chapters = [ch for ch in all_outline_chapters if not ch.content or len(ch.content.strip()) < 100]

    if not empty_chapters:
        return {
            "message": "No empty chapters found for this outline",
            "chapters_processed": 0,
            "chapters_failed": 0,
            "results": []
        }

    # Calculate target word count per chapter
    words_per_chapter = total_word_count // len(empty_chapters)
    # Ensure minimum of 500 words per chapter
    words_per_chapter = max(500, words_per_chapter)

    # Get project context (characters, quests, world states) once
    characters_result = await db.execute(
        select(Character).where(Character.project_id == outline.project_id)
    )
    characters = characters_result.scalars().all()

    quests_result = await db.execute(
        select(Quest).where(Quest.project_id == outline.project_id)
    )
    quests = quests_result.scalars().all()

    world_states_result = await db.execute(
        select(WorldState).where(WorldState.project_id == outline.project_id)
    )
    world_states = world_states_result.scalars().all()

    # Initialize AI agent
    story_agent = StoryAgent()

    # Track results
    results = []
    successful = 0
    failed = 0

    # Process each empty chapter
    for chapter in empty_chapters:
        try:
            # Create START snapshot if it doesn't exist
            existing_start = await db.execute(
                select(ChapterSnapshot).where(
                    ChapterSnapshot.chapter_id == chapter.id,
                    ChapterSnapshot.snapshot_type == SnapshotType.START
                )
            )
            start_snapshot = existing_start.scalar_one_or_none()

            if not start_snapshot:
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

                start_snapshot = ChapterSnapshot(
                    chapter_id=chapter.id,
                    snapshot_type=SnapshotType.START,
                    character_states=character_states,
                    quest_states=quest_states,
                    world_state_refs=world_state_refs,
                    notes="Snapshot before AI bulk content generation"
                )
                db.add(start_snapshot)
                await db.commit()

            # Build context for this chapter
            previous_chapters = [ch for ch in all_outline_chapters if ch.order < chapter.order]
            future_chapters = [ch for ch in all_outline_chapters if ch.order > chapter.order]

            context_parts = [
                f"# Project: {project.title}",
                f"Genre: {project.genre}",
                f"Description: {project.description}",
                "",
            ]

            # Add outline structure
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
                f"Summary: {chapter.summary or 'No summary provided'}",
                "",
            ])

            # Add previous chapters for continuity (last 3)
            if previous_chapters:
                context_parts.append("# Previous Chapters (for continuity):")
                for prev_ch in previous_chapters[-3:]:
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
6. Write approximately {words_per_chapter} words
7. Include dialogue, action, and description
8. Ensure the chapter flows well and ends with a natural conclusion or cliffhanger
9. Follow the book outline structure and ensure this chapter serves its role in the overall story arc
10. Set up and foreshadow elements that will be important in upcoming chapters

# Chapter Summary to Base Content On:
{chapter.summary or 'Continue the story naturally from where the previous chapters left off.'}

Please write the chapter content now:"""

            # Generate content using AI
            result = await story_agent.ainvoke(prompt, context={})

            # Update chapter with generated content
            chapter.content = result["response"]
            chapter.word_count = len(result["response"].split())

            await db.commit()

            results.append({
                "chapter_id": chapter.id,
                "chapter_title": chapter.title,
                "status": "success",
                "word_count": chapter.word_count
            })
            successful += 1

        except Exception as e:
            results.append({
                "chapter_id": chapter.id,
                "chapter_title": chapter.title,
                "status": "failed",
                "error": str(e)
            })
            failed += 1
            # Continue processing other chapters even if one fails
            continue

    return {
        "message": f"Generated content for {successful} out of {len(empty_chapters)} chapters",
        "chapters_processed": successful,
        "chapters_failed": failed,
        "total_chapters": len(empty_chapters),
        "results": results
    }

