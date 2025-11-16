"""WebSocket event handlers for real-time collaboration."""

import socketio
from typing import Dict, Any
import logging
from jose import jwt, JWTError

from app.websocket.manager import connection_manager
from app.config import settings

logger = logging.getLogger(__name__)

# Get the Socket.IO server instance
sio = connection_manager.sio


def verify_token(token: str) -> Dict[str, Any]:
    """
    Verify JWT token and extract user info.

    Args:
        token: JWT token string

    Returns:
        User info dict with user_id

    Raises:
        ValueError: If token is invalid
    """
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            raise ValueError("Invalid token: no user ID")
        return {"user_id": user_id}
    except JWTError as e:
        raise ValueError(f"Invalid token: {str(e)}")


@sio.event
async def connect(sid, environ, auth):
    """Handle client connection."""
    logger.info(f"Client connecting: {sid}")

    # Extract token from auth
    if not auth or "token" not in auth:
        await sio.disconnect(sid)
        logger.warning(f"Connection rejected for {sid}: No token provided")
        return False

    try:
        # Verify token
        user_info = verify_token(auth["token"])
        logger.info(f"Client {sid} authenticated as user {user_info['user_id']}")
        return True
    except ValueError as e:
        await sio.disconnect(sid)
        logger.warning(f"Connection rejected for {sid}: {str(e)}")
        return False


@sio.event
async def disconnect(sid):
    """Handle client disconnection."""
    logger.info(f"Client disconnecting: {sid}")
    await connection_manager.disconnect_user(sid)


@sio.event
async def join_project(sid, data):
    """
    Handle user joining a project room.

    Args:
        sid: Socket.IO session ID
        data: Dict with project_id, user_id, username
    """
    try:
        project_id = data.get("project_id")
        user_id = data.get("user_id")
        username = data.get("username", "Anonymous")

        if not project_id or not user_id:
            await sio.emit('error', {"message": "Missing project_id or user_id"}, to=sid)
            return

        await connection_manager.connect_user(sid, user_id, project_id, username)

        await sio.emit(
            'joined_project',
            {
                "project_id": project_id,
                "users": connection_manager.get_project_users(project_id)
            },
            to=sid
        )

        logger.info(f"User {username} joined project {project_id}")

    except Exception as e:
        logger.error(f"Error in join_project: {str(e)}")
        await sio.emit('error', {"message": str(e)}, to=sid)


@sio.event
async def leave_project(sid, data):
    """
    Handle user leaving a project room.

    Args:
        sid: Socket.IO session ID
        data: Dict with project_id
    """
    try:
        await connection_manager.disconnect_user(sid)
        await sio.emit('left_project', {"success": True}, to=sid)
    except Exception as e:
        logger.error(f"Error in leave_project: {str(e)}")
        await sio.emit('error', {"message": str(e)}, to=sid)


@sio.event
async def typing_start(sid, data):
    """
    Handle typing indicator start.

    Args:
        sid: Socket.IO session ID
        data: Dict with typing_in (e.g., "chapter:123")
    """
    try:
        typing_in = data.get("typing_in", "")
        await connection_manager.set_typing_indicator(sid, typing_in, True)
    except Exception as e:
        logger.error(f"Error in typing_start: {str(e)}")


@sio.event
async def typing_stop(sid, data):
    """
    Handle typing indicator stop.

    Args:
        sid: Socket.IO session ID
        data: Dict with typing_in
    """
    try:
        typing_in = data.get("typing_in", "")
        await connection_manager.set_typing_indicator(sid, typing_in, False)
    except Exception as e:
        logger.error(f"Error in typing_stop: {str(e)}")


@sio.event
async def chapter_update(sid, data):
    """
    Handle chapter content update.

    Args:
        sid: Socket.IO session ID
        data: Dict with chapter_id, content, user_id, username
    """
    try:
        if sid not in connection_manager.connections:
            return

        conn_info = connection_manager.connections[sid]
        project_id = conn_info["project_id"]

        # Broadcast update to all users in the project except sender
        await connection_manager.broadcast_to_project(
            project_id,
            'chapter_updated',
            {
                "chapter_id": data.get("chapter_id"),
                "content": data.get("content"),
                "user_id": conn_info["user_id"],
                "username": conn_info["username"],
                "timestamp": data.get("timestamp")
            },
            skip_sid=sid
        )

        logger.info(f"Chapter {data.get('chapter_id')} updated by {conn_info['username']}")

    except Exception as e:
        logger.error(f"Error in chapter_update: {str(e)}")
        await sio.emit('error', {"message": str(e)}, to=sid)


@sio.event
async def character_update(sid, data):
    """
    Handle character update.

    Args:
        sid: Socket.IO session ID
        data: Dict with character_id, updates
    """
    try:
        if sid not in connection_manager.connections:
            return

        conn_info = connection_manager.connections[sid]
        project_id = conn_info["project_id"]

        # Broadcast update to all users in the project except sender
        await connection_manager.broadcast_to_project(
            project_id,
            'character_updated',
            {
                "character_id": data.get("character_id"),
                "updates": data.get("updates"),
                "user_id": conn_info["user_id"],
                "username": conn_info["username"],
                "timestamp": data.get("timestamp")
            },
            skip_sid=sid
        )

        logger.info(f"Character {data.get('character_id')} updated by {conn_info['username']}")

    except Exception as e:
        logger.error(f"Error in character_update: {str(e)}")
        await sio.emit('error', {"message": str(e)}, to=sid)


@sio.event
async def cursor_position(sid, data):
    """
    Handle cursor position update for collaborative editing.

    Args:
        sid: Socket.IO session ID
        data: Dict with chapter_id, position, selection
    """
    try:
        if sid not in connection_manager.connections:
            return

        conn_info = connection_manager.connections[sid]
        project_id = conn_info["project_id"]

        # Broadcast cursor position to all users in the project except sender
        await connection_manager.broadcast_to_project(
            project_id,
            'cursor_moved',
            {
                "chapter_id": data.get("chapter_id"),
                "position": data.get("position"),
                "selection": data.get("selection"),
                "user_id": conn_info["user_id"],
                "username": conn_info["username"]
            },
            skip_sid=sid
        )

    except Exception as e:
        logger.error(f"Error in cursor_position: {str(e)}")
