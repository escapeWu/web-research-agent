"""Realtime hooks for WebSocket event publishing."""

import logging
from datetime import datetime
from typing import Dict, Any, Optional, TYPE_CHECKING
from collections import defaultdict

from backend.core.session_manager import SessionManager
from backend.models.events import (
    ToolStartEvent,
    ToolCompleteEvent,
    SubagentSpawnEvent,
    SubagentCompleteEvent,
    TextDeltaEvent,
    ThinkingEvent,
    DispatchEvent,
)

if TYPE_CHECKING:
    from backend.api.websocket import ConnectionManager

logger = logging.getLogger(__name__)


# Mapping of SDK subagent_type to display names
SUBAGENT_TYPE_DISPLAY = {
    "general-purpose": "GENERAL-PURPOSE",
    "researcher": "RESEARCHER",
    "data-analyst": "DATA-ANALYST",
    "report-writer": "REPORT-WRITER",
    "Explore": "EXPLORER",
    "Plan": "PLANNER",
    "Bash": "BASH",
}


class RealtimeHooks:
    """
    Hooks for real-time event publishing via WebSocket.

    Replaces the CLI-based SubagentTracker with WebSocket publishing.
    Sends thinking process and dispatch events as separate messages.
    """

    def __init__(
        self,
        session_id: str,
        connection_manager: "ConnectionManager",
        session_manager: SessionManager
    ):
        self.session_id = session_id
        self.connection_manager = connection_manager
        self.session_manager = session_manager

        # Track subagent sessions: parent_tool_use_id -> subagent info
        self.subagent_sessions: Dict[str, Dict[str, Any]] = {}

        # Current execution context
        self._current_parent_id: Optional[str] = None
        self._current_phase: str = "planning"

        # Counter for subagent IDs - use unified counter to avoid duplicates
        self.subagent_counter: int = 0

        # Track tool_use_id to actual subagent_type mapping
        self.tool_use_to_type: Dict[str, str] = {}

        # Track descriptions to avoid duplicate spawns (same task, different agent types)
        self._spawned_descriptions: Dict[str, str] = {}  # description -> subagent_id

    def set_current_context(self, parent_tool_use_id: Optional[str]):
        """Update execution context from message stream."""
        self._current_parent_id = parent_tool_use_id

    def get_agent_id(self) -> str:
        """Get the current agent ID based on context."""
        if self._current_parent_id and self._current_parent_id in self.subagent_sessions:
            return self.subagent_sessions[self._current_parent_id]["subagent_id"]
        return "MAIN_AGENT"

    def _normalize_subagent_type(self, subagent_type: str) -> str:
        """Normalize subagent type to consistent format."""
        # Convert to lowercase for comparison
        normalized = subagent_type.lower().strip()

        # Map common variations
        type_mappings = {
            "general-purpose": "general-purpose",
            "general_purpose": "general-purpose",
            "generalpurpose": "general-purpose",
            "explore": "general-purpose",  # Explore agent maps to general-purpose
            "researcher": "researcher",
            "research": "researcher",
            "data-analyst": "data-analyst",
            "data_analyst": "data-analyst",
            "dataanalyst": "data-analyst",
            "analyst": "data-analyst",
            "report-writer": "report-writer",
            "report_writer": "report-writer",
            "reportwriter": "report-writer",
            "writer": "report-writer",
            "bash": "bash",
            "plan": "plan",
            "planner": "plan",
        }

        return type_mappings.get(normalized, normalized)

    def _generate_subagent_id(self, subagent_type: str) -> str:
        """Generate a unique subagent ID using a unified counter."""
        # Normalize the type
        normalized_type = self._normalize_subagent_type(subagent_type)

        # Increment unified counter
        self.subagent_counter += 1

        # Get display name
        display_name = SUBAGENT_TYPE_DISPLAY.get(normalized_type, normalized_type.upper())

        return f"{display_name}-{self.subagent_counter}"

    async def publish_thinking(self, content: str, phase: Optional[str] = None):
        """Publish a thinking/reasoning event as a separate message."""
        if not content or not content.strip():
            return

        current_phase = phase or self._current_phase

        event = ThinkingEvent(
            content=content.strip(),
            phase=current_phase,
            agent_id=self.get_agent_id(),
        )
        await self.connection_manager.send_event(self.session_id, event)
        logger.info(f"📝 Thinking [{current_phase}]: {content[:80]}...")

    async def publish_dispatch(
        self,
        action: str,
        target_agent: str,
        task_summary: str,
        reason: Optional[str] = None
    ):
        """Publish a dispatch/scheduling event."""
        event = DispatchEvent(
            action=action,
            target_agent=target_agent,
            task_summary=task_summary,
            reason=reason,
        )
        await self.connection_manager.send_event(self.session_id, event)
        logger.info(f"🚀 Dispatch: {action} -> {target_agent}: {task_summary}")

    async def register_subagent_spawn(
        self,
        tool_use_id: str,
        subagent_type: str,
        description: str,
        prompt: str
    ) -> str:
        """Register a new subagent spawn and publish event."""
        # Normalize the subagent type
        normalized_type = self._normalize_subagent_type(subagent_type)

        # Check if this description was already spawned (dedup by description)
        # This handles cases where SDK spawns both requested type and actual type
        desc_key = description.strip()[:100]  # Use first 100 chars as key
        if desc_key in self._spawned_descriptions:
            existing_id = self._spawned_descriptions[desc_key]
            logger.info(f"⏭️ Skipping duplicate spawn for: {desc_key[:50]}... (already {existing_id})")
            # Still register the tool_use_id mapping for completion tracking
            self.subagent_sessions[tool_use_id] = self.subagent_sessions.get(
                self._get_tool_id_for_description(desc_key),
                {"subagent_id": existing_id, "subagent_type": normalized_type, "description": description}
            )
            return existing_id

        # Generate unique ID
        subagent_id = self._generate_subagent_id(subagent_type)

        # Track this description to avoid duplicates
        self._spawned_descriptions[desc_key] = subagent_id

        # Store the mapping
        self.tool_use_to_type[tool_use_id] = normalized_type

        # Store session info with the normalized type
        self.subagent_sessions[tool_use_id] = {
            "subagent_id": subagent_id,
            "subagent_type": normalized_type,
            "original_type": subagent_type,
            "description": description,
            "spawned_at": datetime.now().isoformat(),
        }

        # Update session manager
        await self.session_manager.register_subagent(
            self.session_id,
            subagent_id,
            normalized_type,
            description,
            tool_use_id
        )

        # First, publish a dispatch event
        await self.publish_dispatch(
            action="spawn_subagent",
            target_agent=normalized_type,
            task_summary=description,
            reason=f"Starting {subagent_id} for: {description[:100]}"
        )

        # Then publish spawn event via WebSocket
        event = SubagentSpawnEvent(
            subagent_id=subagent_id,
            subagent_type=normalized_type,
            description=description,
            parent_tool_use_id=tool_use_id,
        )
        await self.connection_manager.send_event(self.session_id, event)

        logger.info(f"🚀 Subagent spawned: {subagent_id} (type: {normalized_type}) - {description[:50]}...")
        return subagent_id

    def _get_tool_id_for_description(self, desc_key: str) -> Optional[str]:
        """Find the tool_use_id for a given description key."""
        for tool_id, info in self.subagent_sessions.items():
            if info.get("description", "")[:100] == desc_key:
                return tool_id
        return None

    async def pre_tool_use_hook(self, hook_input: Dict, tool_use_id: str, context: Any):
        """Hook for PreToolUse events - publish tool start."""
        tool_name = hook_input['tool_name']
        tool_input = hook_input.get('tool_input', {})

        agent_id = self.get_agent_id()

        # Update session manager
        await self.session_manager.set_current_tool(self.session_id, tool_name, agent_id)

        # Skip publishing Task tool starts (they get subagent_spawn events instead)
        if tool_name != 'Task':
            event = ToolStartEvent(
                tool_name=tool_name,
                tool_use_id=tool_use_id,
                agent_id=agent_id,
                tool_input=self._sanitize_tool_input(tool_input),
            )
            await self.connection_manager.send_event(self.session_id, event)
            logger.info(f"🔧 Tool start: {tool_name} by {agent_id}")

        return {'continue_': True}

    async def post_tool_use_hook(self, hook_input: Dict, tool_use_id: str, context: Any):
        """Hook for PostToolUse events - publish tool completion."""
        tool_response = hook_input.get('tool_response')
        tool_name = hook_input.get('tool_name', 'unknown')

        agent_id = self.get_agent_id()

        # Check for errors
        error = None
        if isinstance(tool_response, dict):
            error = tool_response.get('error')

        # Clear current tool
        await self.session_manager.set_current_tool(self.session_id, None, None)

        # Check if this is a Task tool completion (subagent done)
        if tool_use_id in self.subagent_sessions:
            subagent_info = self.subagent_sessions[tool_use_id]
            await self.session_manager.complete_subagent(self.session_id, tool_use_id)

            event = SubagentCompleteEvent(
                subagent_id=subagent_info["subagent_id"],
                subagent_type=subagent_info["subagent_type"],
                success=error is None,
            )
            await self.connection_manager.send_event(self.session_id, event)
            logger.info(f"✅ Subagent complete: {subagent_info['subagent_id']}")
        else:
            # Regular tool completion
            event = ToolCompleteEvent(
                tool_name=tool_name,
                tool_use_id=tool_use_id,
                agent_id=agent_id,
                success=error is None,
                error=error,
            )
            await self.connection_manager.send_event(self.session_id, event)
            logger.info(f"✅ Tool complete: {tool_name} by {agent_id}")

        return {'continue_': True}

    async def publish_text_delta(self, text: str, agent_id: Optional[str] = None):
        """Publish a text delta event."""
        if not text:
            return

        # Check if this looks like thinking/planning content
        # Send longer planning text as thinking events
        if len(text) > 100 and self.get_agent_id() == "MAIN_AGENT":
            # This is likely main agent's planning/thinking
            await self.publish_thinking(text, phase="planning")

        # Always send as text_delta for the chat display
        event = TextDeltaEvent(
            text=text,
            agent_id=agent_id or self.get_agent_id(),
        )
        await self.connection_manager.send_event(self.session_id, event)

        # Also append to session response
        await self.session_manager.append_response(self.session_id, text)

        # Log truncated version
        log_text = text[:80] + "..." if len(text) > 80 else text
        logger.info(f"💬 Text delta ({self.get_agent_id()}): {log_text}")

    def _sanitize_tool_input(self, tool_input: Dict[str, Any], max_length: int = 200) -> Dict[str, Any]:
        """Sanitize tool input for safe transmission (truncate large values)."""
        if not tool_input:
            return {}

        result = {}
        for key, value in tool_input.items():
            if key in ('content', 'prompt') and isinstance(value, str) and len(value) > max_length:
                result[key] = value[:max_length] + f"... ({len(value)} chars)"
            elif isinstance(value, str) and len(value) > max_length:
                result[key] = value[:max_length] + "..."
            else:
                result[key] = value

        return result
