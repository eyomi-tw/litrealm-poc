"""Project CRUD endpoints."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db.base import get_db
from app.models.user import User
from app.models.project import Project
from app.models.chapter import Chapter
from app.schemas.project import ProjectCreate, ProjectUpdate, ProjectResponse
from app.utils.auth import get_current_active_user
from app.cache.utils import (
    get_project_cache,
    set_project_cache,
    delete_project_cache,
    invalidate_project_related_caches,
    serialize_model
)


router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    project_data: ProjectCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> Project:
    """
    Create a new project for the current user.

    Args:
        project_data: Project creation data
        current_user: Current authenticated user
        db: Database session

    Returns:
        Created project object
    """
    new_project = Project(
        owner_id=current_user.id,
        title=project_data.title,
        description=project_data.description,
        genre=project_data.genre,
        settings=project_data.settings or {}
    )

    db.add(new_project)
    await db.commit()
    await db.refresh(new_project)

    # Cache the new project
    set_project_cache(new_project.id, serialize_model(new_project))

    return new_project


@router.get("", response_model=List[ProjectResponse])
async def list_projects(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> List[Project]:
    """
    Get all projects for the current user.

    Args:
        current_user: Current authenticated user
        db: Database session

    Returns:
        List of user's projects
    """
    result = await db.execute(
        select(Project).where(Project.owner_id == current_user.id)
    )
    projects = result.scalars().all()

    return list(projects)


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> Project:
    """
    Get a specific project by ID.

    Args:
        project_id: Project ID
        current_user: Current authenticated user
        db: Database session

    Returns:
        Project object

    Raises:
        HTTPException: If project not found or user doesn't have access
    """
    # Try to get from cache first
    cached_project = get_project_cache(project_id)
    if cached_project:
        # Verify ownership
        if cached_project.get("owner_id") != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access this project"
            )
        # Convert dict to Project model
        project = Project(**cached_project)
        return project

    # Cache miss - fetch from database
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

    # Cache the result
    set_project_cache(project_id, serialize_model(project))

    return project


@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: str,
    project_data: ProjectUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> Project:
    """
    Update a project.

    Args:
        project_id: Project ID
        project_data: Project update data
        current_user: Current authenticated user
        db: Database session

    Returns:
        Updated project object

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
            detail="Not authorized to modify this project"
        )

    # Update only provided fields
    update_data = project_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(project, field, value)

    await db.commit()
    await db.refresh(project)

    # Invalidate project cache and related caches
    invalidate_project_related_caches(project_id)
    # Update cache with new data
    set_project_cache(project_id, serialize_model(project))

    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> None:
    """
    Delete a project.

    Args:
        project_id: Project ID
        current_user: Current authenticated user
        db: Database session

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
            detail="Not authorized to delete this project"
        )

    await db.delete(project)
    await db.commit()

    # Invalidate all project-related caches
    invalidate_project_related_caches(project_id)
    delete_project_cache(project_id, current_user.id)


@router.post("/{project_id}/verify", status_code=status.HTTP_200_OK)
async def verify_project(
    project_id: str,
    min_total_words: int = Query(default=40000, description="Minimum total words for the book"),
    target_total_words: Optional[int] = Query(default=None, description="Target total word count"),
    min_chapter_words: int = Query(default=500, description="Minimum words per chapter"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Verify project meets book-level requirements (40K minimum word count, etc.).

    Args:
        project_id: Project ID
        min_total_words: Minimum total words for book (default: 40,000)
        target_total_words: Optional target total word count
        min_chapter_words: Minimum words per chapter
        current_user: Current authenticated user
        db: Database session

    Returns:
        Project verification results with overall score and individual agent results

    Raises:
        HTTPException: If project not found or user doesn't have access
    """
    from app.agents.project_verification import ProjectVerificationOrchestrator

    # Verify project exists and user has access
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

    # Get all chapters for the project
    result = await db.execute(
        select(Chapter)
        .where(Chapter.project_id == project_id)
        .order_by(Chapter.order)
    )
    chapters = result.scalars().all()

    # Build project data dict
    project_data = {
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
            for ch in chapters
        ]
    }

    # Run verification
    orchestrator = ProjectVerificationOrchestrator()
    verification_results = orchestrator.verify_project(
        project_data=project_data,
        min_total_words=min_total_words,
        target_total_words=target_total_words,
        min_chapter_words=min_chapter_words
    )

    return verification_results
