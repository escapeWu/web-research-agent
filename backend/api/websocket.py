"""WebSocket endpoint for real-time communication."""

import asyncio
import json
import logging
from typing import Dict, Set
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.core.session_manager import get_session_manager, SessionStatus
from backend.agent.research_agent import get_agent_manager
from backend.models.events import SSEEvent

logger = logging.getLogger(__name__)
router = APIRouter()


class ConnectionManager:
    """Manages WebSocket connections per session."""

    def __init__(self):
        # Map: session_id -> set of WebSocket connections
        self._connections: Dict[str, Set[WebSocket]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, session_id: str, websocket: WebSocket):
        """Accept and register a WebSocket connection."""
        await websocket.accept()
        async with self._lock:
            if session_id not in self._connections:
                self._connections[session_id] = set()
            self._connections[session_id].add(websocket)
            count = len(self._connections[session_id])
        logger.info(f"[WS] Client connected for session {session_id[:8]}..., total: {count}")

    async def disconnect(self, session_id: str, websocket: WebSocket):
        """Remove a WebSocket connection."""
        async with self._lock:
            if session_id in self._connections:
                self._connections[session_id].discard(websocket)
                if not self._connections[session_id]:
                    del self._connections[session_id]
        logger.info(f"[WS] Client disconnected from session {session_id[:8]}...")

    async def send_event(self, session_id: str, event: SSEEvent):
        """Send an event to all connections for a session."""
        event.session_id = session_id

        async with self._lock:
            connections = list(self._connections.get(session_id, set()))

        if not connections:
            logger.warning(f"[WS] No connections for session {session_id[:8]}..., event: {event.event_type}")
            return

        logger.info(f"[WS] Sending {event.event_type} to {len(connections)} client(s) for session {session_id[:8]}...")

        message = event.model_dump()
        for websocket in connections:
            try:
                await websocket.send_json(message)
            except Exception as e:
                logger.error(f"[WS] Error sending to client: {e}")

    async def broadcast(self, event: SSEEvent):
        """Send an event to all connected clients."""
        async with self._lock:
            all_connections = [
                (sid, ws)
                for sid, connections in self._connections.items()
                for ws in connections
            ]

        for session_id, websocket in all_connections:
            event_copy = event.model_copy()
            event_copy.session_id = session_id
            try:
                await websocket.send_json(event_copy.model_dump())
            except Exception as e:
                logger.error(f"[WS] Error broadcasting: {e}")

    def get_connection_count(self, session_id: str) -> int:
        """Get number of connections for a session."""
        return len(self._connections.get(session_id, set()))


# Global connection manager
_connection_manager: ConnectionManager | None = None


def get_connection_manager() -> ConnectionManager:
    """Get the global connection manager instance."""
    global _connection_manager
    if _connection_manager is None:
        _connection_manager = ConnectionManager()
    return _connection_manager


@router.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    """
    WebSocket endpoint for real-time communication.

    Connect to receive events and send messages for a session.
    """
    manager = get_connection_manager()
    session_manager = get_session_manager()
    agent_manager = get_agent_manager()

    await manager.connect(session_id, websocket)

    try:
        while True:
            # Receive message from client
            data = await websocket.receive_json()
            message_type = data.get("type", "message")

            if message_type == "message":
                # User sent a chat message
                user_message = data.get("message", "")
                if not user_message:
                    continue

                logger.info(f"[WS] Received message for session {session_id[:8]}...: {user_message[:50]}...")

                # Create or get session
                session = await session_manager.get_session(session_id)
                if not session:
                    session = await session_manager.create_session(session_id)

                # Process message in background
                async def process_task():
                    await agent_manager.process_message(session_id, user_message)

                task = asyncio.create_task(process_task())
                session_manager.register_task(session_id, task)

                # Send acknowledgment
                await websocket.send_json({
                    "event_type": "message_received",
                    "session_id": session_id,
                    "status": "processing"
                })

            elif message_type == "ping":
                # Keepalive ping
                await websocket.send_json({"event_type": "pong"})

            elif message_type == "cancel":
                # Cancel current task
                await session_manager.cancel_task(session_id)
                await session_manager.update_status(session_id, SessionStatus.ERROR, "Cancelled by user")
                await websocket.send_json({
                    "event_type": "cancelled",
                    "session_id": session_id
                })

    except WebSocketDisconnect:
        logger.info(f"[WS] Client disconnected from session {session_id[:8]}...")
    except Exception as e:
        logger.error(f"[WS] Error in WebSocket connection: {e}")
    finally:
        await manager.disconnect(session_id, websocket)
