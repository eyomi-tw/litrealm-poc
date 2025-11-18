"""Quest CRUD endpoints."""

from typing import List
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.base import get_db
from app.models.user import User
from app.models.project import Project
from app.models.quest import Quest, QuestStatus
from app.schemas.quest import QuestCreate, QuestUpdate, QuestResponse, QuestStatusEnum
from app.utils.auth import get_current_active_user


router = APIRouter(prefix="/quests", tags=["quests"])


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


@router.post("", response_model=QuestResponse, status_code=status.HTTP_201_CREATED)
async def create_quest(
    quest_data: QuestCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> Quest:
    """Create a new quest in a project."""
    try:
        print(f"[DEBUG] Creating quest with data: {quest_data.model_dump()}")

        # Verify project access
        await verify_project_access(quest_data.project_id, current_user, db)
        print(f"[DEBUG] Project access verified for project_id: {quest_data.project_id}")

        # Convert Pydantic enum to SQLAlchemy enum
        status_value = QuestStatus(quest_data.status.value if hasattr(quest_data.status, 'value') else quest_data.status)
        print(f"[DEBUG] Status converted: {status_value}")

        new_quest = Quest(
            project_id=quest_data.project_id,
            title=quest_data.title,
            description=quest_data.description,
            objectives=quest_data.objectives or [],
            status=status_value,
            rewards=quest_data.rewards or {},
            prerequisites=quest_data.prerequisites or []
        )

        print(f"[DEBUG] Quest object created, adding to db...")
        db.add(new_quest)
        await db.commit()
        await db.refresh(new_quest)

        print(f"[DEBUG] Quest created successfully with id: {new_quest.id}")
        return new_quest
    except Exception as e:
        print(f"[ERROR] Failed to create quest: {type(e).__name__}: {str(e)}")
        import traceback
        print(f"[ERROR] Traceback: {traceback.format_exc()}")
        raise


@router.get("/project/{project_id}", response_model=List[QuestResponse])
async def list_quests_by_project(
    project_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> List[Quest]:
    """Get all quests for a specific project."""
    # Verify project access
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(Quest).where(Quest.project_id == project_id)
    )
    quests = result.scalars().all()

    return list(quests)


@router.get("/{quest_id}", response_model=QuestResponse)
async def get_quest(
    quest_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> Quest:
    """Get a specific quest by ID."""
    result = await db.execute(
        select(Quest).where(Quest.id == quest_id)
    )
    quest = result.scalar_one_or_none()

    if not quest:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quest not found"
        )

    # Verify project access
    await verify_project_access(quest.project_id, current_user, db)

    return quest


@router.put("/{quest_id}", response_model=QuestResponse)
async def update_quest(
    quest_id: str,
    quest_data: QuestUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> Quest:
    """Update a quest."""
    result = await db.execute(
        select(Quest).where(Quest.id == quest_id)
    )
    quest = result.scalar_one_or_none()

    if not quest:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quest not found"
        )

    # Verify project access
    await verify_project_access(quest.project_id, current_user, db)

    # Update only provided fields
    update_data = quest_data.model_dump(exclude_unset=True)

    # Handle status update and completed_at
    if "status" in update_data:
        status_enum = update_data["status"]
        status_value = QuestStatus(status_enum.value if hasattr(status_enum, 'value') else status_enum)
        setattr(quest, "status", status_value)

        # Set completed_at if status is completed
        if status_value == QuestStatus.COMPLETED and not quest.completed_at:
            quest.completed_at = datetime.now(timezone.utc)

        # Remove from update_data since we already handled it
        del update_data["status"]

    # Update remaining fields
    for field, value in update_data.items():
        setattr(quest, field, value)

    await db.commit()
    await db.refresh(quest)

    return quest


@router.delete("/{quest_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_quest(
    quest_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> None:
    """Delete a quest."""
    result = await db.execute(
        select(Quest).where(Quest.id == quest_id)
    )
    quest = result.scalar_one_or_none()

    if not quest:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quest not found"
        )

    # Verify project access
    await verify_project_access(quest.project_id, current_user, db)

    await db.delete(quest)
    await db.commit()
