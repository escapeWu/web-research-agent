from backend.agent.workflow.models import (
    AgentTypeConfig,
    ExecutionResult,
    StageDefinition,
    StageState,
    StageStatus,
    SwitchResult,
    WorkflowDefinition,
    WorkflowMetadata,
)


def test_workflow_definition_helpers(workflow_definition: WorkflowDefinition) -> None:
    assert workflow_definition.get_stage("stage-1") is not None
    assert workflow_definition.get_stage("missing") is None
    assert workflow_definition.get_agent_config("agent-a") is not None
    assert workflow_definition.get_display_name("agent-a") == "Agent A"
    assert workflow_definition.get_display_name("unknown") == "UNKNOWN"
    assert workflow_definition.normalize_agent_type("Agent A") == "agent-a"
    assert workflow_definition.normalize_agent_type("AGENT_A") == "agent-a"


def test_workflow_definition_serialization(workflow_definition: WorkflowDefinition) -> None:
    data = workflow_definition.to_dict()
    summary = workflow_definition.to_summary()

    assert data["id"] == "workflow-1"
    assert data["metadata"]["default_model"] == "sonnet"
    assert data["stages"][0]["id"] == "stage-1"
    assert data["agents"]["agent-a"]["model"] == "haiku"
    assert summary["stage_count"] == 2
    assert "agent-a" in summary["agent_types"]


def test_stage_definition_to_dict() -> None:
    stage = StageDefinition(
        id="stage-1",
        name="Stage 1",
        agent_type="agent-a",
        type="parallel",
        depends_on=["stage-0"],
        parallelism="2-4",
        instructions="Run parallel",
        output_dir="output/",
        timeout=120,
        retry_count=1,
        failure_policy="retry",
    )
    data = stage.to_dict()
    assert data["type"] == "parallel"
    assert data["parallelism"] == "2-4"
    assert data["depends_on"] == ["stage-0"]


def test_agent_type_config_to_dict() -> None:
    agent = AgentTypeConfig(
        name="agent-a",
        description="Agent A",
        tools=["ToolA"],
        model="sonnet",
        prompt="Prompt",
        prompt_ref="prompts/agent.txt",
    )
    data = agent.to_dict()
    assert data["name"] == "agent-a"
    assert data["prompt_ref"] == "prompts/agent.txt"


def test_stage_state_to_dict() -> None:
    state = StageState(stage_id="stage-1", status=StageStatus.RUNNING)
    state.active_subagents.update({"sub-1", "sub-2"})
    state.completed_subagents.add("sub-0")
    state.artifacts.append("files/output.txt")
    data = state.to_dict()

    assert data["status"] == "running"
    assert "sub-1" in data["active_subagents"]
    assert data["artifacts"] == ["files/output.txt"]


def test_execution_result_to_dict() -> None:
    result = ExecutionResult(
        success=True,
        message="Done",
        stages_completed=2,
        stages_failed=0,
        completed_stages=["stage-1", "stage-2"],
    )
    data = result.to_dict()
    assert data["success"] is True
    assert data["stages_completed"] == 2


def test_switch_result_to_dict() -> None:
    workflow = WorkflowDefinition(
        id="workflow-2",
        name="Workflow 2",
        metadata=WorkflowMetadata(),
        stages=[],
        agents={},
    )
    result = SwitchResult(
        success=True,
        previous_workflow="workflow-1",
        new_workflow=workflow,
        preserved_artifacts=["files/output.txt"],
    )
    data = result.to_dict()
    assert data["new_workflow"] == "workflow-2"
    assert data["preserved_artifacts"] == ["files/output.txt"]
