"""Chat API routes."""

import asyncio
import logging
from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse

from backend.models.schemas import ChatRequest, ChatResponse
from backend.core.event_bus import get_event_bus
from backend.core.session_manager import get_session_manager, SessionStatus
from backend.agent.research_agent import get_agent_manager

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/send", response_model=ChatResponse)
async def send_message(request: ChatRequest, background_tasks: BackgroundTasks):
    """
    Send a message to the research agent.

    Creates a new session (or continues existing) and starts processing.
    Returns a session_id for SSE streaming.
    """
    session_manager = get_session_manager()
    agent_manager = get_agent_manager()

    # Create or get session
    if request.session_id:
        session = await session_manager.get_session(request.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        session_id = request.session_id
    else:
        session = await session_manager.create_session()
        session_id = session.session_id

    # Start processing in background
    async def process_task():
        # Wait a short time for SSE client to connect
        await asyncio.sleep(0.5)
        await agent_manager.process_message(session_id, request.message)

    # Create and register task
    task = asyncio.create_task(process_task())
    session_manager.register_task(session_id, task)

    return ChatResponse(
        session_id=session_id,
        status="processing"
    )


@router.get("/stream/{session_id}")
async def stream_events(session_id: str):
    """
    Stream SSE events for a session.

    Connect to this endpoint after POST /send to receive real-time updates.
    """
    session_manager = get_session_manager()
    event_bus = get_event_bus()

    # Verify session exists
    session = await session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    async def event_generator():
        async for event_str in event_bus.event_generator(session_id):
            yield event_str

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


@router.get("/session/{session_id}")
async def get_session_status(session_id: str):
    """Get the current status of a session."""
    session_manager = get_session_manager()
    session = await session_manager.get_session(session_id)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    return session.to_dict()


@router.post("/session/{session_id}/cancel")
async def cancel_session(session_id: str):
    """Cancel a running session."""
    session_manager = get_session_manager()
    session = await session_manager.get_session(session_id)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    await session_manager.cancel_task(session_id)
    await session_manager.update_status(session_id, SessionStatus.ERROR, "Cancelled by user")

    return {"status": "cancelled", "session_id": session_id}
