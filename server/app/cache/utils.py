"""Caching utility functions."""

from typing import Optional, Any, Dict
from datetime import datetime

from app.cache.redis_client import redis_client


class CacheKeys:
    """Cache key templates."""

    # Project cache keys
    PROJECT = "project:{project_id}"
    PROJECT_LIST = "project:list:user:{user_id}"

    # Chapter cache keys
    CHAPTER = "chapter:{chapter_id}"
    CHAPTER_LIST = "chapter:list:project:{project_id}"

    # Character cache keys
    CHARACTER = "character:{character_id}"
    CHARACTER_LIST = "character:list:project:{project_id}"

    # Quest cache keys
    QUEST = "quest:{quest_id}"
    QUEST_LIST = "quest:list:project:{project_id}"

    # WorldState cache keys
    WORLD_STATE = "world_state:{world_state_id}"
    WORLD_STATE_LIST = "world_state:list:project:{project_id}"


# Default cache TTL (time to live) in seconds
DEFAULT_TTL = 300  # 5 minutes
LIST_TTL = 60      # 1 minute for lists (more volatile)


def serialize_model(model: Any) -> Dict:
    """
    Serialize SQLAlchemy model to dict for caching.

    Args:
        model: SQLAlchemy model instance

    Returns:
        Dictionary representation
    """
    if hasattr(model, "__dict__"):
        data = {}
        for key, value in model.__dict__.items():
            if key.startswith("_"):
                continue
            if isinstance(value, datetime):
                data[key] = value.isoformat()
            else:
                data[key] = value
        return data
    return {}


def get_project_cache(project_id: str) -> Optional[Dict]:
    """Get project from cache."""
    key = CacheKeys.PROJECT.format(project_id=project_id)
    return redis_client.get(key)


def set_project_cache(project_id: str, project_data: Dict) -> bool:
    """Set project in cache."""
    key = CacheKeys.PROJECT.format(project_id=project_id)
    return redis_client.set(key, project_data, expire=DEFAULT_TTL)


def delete_project_cache(project_id: str, user_id: str) -> bool:
    """Delete project from cache."""
    project_key = CacheKeys.PROJECT.format(project_id=project_id)
    list_key = CacheKeys.PROJECT_LIST.format(user_id=user_id)
    return redis_client.delete(project_key, list_key)


def get_chapter_cache(chapter_id: str) -> Optional[Dict]:
    """Get chapter from cache."""
    key = CacheKeys.CHAPTER.format(chapter_id=chapter_id)
    return redis_client.get(key)


def set_chapter_cache(chapter_id: str, chapter_data: Dict) -> bool:
    """Set chapter in cache."""
    key = CacheKeys.CHAPTER.format(chapter_id=chapter_id)
    return redis_client.set(key, chapter_data, expire=DEFAULT_TTL)


def delete_chapter_cache(chapter_id: str, project_id: str) -> bool:
    """Delete chapter from cache."""
    chapter_key = CacheKeys.CHAPTER.format(chapter_id=chapter_id)
    list_key = CacheKeys.CHAPTER_LIST.format(project_id=project_id)
    return redis_client.delete(chapter_key, list_key)


def get_character_cache(character_id: str) -> Optional[Dict]:
    """Get character from cache."""
    key = CacheKeys.CHARACTER.format(character_id=character_id)
    return redis_client.get(key)


def set_character_cache(character_id: str, character_data: Dict) -> bool:
    """Set character in cache."""
    key = CacheKeys.CHARACTER.format(character_id=character_id)
    return redis_client.set(key, character_data, expire=DEFAULT_TTL)


def delete_character_cache(character_id: str, project_id: str) -> bool:
    """Delete character from cache."""
    character_key = CacheKeys.CHARACTER.format(character_id=character_id)
    list_key = CacheKeys.CHARACTER_LIST.format(project_id=project_id)
    return redis_client.delete(character_key, list_key)


def invalidate_project_related_caches(project_id: str) -> bool:
    """
    Invalidate all caches related to a project.

    Called when project is updated or deleted.
    """
    patterns = [
        f"project:{project_id}",
        f"chapter:list:project:{project_id}",
        f"character:list:project:{project_id}",
        f"quest:list:project:{project_id}",
        f"world_state:list:project:{project_id}"
    ]

    for pattern in patterns:
        redis_client.delete(pattern)

    return True
