"""Async event bus for SSE event publishing."""

import asyncio
import logging
from typing import Dict, Set, AsyncGenerator, Optional
from contextlib import asynccontextmanager

from backend.models.events import SSEEvent

logger = logging.getLogger(__name__)


class EventBus:
    """
    Async event bus for publishing SSE events to multiple subscribers.

    Each session can have multiple subscribers (e.g., multiple browser tabs).
    Events are published to all subscribers of a session.
    """

    def __init__(self):
        # Map: session_id -> set of asyncio.Queue
        self._subscribers: Dict[str, Set[asyncio.Queue]] = {}
        self._lock = asyncio.Lock()

    async def subscribe(self, session_id: str) -> asyncio.Queue:
        """
        Subscribe to events for a session.

        Returns an asyncio.Queue that will receive SSEEvent objects.
        """
        async with self._lock:
            if session_id not in self._subscribers:
                self._subscribers[session_id] = set()

            queue: asyncio.Queue = asyncio.Queue()
            self._subscribers[session_id].add(queue)
            logger.info(f"[SSE] New subscriber for session {session_id[:8]}..., total: {len(self._subscribers[session_id])}")
            return queue

    async def unsubscribe(self, session_id: str, queue: asyncio.Queue):
        """Unsubscribe from session events."""
        async with self._lock:
            if session_id in self._subscribers:
                self._subscribers[session_id].discard(queue)
                if not self._subscribers[session_id]:
                    del self._subscribers[session_id]
                logger.debug(f"Subscriber removed from session {session_id}")

    async def publish(self, session_id: str, event: SSEEvent):
        """Publish an event to all subscribers of a session."""
        event.session_id = session_id

        async with self._lock:
            subscribers = self._subscribers.get(session_id, set()).copy()

        logger.info(f"Publishing {event.event_type} to {len(subscribers)} subscribers for session {session_id[:8]}...")

        for queue in subscribers:
            try:
                await queue.put(event)
            except Exception as e:
                logger.error(f"Error publishing to subscriber: {e}")

    async def publish_to_all(self, event: SSEEvent):
        """Publish an event to all active sessions."""
        async with self._lock:
            all_subscribers = [
                (sid, q)
                for sid, queues in self._subscribers.items()
                for q in queues
            ]

        for session_id, queue in all_subscribers:
            event_copy = event.model_copy()
            event_copy.session_id = session_id
            try:
                await queue.put(event_copy)
            except Exception as e:
                logger.error(f"Error publishing to subscriber: {e}")

    @asynccontextmanager
    async def subscription(self, session_id: str):
        """Context manager for subscribing to events."""
        queue = await self.subscribe(session_id)
        try:
            yield queue
        finally:
            await self.unsubscribe(session_id, queue)

    async def event_generator(self, session_id: str) -> AsyncGenerator[str, None]:
        """
        Async generator that yields SSE-formatted strings for a session.

        Use this directly in SSE endpoints.
        """
        async with self.subscription(session_id) as queue:
            while True:
                try:
                    event: SSEEvent = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield event.to_sse()

                    # Check for terminal events
                    if event.event_type in ("message_complete", "error"):
                        break
                except asyncio.TimeoutError:
                    # Send keepalive
                    yield ": keepalive\n\n"
                except asyncio.CancelledError:
                    break


# Global singleton
_event_bus: Optional[EventBus] = None


def get_event_bus() -> EventBus:
    """Get the global event bus instance."""
    global _event_bus
    if _event_bus is None:
        _event_bus = EventBus()
    return _event_bus
