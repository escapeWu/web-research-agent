"""Workflow registry for managing workflow definitions."""

import asyncio
import logging
import yaml
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta

from backend.agent.workflow.models import (
    WorkflowDefinition,
    StageDefinition,
    AgentTypeConfig,
    WorkflowMetadata,
)
from backend.agent.workflow.exceptions import (
    WorkflowNotFoundError,
    WorkflowValidationError,
)

logger = logging.getLogger(__name__)


class WorkflowRegistry:
    """
    Workflow registry - manages all workflow definitions.

    Supports loading from YAML files and database with caching.
    """

    def __init__(self, workflows_dir: Optional[Path] = None):
        self._workflows: Dict[str, WorkflowDefinition] = {}
        self._cache_lock = asyncio.Lock()
        self._cache_ttl: int = 300  # Cache TTL in seconds
        self._last_load_time: Optional[datetime] = None
        self._workflows_dir = workflows_dir or Path(__file__).parent.parent.parent.parent / "workflows"

    async def load_from_file(self, path: Path) -> WorkflowDefinition:
        """Load workflow definition from a YAML file."""
        if not path.exists():
            raise WorkflowNotFoundError(str(path))

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)

            workflow = self._parse_workflow_yaml(data)

            async with self._cache_lock:
                self._workflows[workflow.id] = workflow

            logger.info(f"Loaded workflow from file: {workflow.id} ({path})")
            return workflow

        except yaml.YAMLError as e:
            raise WorkflowValidationError(f"Invalid YAML syntax: {e}")
        except KeyError as e:
            raise WorkflowValidationError(f"Missing required field: {e}")

    def _parse_workflow_yaml(self, data: Dict[str, Any]) -> WorkflowDefinition:
        """Parse YAML data into WorkflowDefinition."""
        workflow_data = data.get("workflow", {})
        metadata_data = data.get("metadata", {})
        stages_data = data.get("stages", [])
        agents_data = data.get("agents", {})
        display_names = data.get("display_names", {})
        output_mapping = data.get("output_mapping", {})

        # Parse metadata
        metadata = WorkflowMetadata(
            default_model=metadata_data.get("default_model", "sonnet"),
            artifacts_base_path=metadata_data.get("artifacts_base_path", "files/"),
        )

        # Parse stages
        stages = []
        for stage_data in stages_data:
            stage = StageDefinition(
                id=stage_data["id"],
                name=stage_data.get("name", stage_data["id"]),
                agent_type=stage_data["agent_type"],
                type=stage_data.get("type", "sequential"),
                depends_on=stage_data.get("depends_on", []),
                parallelism=stage_data.get("parallelism"),
                instructions=stage_data.get("instructions", ""),
                output_dir=stage_data.get("output_dir", ""),
                timeout=stage_data.get("timeout"),
                retry_count=stage_data.get("retry_count"),
                failure_policy=stage_data.get("failure_policy", "abort"),
            )
            stages.append(stage)

        # Parse agents
        agents = {}
        for agent_name, agent_data in agents_data.items():
            agent = AgentTypeConfig(
                name=agent_name,
                description=agent_data.get("description", ""),
                tools=agent_data.get("tools", []),
                model=agent_data.get("model", "haiku"),
                prompt=agent_data.get("prompt", ""),
                prompt_ref=agent_data.get("prompt_ref"),
            )
            agents[agent_name] = agent

        return WorkflowDefinition(
            id=workflow_data.get("id", "unknown"),
            name=workflow_data.get("name", "Unnamed Workflow"),
            description=workflow_data.get("description", ""),
            version=workflow_data.get("version", "1.0.0"),
            metadata=metadata,
            stages=stages,
            agents=agents,
            display_names=display_names,
            output_mapping=output_mapping,
        )

    async def load_from_db(self, workflow_id: str) -> Optional[WorkflowDefinition]:
        """Load workflow definition from database."""
        try:
            from backend.db.config import AsyncSessionLocal
            from backend.db.repository import WorkflowRepository

            async with AsyncSessionLocal() as session:
                repo = WorkflowRepository(session)
                workflow = await repo.get_by_id(workflow_id)
                if workflow:
                    async with self._cache_lock:
                        self._workflows[workflow.id] = workflow
                    return workflow
        except Exception as e:
            logger.warning(f"Failed to load workflow from database: {e}")
        return None

    async def load_all_from_directory(self) -> List[WorkflowDefinition]:
        """Load all workflow definitions from the workflows directory."""
        workflows = []

        if not self._workflows_dir.exists():
            logger.warning(f"Workflows directory not found: {self._workflows_dir}")
            return workflows

        for yaml_file in self._workflows_dir.glob("*.yaml"):
            try:
                workflow = await self.load_from_file(yaml_file)
                workflows.append(workflow)
            except Exception as e:
                logger.error(f"Failed to load workflow from {yaml_file}: {e}")

        for yml_file in self._workflows_dir.glob("*.yml"):
            try:
                workflow = await self.load_from_file(yml_file)
                workflows.append(workflow)
            except Exception as e:
                logger.error(f"Failed to load workflow from {yml_file}: {e}")

        self._last_load_time = datetime.now()
        logger.info(f"Loaded {len(workflows)} workflows from directory")
        return workflows

    def get_workflow(self, workflow_id: str) -> WorkflowDefinition:
        """Get workflow definition by ID."""
        if workflow_id not in self._workflows:
            raise WorkflowNotFoundError(workflow_id)
        return self._workflows[workflow_id]

    def get_workflow_or_none(self, workflow_id: str) -> Optional[WorkflowDefinition]:
        """Get workflow definition by ID, or None if not found."""
        return self._workflows.get(workflow_id)

    def get_display_name(self, agent_type: str, workflow_id: str = None) -> str:
        """Get display name for an agent type."""
        if workflow_id and workflow_id in self._workflows:
            workflow = self._workflows[workflow_id]
            return workflow.get_display_name(agent_type)

        # Default display names
        default_display = {
            "researcher": "RESEARCHER",
            "data-analyst": "DATA-ANALYST",
            "report-writer": "REPORT-WRITER",
            "general-purpose": "GENERAL-PURPOSE",
        }
        return default_display.get(agent_type, agent_type.upper())

    def list_workflows(self) -> List[Dict[str, Any]]:
        """List all available workflows."""
        return [w.to_summary() for w in self._workflows.values()]

    def register_workflow(self, workflow: WorkflowDefinition):
        """Register a workflow definition."""
        self._workflows[workflow.id] = workflow
        logger.info(f"Registered workflow: {workflow.id}")

    def unregister_workflow(self, workflow_id: str) -> bool:
        """Unregister a workflow definition."""
        if workflow_id in self._workflows:
            del self._workflows[workflow_id]
            logger.info(f"Unregistered workflow: {workflow_id}")
            return True
        return False

    async def refresh_cache(self):
        """Refresh the workflow cache."""
        async with self._cache_lock:
            self._workflows.clear()
        await self.load_all_from_directory()

    def is_cache_stale(self) -> bool:
        """Check if cache needs refresh."""
        if self._last_load_time is None:
            return True
        return datetime.now() - self._last_load_time > timedelta(seconds=self._cache_ttl)


# Global singleton
_workflow_registry: Optional[WorkflowRegistry] = None


def get_workflow_registry() -> WorkflowRegistry:
    """Get the global workflow registry instance."""
    global _workflow_registry
    if _workflow_registry is None:
        _workflow_registry = WorkflowRegistry()
    return _workflow_registry


async def init_workflow_registry() -> WorkflowRegistry:
    """Initialize and load the workflow registry."""
    registry = get_workflow_registry()
    await registry.load_all_from_directory()
    return registry
