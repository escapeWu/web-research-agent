"""Test fixtures for workflow module tests."""
from typing import Any, Dict, List
import sys
from unittest.mock import MagicMock

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

# Mock claude_agent_sdk before any imports that depend on it
mock_sdk = MagicMock()
mock_sdk.ClaudeSDKClient = MagicMock()
mock_sdk.ClaudeAgentOptions = MagicMock()
mock_sdk.AgentDefinition = MagicMock()
mock_sdk.HookMatcher = MagicMock()
sys.modules['claude_agent_sdk'] = mock_sdk

# Import workflow models directly (avoid backend.agent.__init__ which triggers circular import)
from backend.agent.workflow.models import (
    AgentTypeConfig,
    StageDefinition,
    WorkflowDefinition,
    WorkflowMetadata,
)
from backend.agent.workflow.registry import WorkflowRegistry
from backend.core.session_manager import SessionManager, SessionStatus


class DummyConnectionManager:
    def __init__(self) -> None:
        self.events: List[Dict[str, Any]] = []

    async def send_event(self, session_id: str, event: Any) -> None:
        self.events.append({"session_id": session_id, "event": event})


class DummyHooks:
    def __init__(self) -> None:
        self.connection_manager = DummyConnectionManager()
        self.spawned: List[Dict[str, Any]] = []

    async def register_subagent_spawn(
        self,
        tool_use_id: str,
        subagent_type: str,
        description: str,
        prompt: str,
    ) -> str:
        self.spawned.append(
            {
                "tool_use_id": tool_use_id,
                "subagent_type": subagent_type,
                "description": description,
                "prompt": prompt,
            }
        )
        return f"subagent-{len(self.spawned)}"


@pytest.fixture
def workflow_definition() -> WorkflowDefinition:
    agents = {
        "agent-a": AgentTypeConfig(
            name="agent-a",
            description="Agent A",
            tools=["ToolA"],
            model="haiku",
        )
    }
    stages = [
        StageDefinition(
            id="stage-1",
            name="Stage 1",
            agent_type="agent-a",
        ),
        StageDefinition(
            id="stage-2",
            name="Stage 2",
            agent_type="agent-a",
            depends_on=["stage-1"],
        ),
    ]
    return WorkflowDefinition(
        id="workflow-1",
        name="Workflow 1",
        description="Sample workflow",
        metadata=WorkflowMetadata(default_model="sonnet", artifacts_base_path="files/"),
        stages=stages,
        agents=agents,
        display_names={"agent-a": "Agent A"},
        output_mapping={"output": "files/output/"},
    )


@pytest.fixture
def workflow_definition_alt() -> WorkflowDefinition:
    agents = {
        "agent-b": AgentTypeConfig(
            name="agent-b",
            description="Agent B",
            tools=["ToolB"],
            model="sonnet",
        )
    }
    stages = [
        StageDefinition(
            id="stage-x",
            name="Stage X",
            agent_type="agent-b",
        )
    ]
    return WorkflowDefinition(
        id="workflow-2",
        name="Workflow 2",
        description="Alternate workflow",
        metadata=WorkflowMetadata(default_model="sonnet", artifacts_base_path="files/"),
        stages=stages,
        agents=agents,
        display_names={"agent-b": "Agent B"},
        output_mapping={"output": "files/output/"},
    )


@pytest.fixture
def sample_workflow_yaml() -> str:
    return """
workflow:
  id: "workflow-1"
  name: "Workflow 1"
  description: "Sample workflow"
metadata:
  default_model: "sonnet"
  artifacts_base_path: "files/"
stages:
  - id: "stage-1"
    name: "Stage 1"
    agent_type: "agent-a"
agents:
  agent-a:
    description: "Agent A"
    tools: ["ToolA"]
"""


@pytest.fixture
def registry(tmp_path: Any) -> WorkflowRegistry:
    return WorkflowRegistry(workflows_dir=tmp_path)


@pytest.fixture
def fake_hooks() -> DummyHooks:
    return DummyHooks()


@pytest.fixture
def session_manager() -> SessionManager:
    return SessionManager()


@pytest_asyncio.fixture
async def api_registry(workflow_definition: WorkflowDefinition, workflow_definition_alt: WorkflowDefinition) -> WorkflowRegistry:
    registry = WorkflowRegistry()
    registry.register_workflow(workflow_definition)
    registry.register_workflow(workflow_definition_alt)
    return registry


@pytest_asyncio.fixture
async def api_sessions(session_manager: SessionManager) -> SessionManager:
    session = await session_manager.create_session("session-1")
    session.workflow_id = "workflow-1"
    session.status = SessionStatus.IDLE
    session.artifacts = ["files/output/result.txt"]
    return session_manager


@pytest_asyncio.fixture
async def api_app(api_registry: WorkflowRegistry, api_sessions: SessionManager) -> FastAPI:
    # Lazy import to avoid circular dependency issues
    from backend.api.routes import workflows as workflows_routes

    app = FastAPI()
    app.include_router(workflows_routes.router)
    app.include_router(workflows_routes.sessions_router)
    app.dependency_overrides[workflows_routes.get_registry] = lambda: api_registry
    app.dependency_overrides[workflows_routes.get_sessions] = lambda: api_sessions
    return app


@pytest_asyncio.fixture
async def api_client(api_app: FastAPI) -> AsyncClient:
    transport = ASGITransport(app=api_app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
