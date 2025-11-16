"""WebSocket connection manager for real-time collaboration."""

import socketio
from typing import Dict, Set, Optional
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections and rooms for real-time collaboration."""

    def __init__(self):
        """Initialize the connection manager."""
        # Socket.IO server
        self.sio = socketio.AsyncServer(
            async_mode='asgi',
            cors_allowed_origins='*',
            logger=True,
            engineio_logger=True
        )

        # Track active connections
        # Format: {sid: {user_id, project_id, username, connected_at}}
        self.connections: Dict[str, Dict] = {}

        # Track users in projects (rooms)
        # Format: {project_id: {user_id: {sid, username, last_active}}}
        self.project_users: Dict[str, Dict[str, Dict]] = {}

        # Track typing indicators
        # Format: {project_id: {user_id: {typing_in, started_at}}}
        self.typing_indicators: Dict[str, Dict[str, Dict]] = {}

    def get_project_room(self, project_id: str) -> str:
        """Get the room name for a project."""
        return f"project:{project_id}"

    def get_chapter_room(self, chapter_id: str) -> str:
        """Get the room name for a chapter."""
        return f"chapter:{chapter_id}"

    async def connect_user(
        self,
        sid: str,
        user_id: str,
        project_id: str,
        username: str
    ) -> None:
        """
        Connect a user to a project room.

        Args:
            sid: Socket.IO session ID
            user_id: User's ID
            project_id: Project ID to join
            username: User's display name
        """
        # Store connection info
        self.connections[sid] = {
            "user_id": user_id,
            "project_id": project_id,
            "username": username,
            "connected_at": datetime.utcnow().isoformat()
        }

        # Add user to project room
        if project_id not in self.project_users:
            self.project_users[project_id] = {}

        self.project_users[project_id][user_id] = {
            "sid": sid,
            "username": username,
            "last_active": datetime.utcnow().isoformat()
        }

        # Join the project room
        room = self.get_project_room(project_id)
        await self.sio.enter_room(sid, room)

        logger.info(f"User {username} ({user_id}) connected to project {project_id}")

        # Notify other users in the room
        await self.sio.emit(
            'user_joined',
            {
                "user_id": user_id,
                "username": username,
                "timestamp": datetime.utcnow().isoformat()
            },
            room=room,
            skip_sid=sid
        )

        # Send current users list to the newly connected user
        users_in_project = [
            {"user_id": uid, "username": data["username"]}
            for uid, data in self.project_users.get(project_id, {}).items()
        ]
        await self.sio.emit(
            'users_list',
            {"users": users_in_project},
            to=sid
        )

    async def disconnect_user(self, sid: str) -> None:
        """
        Disconnect a user and clean up their data.

        Args:
            sid: Socket.IO session ID
        """
        if sid not in self.connections:
            return

        conn_info = self.connections[sid]
        user_id = conn_info["user_id"]
        project_id = conn_info["project_id"]
        username = conn_info["username"]

        # Remove from project users
        if project_id in self.project_users:
            if user_id in self.project_users[project_id]:
                del self.project_users[project_id][user_id]

            # Clean up empty project
            if not self.project_users[project_id]:
                del self.project_users[project_id]

        # Remove from typing indicators
        if project_id in self.typing_indicators:
            if user_id in self.typing_indicators[project_id]:
                del self.typing_indicators[project_id][user_id]

        # Remove connection
        del self.connections[sid]

        logger.info(f"User {username} ({user_id}) disconnected from project {project_id}")

        # Notify other users
        room = self.get_project_room(project_id)
        await self.sio.emit(
            'user_left',
            {
                "user_id": user_id,
                "username": username,
                "timestamp": datetime.utcnow().isoformat()
            },
            room=room
        )

    async def broadcast_to_project(
        self,
        project_id: str,
        event: str,
        data: dict,
        skip_sid: Optional[str] = None
    ) -> None:
        """
        Broadcast an event to all users in a project.

        Args:
            project_id: Project ID
            event: Event name
            data: Event data
            skip_sid: Optional SID to skip (usually the sender)
        """
        room = self.get_project_room(project_id)
        await self.sio.emit(event, data, room=room, skip_sid=skip_sid)

    async def set_typing_indicator(
        self,
        sid: str,
        typing_in: str,
        is_typing: bool
    ) -> None:
        """
        Set typing indicator for a user.

        Args:
            sid: Socket.IO session ID
            typing_in: What the user is typing in (e.g., "chapter:123")
            is_typing: Whether the user is typing
        """
        if sid not in self.connections:
            return

        conn_info = self.connections[sid]
        user_id = conn_info["user_id"]
        project_id = conn_info["project_id"]
        username = conn_info["username"]

        if project_id not in self.typing_indicators:
            self.typing_indicators[project_id] = {}

        if is_typing:
            self.typing_indicators[project_id][user_id] = {
                "typing_in": typing_in,
                "started_at": datetime.utcnow().isoformat(),
                "username": username
            }
        else:
            if user_id in self.typing_indicators[project_id]:
                del self.typing_indicators[project_id][user_id]

        # Broadcast typing indicator
        await self.broadcast_to_project(
            project_id,
            'typing_indicator',
            {
                "user_id": user_id,
                "username": username,
                "typing_in": typing_in,
                "is_typing": is_typing,
                "timestamp": datetime.utcnow().isoformat()
            },
            skip_sid=sid
        )

    def get_project_users(self, project_id: str) -> list:
        """
        Get list of users currently in a project.

        Args:
            project_id: Project ID

        Returns:
            List of user dictionaries
        """
        return [
            {"user_id": uid, "username": data["username"], "last_active": data["last_active"]}
            for uid, data in self.project_users.get(project_id, {}).items()
        ]


# Global connection manager instance
connection_manager = ConnectionManager()
