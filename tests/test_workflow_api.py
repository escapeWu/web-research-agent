import pytest

from backend.core.session_manager import SessionStatus


@pytest.mark.asyncio
async def test_list_workflows(api_client) -> None:
    response = await api_client.get("/api/workflows")
    assert response.status_code == 200
    data = response.json()
    assert any(item["id"] == "workflow-1" for item in data)


@pytest.mark.asyncio
async def test_get_workflow_not_found(api_client) -> None:
    response = await api_client.get("/api/workflows/missing")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_clone_workflow(api_client, api_registry) -> None:
    response = await api_client.post("/api/workflows/workflow-1/clone", params={"new_id": "workflow-3"})
    assert response.status_code == 200
    assert api_registry.get_workflow("workflow-3").name.endswith("(Clone)")


@pytest.mark.asyncio
async def test_delete_workflow(api_client, api_registry) -> None:
    response = await api_client.delete("/api/workflows/workflow-2")
    assert response.status_code == 200
    assert api_registry.get_workflow_or_none("workflow-2") is None


@pytest.mark.asyncio
async def test_refresh_workflows(api_client, api_registry, monkeypatch) -> None:
    called = {"count": 0}

    async def _refresh_stub():
        called["count"] += 1

    monkeypatch.setattr(api_registry, "refresh_cache", _refresh_stub)

    response = await api_client.post("/api/workflows/refresh")
    assert response.status_code == 200
    assert called["count"] == 1


@pytest.mark.asyncio
async def test_switch_workflow_abort(api_client, api_sessions) -> None:
    response = await api_client.post(
        "/api/sessions/session-1/switch-workflow",
        json={"workflow_id": "workflow-2", "mode": "abort"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["previous_workflow"] == "workflow-1"
    assert data["new_workflow"] == "workflow-2"
    session = await api_sessions.get_session("session-1")
    assert session.workflow_id == "workflow-2"
    assert session.artifacts == []


@pytest.mark.asyncio
async def test_switch_workflow_complete_stage(api_client, api_sessions) -> None:
    response = await api_client.post(
        "/api/sessions/session-1/switch-workflow",
        json={"workflow_id": "workflow-2", "mode": "complete_stage"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["preserved_artifacts"] == ["files/output/result.txt"]
    session = await api_sessions.get_session("session-1")
    assert session.switch_pending is True
    assert session.switch_target == "workflow-2"
    assert session.status == SessionStatus.SWITCHING
    assert session.workflow_id == "workflow-1"


@pytest.mark.asyncio
async def test_switch_workflow_force(api_client, api_sessions) -> None:
    response = await api_client.post(
        "/api/sessions/session-1/switch-workflow",
        json={"workflow_id": "workflow-2", "mode": "force"},
    )

    assert response.status_code == 200
    session = await api_sessions.get_session("session-1")
    assert session.workflow_id == "workflow-2"
    assert session.artifacts == ["files/output/result.txt"]


@pytest.mark.asyncio
async def test_get_workflow_status(api_client, api_sessions) -> None:
    session = await api_sessions.get_session("session-1")
    session.current_stage_id = "stage-1"
    session.completed_stages = ["stage-0"]

    response = await api_client.get("/api/sessions/session-1/workflow-status")
    assert response.status_code == 200
    data = response.json()
    assert data["workflow_id"] == session.workflow_id
    assert data["current_stage_id"] == "stage-1"


@pytest.mark.asyncio
async def test_cancel_workflow(api_client, api_sessions) -> None:
    response = await api_client.post("/api/sessions/session-1/cancel")
    assert response.status_code == 200
    session = await api_sessions.get_session("session-1")
    assert session.status == SessionStatus.IDLE
