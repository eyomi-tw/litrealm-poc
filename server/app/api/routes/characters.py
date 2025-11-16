"""Character CRUD endpoints."""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.base import get_db
from app.models.user import User
from app.models.project import Project
from app.models.character import Character
from app.schemas.character import CharacterCreate, CharacterUpdate, CharacterResponse
from app.utils.auth import get_current_active_user
from app.cache.utils import (
    get_character_cache,
    set_character_cache,
    delete_character_cache,
    serialize_model
)


router = APIRouter(prefix="/characters", tags=["characters"])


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


@router.post("", response_model=CharacterResponse, status_code=status.HTTP_201_CREATED)
async def create_character(
    character_data: CharacterCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> Character:
    """
    Create a new character in a project.

    Args:
        character_data: Character creation data
        current_user: Current authenticated user
        db: Database session

    Returns:
        Created character object
    """
    # Verify project access
    await verify_project_access(character_data.project_id, current_user, db)

    new_character = Character(
        project_id=character_data.project_id,
        name=character_data.name,
        description=character_data.description,
        level=character_data.level,
        class_name=character_data.class_name,
        stats=character_data.stats or {},
        skills=character_data.skills or [],
        inventory=character_data.inventory or [],
        personality_traits=character_data.personality_traits
    )

    db.add(new_character)
    await db.commit()
    await db.refresh(new_character)

    # Cache the new character
    set_character_cache(new_character.id, serialize_model(new_character))

    return new_character


@router.get("/project/{project_id}", response_model=List[CharacterResponse])
async def list_characters_by_project(
    project_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> List[Character]:
    """
    Get all characters for a specific project.

    Args:
        project_id: Project ID
        current_user: Current authenticated user
        db: Database session

    Returns:
        List of characters in the project
    """
    # Verify project access
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(Character).where(Character.project_id == project_id)
    )
    characters = result.scalars().all()

    return list(characters)


@router.get("/{character_id}", response_model=CharacterResponse)
async def get_character(
    character_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> Character:
    """
    Get a specific character by ID.

    Args:
        character_id: Character ID
        current_user: Current authenticated user
        db: Database session

    Returns:
        Character object

    Raises:
        HTTPException: If character not found or user doesn't have access
    """
    # Try to get from cache first
    cached_character = get_character_cache(character_id)
    if cached_character:
        character = Character(**cached_character)
        # Verify project access
        await verify_project_access(character.project_id, current_user, db)
        return character

    # Cache miss - fetch from database
    result = await db.execute(
        select(Character).where(Character.id == character_id)
    )
    character = result.scalar_one_or_none()

    if not character:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Character not found"
        )

    # Verify project access
    await verify_project_access(character.project_id, current_user, db)

    # Cache the result
    set_character_cache(character_id, serialize_model(character))

    return character


@router.put("/{character_id}", response_model=CharacterResponse)
async def update_character(
    character_id: str,
    character_data: CharacterUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> Character:
    """
    Update a character.

    Args:
        character_id: Character ID
        character_data: Character update data
        current_user: Current authenticated user
        db: Database session

    Returns:
        Updated character object

    Raises:
        HTTPException: If character not found or user doesn't have access
    """
    result = await db.execute(
        select(Character).where(Character.id == character_id)
    )
    character = result.scalar_one_or_none()

    if not character:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Character not found"
        )

    # Verify project access
    await verify_project_access(character.project_id, current_user, db)

    # Update only provided fields
    update_data = character_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(character, field, value)

    await db.commit()
    await db.refresh(character)

    # Update cache
    set_character_cache(character_id, serialize_model(character))

    return character


@router.delete("/{character_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_character(
    character_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> None:
    """
    Delete a character.

    Args:
        character_id: Character ID
        current_user: Current authenticated user
        db: Database session

    Raises:
        HTTPException: If character not found or user doesn't have access
    """
    result = await db.execute(
        select(Character).where(Character.id == character_id)
    )
    character = result.scalar_one_or_none()

    if not character:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Character not found"
        )

    # Verify project access
    await verify_project_access(character.project_id, current_user, db)

    # Store project_id for cache invalidation
    project_id = character.project_id

    await db.delete(character)
    await db.commit()

    # Invalidate cache
    delete_character_cache(character_id, project_id)
