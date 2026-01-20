"""Agent manager for handling Claude SDK client lifecycle."""

import asyncio
import sys
import logging
from pathlib import Path
from typing import Optional, Any, TYPE_CHECKING

# Fix Windows asyncio subprocess support
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

from claude_agent_sdk import ClaudeSDKClient, ClaudeAgentOptions, AgentDefinition, HookMatcher

from backend.config import PROMPTS_DIR, DEFAULT_MODEL
from backend.core.session_manager import SessionManager, SessionStatus, get_session_manager
from backend.models.events import MessageCompleteEvent, ErrorEvent, ArtifactsReadyEvent
from backend.agent.hooks.realtime_hooks import RealtimeHooks
from backend.api.routes.files import scan_artifacts, find_primary_report

if TYPE_CHECKING:
    from backend.api.websocket import ConnectionManager

logger = logging.getLogger(__name__)


def load_prompt(filename: str) -> str:
    """Load a prompt from the prompts directory."""
    prompt_path = PROMPTS_DIR / filename
    with open(prompt_path, "r", encoding="utf-8") as f:
        return f.read().strip()


class AgentManager:
    """
    Manages Claude SDK client lifecycle and message processing.

    Encapsulates all agent-related logic and converts stream output
    to WebSocket events for real-time transmission.
    """

    def __init__(
        self,
        connection_manager: Optional["ConnectionManager"] = None,
        session_manager: Optional[SessionManager] = None
    ):
        self._connection_manager = connection_manager
        self.session_manager = session_manager or get_session_manager()

        # Load prompts
        self.prompts = {
            "lead_agent": load_prompt("lead_agent.txt"),
            "researcher": load_prompt("researcher.txt"),
            "data_analyst": load_prompt("data_analyst.txt"),
            "report_writer": load_prompt("report_writer.txt"),
        }

        # Define subagents
        self.agents = self._create_agent_definitions()

    @property
    def connection_manager(self) -> "ConnectionManager":
        """Get connection manager, lazily imported to avoid circular imports."""
        if self._connection_manager is None:
            from backend.api.websocket import get_connection_manager
            self._connection_manager = get_connection_manager()
        return self._connection_manager

    def _create_agent_definitions(self) -> dict:
        """Create agent definitions matching the original CLI agent."""
        return {
            "researcher": AgentDefinition(
                description=(
                    "Use this agent when you need to gather research information on any topic. "
                    "The researcher uses web search to find relevant information, articles, and sources "
                    "from across the internet. Writes research findings to files/research_notes/ "
                    "for later use by report writers. Ideal for complex research tasks "
                    "that require deep searching and cross-referencing."
                ),
                tools=["WebSearch", "Write"],
                prompt=self.prompts["researcher"],
                model="haiku"
            ),
            "data-analyst": AgentDefinition(
                description=(
                    "Use this agent AFTER researchers have completed their work to generate quantitative "
                    "analysis and visualizations. The data-analyst reads research notes from files/research_notes/, "
                    "extracts numerical data (percentages, rankings, trends, comparisons), and generates "
                    "charts using Python/matplotlib via Bash. Saves charts to files/charts/ and writes "
                    "a data summary to files/data/. Use this before the report-writer to add visual insights."
                ),
                tools=["Glob", "Read", "Bash", "Write"],
                prompt=self.prompts["data_analyst"],
                model="haiku"
            ),
            "report-writer": AgentDefinition(
                description=(
                    "Use this agent when you need to create a formal research report document. "
                    "The report-writer reads research findings from files/research_notes/, data analysis "
                    "from files/data/, and charts from files/charts/, then synthesizes them into clear, "
                    "concise, professionally formatted PDF reports in files/reports/ using reportlab. "
                    "Ideal for creating structured documents with proper citations, data, and embedded visuals. "
                    "Does NOT conduct web searches - only reads existing research notes and creates PDF reports."
                ),
                tools=["Skill", "Write", "Glob", "Read", "Bash"],
                prompt=self.prompts["report_writer"],
                model="haiku"
            )
        }

    async def process_message(self, session_id: str, message: str):
        """
        Process a user message asynchronously.

        Creates a Claude SDK client, sends the message, and streams
        the response as WebSocket events.
        """
        # Update session status
        await self.session_manager.update_status(session_id, SessionStatus.PROCESSING)
        await self.session_manager.add_message(session_id, "user", message)

        # Create hooks for this session
        hooks = RealtimeHooks(session_id, self.connection_manager, self.session_manager)

        # Set up SDK hooks
        sdk_hooks = {
            'PreToolUse': [
                HookMatcher(
                    matcher=None,  # Match all tools
                    hooks=[hooks.pre_tool_use_hook]
                )
            ],
            'PostToolUse': [
                HookMatcher(
                    matcher=None,
                    hooks=[hooks.post_tool_use_hook]
                )
            ]
        }

        options = ClaudeAgentOptions(
            permission_mode="bypassPermissions",
            setting_sources=["project"],
            system_prompt=self.prompts["lead_agent"],
            allowed_tools=["Task"],
            agents=self.agents,
            hooks=sdk_hooks,
            model=DEFAULT_MODEL
        )

        try:
            async with ClaudeSDKClient(options=options) as client:
                # Send message
                await client.query(prompt=message)

                # Stream response
                async for msg in client.receive_response():
                    msg_type = type(msg).__name__
                    logger.info(f"Received message type: {msg_type}")
                    if msg_type == 'AssistantMessage':
                        await self._process_assistant_message(msg, hooks)

                # Finalize
                full_text = await self.session_manager.finalize_response(session_id)
                session = await self.session_manager.get_session(session_id)

                # Scan for artifacts created during this session
                # Get files from the last 30 minutes (typical research session duration)
                from datetime import datetime, timedelta
                since_time = datetime.now() - timedelta(minutes=30)
                artifacts = scan_artifacts(since=since_time)

                if artifacts:
                    primary_report = find_primary_report(artifacts)
                    artifacts_event = ArtifactsReadyEvent(
                        artifacts=artifacts,
                        total_count=len(artifacts),
                        primary_report=primary_report,
                    )
                    await self.connection_manager.send_event(session_id, artifacts_event)
                    logger.info(f"📦 Sent {len(artifacts)} artifacts to client")

                    # Update session with report path if available
                    if primary_report:
                        session.report_path = primary_report.download_url

                # Send completion event via WebSocket
                complete_event = MessageCompleteEvent(
                    full_text=full_text,
                    report_path=session.report_path if session else None,
                )
                await self.connection_manager.send_event(session_id, complete_event)

                await self.session_manager.update_status(session_id, SessionStatus.COMPLETED)

        except Exception as e:
            logger.exception(f"Error processing message for session {session_id}")
            error_event = ErrorEvent(
                error_type="processing_error",
                message=str(e),
            )
            await self.connection_manager.send_event(session_id, error_event)
            await self.session_manager.update_status(session_id, SessionStatus.ERROR, str(e))

    async def _process_assistant_message(self, msg: Any, hooks: RealtimeHooks):
        """Process an AssistantMessage and publish events."""
        # Update context
        parent_id = getattr(msg, 'parent_tool_use_id', None)
        hooks.set_current_context(parent_id)

        logger.info(f"Processing message with {len(msg.content)} blocks")

        for block in msg.content:
            block_type = type(block).__name__
            logger.info(f"Block type: {block_type}")

            if block_type == 'TextBlock':
                await hooks.publish_text_delta(block.text)

            elif block_type == 'ToolUseBlock':
                if block.name == 'Task':
                    # Register subagent spawn
                    subagent_type = block.input.get('subagent_type', 'unknown')
                    description = block.input.get('description', 'no description')
                    prompt = block.input.get('prompt', '')

                    await hooks.register_subagent_spawn(
                        tool_use_id=block.id,
                        subagent_type=subagent_type,
                        description=description,
                        prompt=prompt
                    )


# Global singleton
_agent_manager: Optional[AgentManager] = None


def get_agent_manager() -> AgentManager:
    """Get the global agent manager instance."""
    global _agent_manager
    if _agent_manager is None:
        _agent_manager = AgentManager()
    return _agent_manager
