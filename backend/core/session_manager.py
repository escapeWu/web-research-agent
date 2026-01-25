"""Session state management with workflow support."""

import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Any, Set
from enum import Enum

logger = logging.getLogger(__name__)


class SessionStatus(Enum):
    """Session status states."""
    IDLE = "idle"
    PROCESSING = "processing"
    COMPLETED = "completed"
    ERROR = "error"
    # New workflow-related statuses
    PAUSED = "paused"
    SWITCHING = "switching"
    CANCELLING = "cancelling"


@dataclass
class SubagentInfo:
    """Information about an active subagent."""
    subagent_id: str
    subagent_type: str
    description: str
    spawned_at: str
    tool_use_id: str
    stage_id: Optional[str] = None  # New: Track which stage spawned this
    is_active: bool = True


@dataclass
class Session:
    """Represents a chat session with workflow support."""
    session_id: str
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    status: SessionStatus = SessionStatus.IDLE
    messages: List[Dict[str, Any]] = field(default_factory=list)
    active_subagents: Dict[str, SubagentInfo] = field(default_factory=dict)
    current_tool: Optional[str] = None
    current_tool_agent: Optional[str] = None
    full_response: str = ""
    error: Optional[str] = None
    report_path: Optional[str] = None

    # Workflow-related fields
    workflow_id: Optional[str] = None
    current_stage_id: Optional[str] = None
    completed_stages: List[str] = field(default_factory=list)
    artifacts: List[str] = field(default_factory=list)

    # Switch state
    switch_pending: bool = False
    switch_target: Optional[str] = None
    switch_mode: Optional[str] = None

    # Execution context
    execution_context: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for API response."""
        return {
            "session_id": self.session_id,
            "status": self.status.value,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "workflow_id": self.workflow_id,
            "current_stage_id": self.current_stage_id,
            "completed_stages": self.completed_stages,
            "active_subagents": [
                {
                    "subagent_id": s.subagent_id,
                    "subagent_type": s.subagent_type,
                    "description": s.description,
                    "stage_id": s.stage_id,
                    "is_active": s.is_active,
                }
                for s in self.active_subagents.values()
            ],
            "current_tool": self.current_tool,
            "current_tool_agent": self.current_tool_agent,
            "message_count": len(self.messages),
            "artifacts": self.artifacts,
        }


class SessionManager:
    """
    Manages session lifecycle and state.

    Thread-safe session storage with async locking.
    """

    def __init__(self):
        self._sessions: Dict[str, Session] = {}
        self._lock = asyncio.Lock()
        # Processing tasks for each session
        self._tasks: Dict[str, asyncio.Task] = {}

    async def create_session(self, session_id: Optional[str] = None) -> Session:
        """Create a new session."""
        if session_id is None:
            session_id = str(uuid.uuid4())
        session = Session(session_id=session_id)

        async with self._lock:
            self._sessions[session_id] = session

        logger.info(f"Created session: {session_id}")
        return session

    async def get_session(self, session_id: str) -> Optional[Session]:
        """Get a session by ID."""
        async with self._lock:
            return self._sessions.get(session_id)

    async def update_status(self, session_id: str, status: SessionStatus, error: Optional[str] = None):
        """Update session status."""
        async with self._lock:
            if session_id in self._sessions:
                self._sessions[session_id].status = status
                if error:
                    self._sessions[session_id].error = error

    async def add_message(self, session_id: str, role: str, content: str):
        """Add a message to session history."""
        async with self._lock:
            if session_id in self._sessions:
                self._sessions[session_id].messages.append({
                    "role": role,
                    "content": content,
                    "timestamp": datetime.now().isoformat(),
                })

    async def append_response(self, session_id: str, text: str):
        """Append text to the current response."""
        async with self._lock:
            if session_id in self._sessions:
                self._sessions[session_id].full_response += text

    async def register_subagent(
        self,
        session_id: str,
        subagent_id: str,
        subagent_type: str,
        description: str,
        tool_use_id: str
    ):
        """Register a new subagent."""
        async with self._lock:
            if session_id in self._sessions:
                self._sessions[session_id].active_subagents[tool_use_id] = SubagentInfo(
                    subagent_id=subagent_id,
                    subagent_type=subagent_type,
                    description=description,
                    spawned_at=datetime.now().isoformat(),
                    tool_use_id=tool_use_id,
                )

    async def complete_subagent(self, session_id: str, tool_use_id: str):
        """Mark a subagent as completed."""
        async with self._lock:
            if session_id in self._sessions:
                subagent = self._sessions[session_id].active_subagents.get(tool_use_id)
                if subagent:
                    subagent.is_active = False

    async def set_current_tool(self, session_id: str, tool_name: Optional[str], agent_id: Optional[str] = None):
        """Set the currently executing tool."""
        async with self._lock:
            if session_id in self._sessions:
                self._sessions[session_id].current_tool = tool_name
                self._sessions[session_id].current_tool_agent = agent_id

    async def set_report_path(self, session_id: str, path: str):
        """Set the generated report path."""
        async with self._lock:
            if session_id in self._sessions:
                self._sessions[session_id].report_path = path

    async def finalize_response(self, session_id: str) -> str:
        """Finalize and return the full response."""
        async with self._lock:
            if session_id in self._sessions:
                session = self._sessions[session_id]
                full_text = session.full_response
                # Add to message history
                if full_text:
                    session.messages.append({
                        "role": "assistant",
                        "content": full_text,
                        "timestamp": datetime.now().isoformat(),
                    })
                return full_text
        return ""

    def register_task(self, session_id: str, task: asyncio.Task):
        """Register an async task for a session."""
        self._tasks[session_id] = task

    async def cancel_task(self, session_id: str):
        """Cancel a running task for a session."""
        task = self._tasks.get(session_id)
        if task and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    async def cleanup_session(self, session_id: str):
        """Clean up a session (cancel task, but keep history)."""
        await self.cancel_task(session_id)
        # Don't delete session - keep for history
        await self.update_status(session_id, SessionStatus.COMPLETED)

    # ==================== Workflow Operations ====================

    async def bind_workflow(self, session_id: str, workflow_id: str) -> Optional[Session]:
        """Bind a workflow to a session."""
        async with self._lock:
            if session_id in self._sessions:
                session = self._sessions[session_id]
                session.workflow_id = workflow_id
                session.updated_at = datetime.now().isoformat()
                return session
        return None

    async def update_stage(self, session_id: str, stage_id: str) -> Optional[Session]:
        """Update current stage."""
        async with self._lock:
            if session_id in self._sessions:
                session = self._sessions[session_id]
                session.current_stage_id = stage_id
                session.updated_at = datetime.now().isoformat()
                return session
        return None

    async def complete_stage(self, session_id: str, stage_id: str) -> Optional[Session]:
        """Mark a stage as completed."""
        async with self._lock:
            if session_id in self._sessions:
                session = self._sessions[session_id]
                if stage_id not in session.completed_stages:
                    session.completed_stages.append(stage_id)
                session.current_stage_id = None
                session.updated_at = datetime.now().isoformat()
                return session
        return None

    async def reset_workflow(
        self,
        session_id: str,
        new_workflow_id: str,
        preserve_artifacts: bool = False
    ) -> Optional[Session]:
        """Reset session's workflow binding."""
        async with self._lock:
            if session_id not in self._sessions:
                return None

            session = self._sessions[session_id]

            # Reset workflow-related state
            session.workflow_id = new_workflow_id
            session.current_stage_id = None
            session.completed_stages = []
            session.active_subagents = {}

            # Reset switch state
            session.switch_pending = False
            session.switch_target = None
            session.switch_mode = None

            # Handle artifacts based on config
            if not preserve_artifacts:
                session.artifacts = []

            # Reset status to IDLE
            session.status = SessionStatus.IDLE
            session.updated_at = datetime.now().isoformat()

            return session

    async def mark_switch_pending(
        self,
        session_id: str,
        target_workflow_id: str,
        mode: str
    ) -> Optional[Session]:
        """Mark session as waiting for switch."""
        async with self._lock:
            if session_id in self._sessions:
                session = self._sessions[session_id]
                session.switch_pending = True
                session.switch_target = target_workflow_id
                session.switch_mode = mode
                session.status = SessionStatus.SWITCHING
                session.updated_at = datetime.now().isoformat()
                return session
        return None

    async def add_artifact(self, session_id: str, artifact_path: str) -> Optional[Session]:
        """Add an artifact to the session."""
        async with self._lock:
            if session_id in self._sessions:
                session = self._sessions[session_id]
                if artifact_path not in session.artifacts:
                    session.artifacts.append(artifact_path)
                session.updated_at = datetime.now().isoformat()
                return session
        return None

    async def get_artifacts(self, session_id: str) -> List[str]:
        """Get all artifacts for a session."""
        async with self._lock:
            if session_id in self._sessions:
                return self._sessions[session_id].artifacts.copy()
        return []

    async def clear_active_subagents(self, session_id: str) -> Optional[Session]:
        """Clear all active subagents."""
        async with self._lock:
            if session_id in self._sessions:
                session = self._sessions[session_id]
                session.active_subagents = {}
                session.updated_at = datetime.now().isoformat()
                return session
        return None


# Global singleton
_session_manager: Optional[SessionManager] = None


def get_session_manager() -> SessionManager:
    """Get the global session manager instance."""
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager()
    return _session_manager
