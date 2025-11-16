"""WorldState CRUD endpoints."""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.base import get_db
from app.models.user import User
from app.models.project import Project
from app.models.world_state import WorldState
from app.schemas.world_state import WorldStateCreate, WorldStateUpdate, WorldStateResponse
from app.utils.auth import get_current_active_user


router = APIRouter(prefix="/world-states", tags=["world-states"])


async def verify_project_access(
    project_id: str,
    current_user: User,
    db: AsyncSession
) -> Project:
    """Verify that the current user has access to the project."""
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


@router.post("", response_model=WorldStateResponse, status_code=status.HTTP_201_CREATED)
async def create_world_state(
    world_state_data: WorldStateCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> WorldState:
    """Create a new world state in a project."""
    # Verify project access
    await verify_project_access(world_state_data.project_id, current_user, db)

    new_world_state = WorldState(
        project_id=world_state_data.project_id,
        name=world_state_data.name,
        description=world_state_data.description,
        state_data=world_state_data.state_data or {},
        rules=world_state_data.rules or {},
        locations=world_state_data.locations or [],
        factions=world_state_data.factions or [],
        timeline=world_state_data.timeline or []
    )

    db.add(new_world_state)
    await db.commit()
    await db.refresh(new_world_state)

    return new_world_state


@router.get("/project/{project_id}", response_model=List[WorldStateResponse])
async def list_world_states_by_project(
    project_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> List[WorldState]:
    """Get all world states for a specific project."""
    # Verify project access
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(WorldState).where(WorldState.project_id == project_id)
    )
    world_states = result.scalars().all()

    return list(world_states)


@router.get("/{world_state_id}", response_model=WorldStateResponse)
async def get_world_state(
    world_state_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> WorldState:
    """Get a specific world state by ID."""
    result = await db.execute(
        select(WorldState).where(WorldState.id == world_state_id)
    )
    world_state = result.scalar_one_or_none()

    if not world_state:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="World state not found"
        )

    # Verify project access
    await verify_project_access(world_state.project_id, current_user, db)

    return world_state


@router.put("/{world_state_id}", response_model=WorldStateResponse)
async def update_world_state(
    world_state_id: str,
    world_state_data: WorldStateUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> WorldState:
    """Update a world state."""
    result = await db.execute(
        select(WorldState).where(WorldState.id == world_state_id)
    )
    world_state = result.scalar_one_or_none()

    if not world_state:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="World state not found"
        )

    # Verify project access
    await verify_project_access(world_state.project_id, current_user, db)

    # Update only provided fields
    update_data = world_state_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(world_state, field, value)

    await db.commit()
    await db.refresh(world_state)

    return world_state


@router.delete("/{world_state_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_world_state(
    world_state_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> None:
    """Delete a world state."""
    result = await db.execute(
        select(WorldState).where(WorldState.id == world_state_id)
    )
    world_state = result.scalar_one_or_none()

    if not world_state:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="World state not found"
        )

    # Verify project access
    await verify_project_access(world_state.project_id, current_user, db)

    await db.delete(world_state)
    await db.commit()
