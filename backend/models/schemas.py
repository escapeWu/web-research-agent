"""Pydantic schemas for API requests and responses."""

from typing import Optional, List
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Request to send a chat message."""
    message: str = Field(..., min_length=1, description="The user's message")
    session_id: Optional[str] = Field(None, description="Existing session ID to continue")


class ChatResponse(BaseModel):
    """Response after initiating a chat."""
    session_id: str = Field(..., description="Session ID for SSE streaming")
    status: str = Field(default="processing", description="Current status")


class CommandInfo(BaseModel):
    """Information about an available command."""
    name: str = Field(..., description="Command name (e.g., 'research')")
    description: str = Field(..., description="What the command does")
    usage: str = Field(..., description="Example usage")


class CommandListResponse(BaseModel):
    """List of available commands."""
    commands: List[CommandInfo]


class SessionStatus(BaseModel):
    """Status of an active session."""
    session_id: str
    status: str  # "idle", "processing", "completed", "error"
    active_subagents: List[str] = Field(default_factory=list)
    current_tool: Optional[str] = None
