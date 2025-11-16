"""Redis client for caching."""

import json
import logging
from typing import Optional, Any
from redis import Redis
from redis.exceptions import RedisError

from app.config import settings

logger = logging.getLogger(__name__)


class RedisClient:
    """Redis client wrapper for caching operations."""

    def __init__(self):
        """Initialize Redis client."""
        self.client: Optional[Redis] = None
        self._connect()

    def _connect(self):
        """Connect to Redis."""
        try:
            self.client = Redis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5
            )
            # Test connection
            self.client.ping()
            logger.info("Successfully connected to Redis")
        except RedisError as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self.client = None

    def get(self, key: str) -> Optional[Any]:
        """
        Get value from cache.

        Args:
            key: Cache key

        Returns:
            Cached value or None if not found
        """
        if not self.client:
            return None

        try:
            value = self.client.get(key)
            if value:
                return json.loads(value)
            return None
        except RedisError as e:
            logger.error(f"Redis GET error for key {key}: {e}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error for key {key}: {e}")
            return None

    def set(
        self,
        key: str,
        value: Any,
        expire: int = 300
    ) -> bool:
        """
        Set value in cache.

        Args:
            key: Cache key
            value: Value to cache (will be JSON serialized)
            expire: Expiration time in seconds (default: 300 = 5 minutes)

        Returns:
            True if successful, False otherwise
        """
        if not self.client:
            return False

        try:
            serialized = json.dumps(value)
            self.client.setex(key, expire, serialized)
            return True
        except RedisError as e:
            logger.error(f"Redis SET error for key {key}: {e}")
            return False
        except (TypeError, ValueError) as e:
            logger.error(f"JSON serialize error for key {key}: {e}")
            return False

    def delete(self, *keys: str) -> bool:
        """
        Delete keys from cache.

        Args:
            *keys: Cache keys to delete

        Returns:
            True if successful, False otherwise
        """
        if not self.client or not keys:
            return False

        try:
            self.client.delete(*keys)
            return True
        except RedisError as e:
            logger.error(f"Redis DELETE error for keys {keys}: {e}")
            return False

    def delete_pattern(self, pattern: str) -> bool:
        """
        Delete all keys matching a pattern.

        Args:
            pattern: Pattern to match (e.g., "project:*")

        Returns:
            True if successful, False otherwise
        """
        if not self.client:
            return False

        try:
            keys = self.client.keys(pattern)
            if keys:
                self.client.delete(*keys)
            return True
        except RedisError as e:
            logger.error(f"Redis DELETE_PATTERN error for pattern {pattern}: {e}")
            return False

    def exists(self, key: str) -> bool:
        """
        Check if key exists in cache.

        Args:
            key: Cache key

        Returns:
            True if key exists, False otherwise
        """
        if not self.client:
            return False

        try:
            return bool(self.client.exists(key))
        except RedisError as e:
            logger.error(f"Redis EXISTS error for key {key}: {e}")
            return False

    def flush_all(self) -> bool:
        """
        Flush all keys from cache (use with caution).

        Returns:
            True if successful, False otherwise
        """
        if not self.client:
            return False

        try:
            self.client.flushall()
            logger.warning("Flushed all keys from Redis")
            return True
        except RedisError as e:
            logger.error(f"Redis FLUSHALL error: {e}")
            return False

    def close(self):
        """Close Redis connection."""
        if self.client:
            self.client.close()
            logger.info("Redis connection closed")


# Global Redis client instance
redis_client = RedisClient()
