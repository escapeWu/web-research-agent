from datetime import datetime, timedelta

import pytest

from backend.agent.workflow.exceptions import WorkflowNotFoundError, WorkflowValidationError
from backend.agent.workflow.registry import WorkflowRegistry


@pytest.mark.asyncio
async def test_load_from_file_success(registry: WorkflowRegistry, sample_workflow_yaml: str, tmp_path) -> None:
    path = tmp_path / "workflow.yaml"
    path.write_text(sample_workflow_yaml, encoding="utf-8")

    workflow = await registry.load_from_file(path)

    assert workflow.id == "workflow-1"
    assert registry.get_workflow("workflow-1").name == "Workflow 1"


@pytest.mark.asyncio
async def test_load_from_file_missing_raises(registry: WorkflowRegistry, tmp_path) -> None:
    missing_path = tmp_path / "missing.yaml"
    with pytest.raises(WorkflowNotFoundError):
        await registry.load_from_file(missing_path)


@pytest.mark.asyncio
async def test_load_from_file_invalid_yaml(registry: WorkflowRegistry, tmp_path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text("workflow: [", encoding="utf-8")

    with pytest.raises(WorkflowValidationError):
        await registry.load_from_file(path)


@pytest.mark.asyncio
async def test_load_from_file_missing_required_field(registry: WorkflowRegistry, tmp_path) -> None:
    path = tmp_path / "bad_field.yaml"
    path.write_text(
        """
workflow:
  id: "workflow-1"
stages:
  - id: "stage-1"
""",
        encoding="utf-8",
    )

    with pytest.raises(WorkflowValidationError):
        await registry.load_from_file(path)


@pytest.mark.asyncio
async def test_load_all_from_directory_sets_cache_time(sample_workflow_yaml: str, tmp_path) -> None:
    registry = WorkflowRegistry(workflows_dir=tmp_path)
    (tmp_path / "workflow.yaml").write_text(sample_workflow_yaml, encoding="utf-8")

    workflows = await registry.load_all_from_directory()

    assert len(workflows) == 1
    assert registry.is_cache_stale() is False


def test_is_cache_stale_logic(registry: WorkflowRegistry) -> None:
    registry._last_load_time = datetime.now() - timedelta(seconds=registry._cache_ttl + 1)
    assert registry.is_cache_stale() is True

    registry._last_load_time = datetime.now()
    assert registry.is_cache_stale() is False


@pytest.mark.asyncio
async def test_refresh_cache_clears_entries(registry: WorkflowRegistry, sample_workflow_yaml: str, tmp_path) -> None:
    path = tmp_path / "workflow.yaml"
    path.write_text(sample_workflow_yaml, encoding="utf-8")
    await registry.load_from_file(path)

    async def _load_all_stub():
        return []

    registry.load_all_from_directory = _load_all_stub

    await registry.refresh_cache()

    assert registry.list_workflows() == []


def test_get_display_name_default(registry: WorkflowRegistry) -> None:
    assert registry.get_display_name("researcher") == "RESEARCHER"
    assert registry.get_display_name("custom-agent") == "CUSTOM-AGENT"
