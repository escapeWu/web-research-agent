"""Workflow data models and type definitions."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Set, Any


class StageStatus(Enum):
    """Stage execution status."""
    PENDING = "pending"           # Waiting for dependencies
    READY = "ready"               # Dependencies satisfied, can execute
    RUNNING = "running"           # Executing
    COMPLETED = "completed"       # Successfully completed
    FAILED = "failed"             # Execution failed
    CANCELLED = "cancelled"       # Cancelled by user/system
    SKIPPED = "skipped"           # Skipped due to dependency failure


class ExecutionStatus(Enum):
    """Overall workflow execution status."""
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    CANCELLING = "cancelling"     # Cancelling (waiting for active tasks to end)
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class AgentTypeConfig:
    """Configuration for an agent type within a workflow."""
    name: str
    description: str
    tools: List[str]
    model: str = "haiku"
    prompt: str = ""
    prompt_ref: Optional[str] = None  # Reference to prompt file

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "tools": self.tools,
            "model": self.model,
            "prompt": self.prompt,
            "prompt_ref": self.prompt_ref,
        }


@dataclass
class StageDefinition:
    """Definition of a workflow stage."""
    id: str
    name: str
    agent_type: str
    type: str = "sequential"      # "parallel" or "sequential"
    depends_on: List[str] = field(default_factory=list)
    parallelism: Optional[str] = None  # e.g., "2-4"
    instructions: str = ""
    output_dir: str = ""
    timeout: Optional[int] = None  # Seconds
    retry_count: Optional[int] = None
    failure_policy: str = "abort"  # "abort", "skip", "retry"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "agent_type": self.agent_type,
            "type": self.type,
            "depends_on": self.depends_on,
            "parallelism": self.parallelism,
            "instructions": self.instructions,
            "output_dir": self.output_dir,
            "timeout": self.timeout,
            "retry_count": self.retry_count,
            "failure_policy": self.failure_policy,
        }


@dataclass
class WorkflowMetadata:
    """Workflow metadata."""
    default_model: str = "sonnet"
    artifacts_base_path: str = "files/"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "default_model": self.default_model,
            "artifacts_base_path": self.artifacts_base_path,
        }


@dataclass
class WorkflowDefinition:
    """Complete workflow definition."""
    id: str
    name: str
    description: str = ""
    version: str = "1.0.0"
    metadata: WorkflowMetadata = field(default_factory=WorkflowMetadata)
    stages: List[StageDefinition] = field(default_factory=list)
    agents: Dict[str, AgentTypeConfig] = field(default_factory=dict)
    display_names: Dict[str, str] = field(default_factory=dict)
    output_mapping: Dict[str, str] = field(default_factory=dict)

    def get_stage(self, stage_id: str) -> Optional[StageDefinition]:
        """Get a stage by ID."""
        for stage in self.stages:
            if stage.id == stage_id:
                return stage
        return None

    def get_agent_config(self, agent_type: str) -> Optional[AgentTypeConfig]:
        """Get agent configuration by type."""
        return self.agents.get(agent_type)

    def get_display_name(self, agent_type: str) -> str:
        """Get display name for agent type."""
        return self.display_names.get(agent_type, agent_type.upper())

    def normalize_agent_type(self, agent_type: str) -> str:
        """Normalize agent type to consistent format."""
        normalized = agent_type.lower().strip().replace("_", "-")
        # Check if it's a known agent type
        if normalized in self.agents:
            return normalized
        # Check display names (reverse lookup)
        for key, display in self.display_names.items():
            if display.lower() == normalized or key == normalized:
                return key
        return normalized

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "metadata": self.metadata.to_dict(),
            "stages": [s.to_dict() for s in self.stages],
            "agents": {k: v.to_dict() for k, v in self.agents.items()},
            "display_names": self.display_names,
            "output_mapping": self.output_mapping,
        }

    def to_summary(self) -> Dict[str, Any]:
        """Return a summary for listing."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "stage_count": len(self.stages),
            "agent_types": list(self.agents.keys()),
        }


@dataclass
class StageState:
    """Runtime state for a stage."""
    stage_id: str
    status: StageStatus = StageStatus.PENDING
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error: Optional[str] = None
    retry_count: int = 0
    active_subagents: Set[str] = field(default_factory=set)
    completed_subagents: Set[str] = field(default_factory=set)
    artifacts: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "stage_id": self.stage_id,
            "status": self.status.value,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "error": self.error,
            "retry_count": self.retry_count,
            "active_subagents": list(self.active_subagents),
            "completed_subagents": list(self.completed_subagents),
            "artifacts": self.artifacts,
        }


@dataclass
class StageDag:
    """Stage dependency graph."""
    stages: Dict[str, StageDefinition]
    adjacency: Dict[str, List[str]]       # stage_id -> stages that depend on it
    reverse_adjacency: Dict[str, List[str]]  # stage_id -> stages it depends on
    in_degree: Dict[str, int]             # In-degree count


@dataclass
class ExecutionResult:
    """Workflow execution result."""
    success: bool
    message: str = ""
    stages_completed: int = 0
    stages_failed: int = 0
    completed_stages: List[str] = field(default_factory=list)
    failed_stages: List[str] = field(default_factory=list)
    artifacts: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "message": self.message,
            "stages_completed": self.stages_completed,
            "stages_failed": self.stages_failed,
            "completed_stages": self.completed_stages,
            "failed_stages": self.failed_stages,
            "artifacts": self.artifacts,
        }


@dataclass
class SwitchResult:
    """Workflow switch result."""
    success: bool
    previous_workflow: str
    new_workflow: WorkflowDefinition
    preserved_artifacts: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "previous_workflow": self.previous_workflow,
            "new_workflow": self.new_workflow.id,
            "preserved_artifacts": self.preserved_artifacts,
        }
