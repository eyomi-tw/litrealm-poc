"""Chapter CRUD endpoints."""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.base import get_db
from app.models.user import User
from app.models.project import Project
from app.models.chapter import Chapter
from app.schemas.chapter import ChapterCreate, ChapterUpdate, ChapterResponse
from app.utils.auth import get_current_active_user
from app.cache.utils import (
    get_chapter_cache,
    set_chapter_cache,
    delete_chapter_cache,
    serialize_model
)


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
