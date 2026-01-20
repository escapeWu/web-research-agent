"""SSE Event type definitions."""

from typing import Optional, Any, Dict, Literal, List
from pydantic import BaseModel, Field
from datetime import datetime


class SSEEvent(BaseModel):
    """Base SSE event."""
    event_type: str
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
    session_id: Optional[str] = None

    def to_sse(self) -> str:
        """Convert to SSE format string."""
        import json
        data = self.model_dump()
        return f"event: {self.event_type}\ndata: {json.dumps(data)}\n\n"


class TextDeltaEvent(SSEEvent):
    """Text chunk received from the agent."""
    event_type: Literal["text_delta"] = "text_delta"
    text: str = Field(..., description="Text fragment")
    agent_id: Optional[str] = Field(None, description="Agent that produced this text")


class ThinkingEvent(SSEEvent):
    """Agent's thinking/reasoning process - sent as separate messages."""
    event_type: Literal["thinking"] = "thinking"
    content: str = Field(..., description="Thinking content")
    phase: str = Field(..., description="Current phase: planning, dispatching, executing, summarizing")
    agent_id: Optional[str] = Field(None, description="Agent doing the thinking")


class DispatchEvent(SSEEvent):
    """Agent dispatch/scheduling event - shows orchestration decisions."""
    event_type: Literal["dispatch"] = "dispatch"
    action: str = Field(..., description="Action: spawn_subagent, assign_task, coordinate")
    target_agent: str = Field(..., description="Target agent type")
    task_summary: str = Field(..., description="Brief task description")
    reason: Optional[str] = Field(None, description="Why this agent was chosen")


class ToolStartEvent(SSEEvent):
    """Tool execution started."""
    event_type: Literal["tool_start"] = "tool_start"
    tool_name: str
    tool_use_id: str
    agent_id: str = Field(default="MAIN_AGENT")
    tool_input: Optional[Dict[str, Any]] = None


class ToolCompleteEvent(SSEEvent):
    """Tool execution completed."""
    event_type: Literal["tool_complete"] = "tool_complete"
    tool_name: str
    tool_use_id: str
    agent_id: str = Field(default="MAIN_AGENT")
    success: bool = True
    error: Optional[str] = None


class SubagentSpawnEvent(SSEEvent):
    """A subagent was spawned."""
    event_type: Literal["subagent_spawn"] = "subagent_spawn"
    subagent_id: str = Field(..., description="Unique ID like RESEARCHER-1")
    subagent_type: str = Field(..., description="Type: researcher, data-analyst, report-writer")
    description: str = Field(..., description="Task description")
    parent_tool_use_id: str


class SubagentCompleteEvent(SSEEvent):
    """A subagent completed its task."""
    event_type: Literal["subagent_complete"] = "subagent_complete"
    subagent_id: str
    subagent_type: str
    success: bool = True


class MessageCompleteEvent(SSEEvent):
    """Agent response completed."""
    event_type: Literal["message_complete"] = "message_complete"
    full_text: str = Field(..., description="Complete response text")
    report_path: Optional[str] = Field(None, description="Path to generated report if any")


class ErrorEvent(SSEEvent):
    """An error occurred."""
    event_type: Literal["error"] = "error"
    error_type: str = Field(..., description="Error category")
    message: str = Field(..., description="Error message")
    details: Optional[Dict[str, Any]] = None


class StatusUpdateEvent(SSEEvent):
    """General status update."""
    event_type: Literal["status_update"] = "status_update"
    status: str
    message: Optional[str] = None


class ArtifactInfo(BaseModel):
    """Information about a single artifact file."""
    filename: str = Field(..., description="File name")
    file_type: str = Field(..., description="Type: report, chart, data, research_note")
    file_path: str = Field(..., description="Relative path from files directory")
    download_url: str = Field(..., description="URL to download the file")
    size_bytes: int = Field(..., description="File size in bytes")
    created_at: str = Field(..., description="File creation timestamp")
    mime_type: str = Field(default="application/octet-stream", description="MIME type")


class ArtifactPackageInfo(BaseModel):
    """Information about a packaged artifact (zip file containing reports and charts)."""
    filename: str = Field(..., description="Package filename (e.g., research_artifacts_xxx.zip)")
    file_path: str = Field(..., description="Relative path from files directory")
    download_url: str = Field(..., description="URL to download the package")
    size_bytes: int = Field(..., description="Package size in bytes")
    created_at: str = Field(..., description="Package creation timestamp")
    included_files: List[str] = Field(default_factory=list, description="List of files included in the package")
    report_count: int = Field(default=0, description="Number of reports in the package")
    chart_count: int = Field(default=0, description="Number of charts in the package")
    data_count: int = Field(default=0, description="Number of data files in the package")
    primary_report_name: Optional[str] = Field(None, description="Name of the primary report if available")


class ArtifactsReadyEvent(SSEEvent):
    """Notification that artifacts (reports, charts, etc.) are ready for download."""
    event_type: Literal["artifacts_ready"] = "artifacts_ready"
    artifacts: List[ArtifactInfo] = Field(default_factory=list, description="List of available artifacts")
    total_count: int = Field(default=0, description="Total number of artifacts")
    primary_report: Optional[ArtifactInfo] = Field(None, description="Main report file if available")
