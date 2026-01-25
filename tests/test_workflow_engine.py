import asyncio

import pytest

from backend.agent.workflow.engine import WorkflowEngine
from backend.agent.workflow.exceptions import WorkflowValidationError
from backend.agent.workflow.models import (
    AgentTypeConfig,
    ExecutionStatus,
    StageDefinition,
    StageState,
    StageStatus,
    WorkflowDefinition,
    WorkflowMetadata,
)


def _build_workflow(stages, agents=None) -> WorkflowDefinition:
    agents = agents or {
        "agent-a": AgentTypeConfig(
            name="agent-a",
            description="Agent A",
            tools=["ToolA"],
            model="haiku",
        )
    }
    return WorkflowDefinition(
        id="workflow-1",
        name="Workflow 1",
        description="Sample workflow",
        metadata=WorkflowMetadata(default_model="sonnet", artifacts_base_path="files/"),
        stages=stages,
        agents=agents,
    )


def test_build_stage_dag_valid(fake_hooks, session_manager) -> None:
    stages = [
        StageDefinition(id="stage-1", name="Stage 1", agent_type="agent-a"),
        StageDefinition(id="stage-2", name="Stage 2", agent_type="agent-a", depends_on=["stage-1"]),
    ]
    workflow = _build_workflow(stages)
    engine = WorkflowEngine(workflow, fake_hooks, "session-1", session_manager)

    dag = engine._build_stage_dag()

    assert dag.in_degree["stage-1"] == 0
    assert dag.in_degree["stage-2"] == 1
    assert dag.adjacency["stage-1"] == ["stage-2"]


def test_build_stage_dag_unknown_dependency(fake_hooks, session_manager) -> None:
    stages = [
        StageDefinition(id="stage-1", name="Stage 1", agent_type="agent-a", depends_on=["missing"]),
    ]
    workflow = _build_workflow(stages)
    engine = WorkflowEngine(workflow, fake_hooks, "session-1", session_manager)

    with pytest.raises(WorkflowValidationError):
        engine._build_stage_dag()


def test_build_stage_dag_cycle_detection(fake_hooks, session_manager) -> None:
    stages = [
        StageDefinition(id="stage-1", name="Stage 1", agent_type="agent-a", depends_on=["stage-2"]),
        StageDefinition(id="stage-2", name="Stage 2", agent_type="agent-a", depends_on=["stage-1"]),
    ]
    workflow = _build_workflow(stages)
    engine = WorkflowEngine(workflow, fake_hooks, "session-1", session_manager)

    with pytest.raises(WorkflowValidationError):
        engine._build_stage_dag()


@pytest.mark.asyncio
async def test_execute_empty_workflow(fake_hooks, session_manager) -> None:
    workflow = _build_workflow(stages=[], agents={})
    engine = WorkflowEngine(workflow, fake_hooks, "session-1", session_manager)

    result = await engine.execute("hello")

    assert result.success is True
    assert result.message == "Empty workflow - nothing to execute"


@pytest.mark.asyncio
async def test_execute_successful_workflow(fake_hooks, session_manager) -> None:
    stages = [StageDefinition(id="stage-1", name="Stage 1", agent_type="agent-a")]
    workflow = _build_workflow(stages)
    engine = WorkflowEngine(workflow, fake_hooks, "session-1", session_manager)

    result = await engine.execute("hello")

    assert result.success is True
    assert engine.stage_states["stage-1"].status == StageStatus.COMPLETED
    assert fake_hooks.spawned


@pytest.mark.asyncio
async def test_execute_stage_missing_agent(fake_hooks, session_manager) -> None:
    stage = StageDefinition(id="stage-1", name="Stage 1", agent_type="missing")
    workflow = _build_workflow(stages=[stage], agents={})
    engine = WorkflowEngine(workflow, fake_hooks, "session-1", session_manager)
    engine._stage_states["stage-1"] = StageState(stage_id="stage-1")

    success = await engine._execute_stage(stage, "hello", "prompt")

    assert success is False
    assert engine.stage_states["stage-1"].status == StageStatus.FAILED


@pytest.mark.asyncio
async def test_execute_stage_retries_on_exception(fake_hooks, session_manager) -> None:
    stage = StageDefinition(
        id="stage-1",
        name="Stage 1",
        agent_type="agent-a",
        retry_count=1,
    )
    workflow = _build_workflow(stages=[stage])
    engine = WorkflowEngine(workflow, fake_hooks, "session-1", session_manager)
    engine._stage_states["stage-1"] = StageState(stage_id="stage-1")

    calls = {"count": 0}

    async def _run_stage_agents_stub(*_args, **_kwargs):
        if calls["count"] == 0:
            calls["count"] += 1
            raise RuntimeError("boom")
        return None

    engine._run_stage_agents = _run_stage_agents_stub

    success = await engine._execute_stage(stage, "hello", "prompt")

    assert success is True
    assert engine.stage_states["stage-1"].retry_count == 1


@pytest.mark.asyncio
async def test_cancel_running_workflow(fake_hooks, session_manager) -> None:
    stages = [StageDefinition(id="stage-1", name="Stage 1", agent_type="agent-a")]
    workflow = _build_workflow(stages)
    engine = WorkflowEngine(workflow, fake_hooks, "session-1", session_manager)

    engine._status = ExecutionStatus.RUNNING
    long_task = asyncio.create_task(asyncio.sleep(10))
    engine._active_tasks["stage-1"] = long_task

    cancelled = await engine.cancel(reason="test")

    assert cancelled is True
    assert engine.status == ExecutionStatus.CANCELLED
    assert long_task.cancelled() or long_task.done()


def test_parse_parallelism(fake_hooks, session_manager) -> None:
    stages = [StageDefinition(id="stage-1", name="Stage 1", agent_type="agent-a", type="parallel")]
    workflow = _build_workflow(stages)
    engine = WorkflowEngine(workflow, fake_hooks, "session-1", session_manager)

    assert engine._parse_parallelism("2-4") == 3
    assert engine._parse_parallelism("3") == 3
    assert engine._parse_parallelism(None) == 1


def test_get_agent_definitions_loads_prompt(monkeypatch, tmp_path, fake_hooks, session_manager) -> None:
    prompt_path = tmp_path / "agent.txt"
    prompt_path.write_text("Prompt text", encoding="utf-8")

    # Mock PROMPTS_DIR in backend.config module
    monkeypatch.setattr("backend.config.PROMPTS_DIR", tmp_path)

    captured = {}

    class DummyAgentDefinition:
        def __init__(self, description, tools, prompt, model):
            captured["description"] = description
            captured["tools"] = tools
            captured["prompt"] = prompt
            captured["model"] = model

    monkeypatch.setattr("backend.agent.workflow.engine.AgentDefinition", DummyAgentDefinition)

    agents = {
        "agent-a": AgentTypeConfig(
            name="agent-a",
            description="Agent A",
            tools=["ToolA"],
            model="haiku",
            prompt_ref="prompts/agent.txt",
        )
    }
    workflow = _build_workflow([StageDefinition(id="stage-1", name="Stage 1", agent_type="agent-a")], agents=agents)
    engine = WorkflowEngine(workflow, fake_hooks, "session-1", session_manager)

    definitions = engine.get_agent_definitions()

    assert "agent-a" in definitions
    assert captured["prompt"] == "Prompt text"
