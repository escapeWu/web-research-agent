"""Workflow management API routes."""

from typing import List, Optional, Literal
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from backend.agent.workflow import (
    WorkflowRegistry,
    WorkflowDefinition,
    get_workflow_registry,
    WorkflowNotFoundError,
    WorkflowValidationError,
)
from backend.core.session_manager import get_session_manager, SessionManager, SessionStatus

router = APIRouter(prefix="/api/workflows", tags=["workflows"])


# ==================== Request/Response Models ====================


class WorkflowSummary(BaseModel):
    """Workflow summary for listing."""
    id: str
    name: str
    description: str
    version: str
    stage_count: int
    agent_types: List[str]


class WorkflowCreateRequest(BaseModel):
    """Request to create a new workflow."""
    yaml_content: str = Field(..., description="YAML workflow definition")


class WorkflowSwitchRequest(BaseModel):
    """Request to switch workflow."""
    workflow_id: str = Field(..., description="Target workflow ID")
    mode: Literal["abort", "complete_stage", "force"] = Field(
        default="abort",
        description="Switch mode: abort, complete_stage, or force"
    )


class WorkflowSwitchResponse(BaseModel):
    """Response from workflow switch."""
    success: bool
    previous_workflow: Optional[str]
    new_workflow: str
    preserved_artifacts: List[str] = []


# ==================== Dependencies ====================


def get_registry() -> WorkflowRegistry:
    """Get workflow registry dependency."""
    return get_workflow_registry()


def get_sessions() -> SessionManager:
    """Get session manager dependency."""
    return get_session_manager()


# ==================== Workflow CRUD Endpoints ====================


@router.get("", response_model=List[WorkflowSummary])
async def list_workflows(registry: WorkflowRegistry = Depends(get_registry)):
    """List all available workflows."""
    return registry.list_workflows()


@router.get("/{workflow_id}")
async def get_workflow(
    workflow_id: str,
    registry: WorkflowRegistry = Depends(get_registry)
):
    """Get workflow details by ID."""
    try:
        workflow = registry.get_workflow(workflow_id)
        return workflow.to_dict()
    except WorkflowNotFoundError:
        raise HTTPException(status_code=404, detail=f"Workflow not found: {workflow_id}")


@router.post("/{workflow_id}/clone")
async def clone_workflow(
    workflow_id: str,
    new_id: str,
    registry: WorkflowRegistry = Depends(get_registry)
):
    """Clone an existing workflow with a new ID."""
    try:
        original = registry.get_workflow(workflow_id)

        # Create a copy with new ID
        cloned = WorkflowDefinition(
            id=new_id,
            name=f"{original.name} (Clone)",
            description=original.description,
            version="1.0.0",
            metadata=original.metadata,
            stages=original.stages.copy(),
            agents=original.agents.copy(),
            display_names=original.display_names.copy(),
            output_mapping=original.output_mapping.copy(),
        )

        registry.register_workflow(cloned)
        return {"success": True, "workflow_id": new_id}

    except WorkflowNotFoundError:
        raise HTTPException(status_code=404, detail=f"Workflow not found: {workflow_id}")


@router.delete("/{workflow_id}")
async def delete_workflow(
    workflow_id: str,
    registry: WorkflowRegistry = Depends(get_registry)
):
    """Delete a workflow."""
    if registry.unregister_workflow(workflow_id):
        return {"success": True}
    raise HTTPException(status_code=404, detail=f"Workflow not found: {workflow_id}")


@router.post("/refresh")
async def refresh_workflows(registry: WorkflowRegistry = Depends(get_registry)):
    """Refresh workflow cache from files."""
    await registry.refresh_cache()
    workflows = registry.list_workflows()
    return {"success": True, "count": len(workflows)}


# ==================== Session Workflow Endpoints ====================


sessions_router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@sessions_router.post("/{session_id}/switch-workflow", response_model=WorkflowSwitchResponse)
async def switch_workflow(
    session_id: str,
    request: WorkflowSwitchRequest,
    registry: WorkflowRegistry = Depends(get_registry),
    sessions: SessionManager = Depends(get_sessions)
):
    """
    Switch a session's workflow.

    Modes:
    - abort: Immediately abort current execution
    - complete_stage: Wait for current stage to complete
    - force: Abort but preserve artifacts
    """
    # Get session
    session = await sessions.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")

    # Validate target workflow exists
    try:
        new_workflow = registry.get_workflow(request.workflow_id)
    except WorkflowNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=f"Target workflow not found: {request.workflow_id}"
        )

    previous_workflow = session.workflow_id
    preserve_artifacts = request.mode in ("complete_stage", "force")

    # Handle based on mode
    if request.mode == "abort":
        # Immediately clear and switch
        await sessions.clear_active_subagents(session_id)
        await sessions.reset_workflow(session_id, request.workflow_id, preserve_artifacts=False)

    elif request.mode == "complete_stage":
        # Mark as pending switch (workflow engine will handle completion)
        await sessions.mark_switch_pending(session_id, request.workflow_id, request.mode)
        # The actual switch happens when the current stage completes

    elif request.mode == "force":
        # Abort but preserve artifacts
        await sessions.clear_active_subagents(session_id)
        await sessions.reset_workflow(session_id, request.workflow_id, preserve_artifacts=True)

    # Get preserved artifacts if applicable
    preserved = []
    if preserve_artifacts:
        preserved = await sessions.get_artifacts(session_id)

    return WorkflowSwitchResponse(
        success=True,
        previous_workflow=previous_workflow,
        new_workflow=request.workflow_id,
        preserved_artifacts=preserved
    )


@sessions_router.get("/{session_id}/workflow-status")
async def get_workflow_status(
    session_id: str,
    sessions: SessionManager = Depends(get_sessions)
):
    """Get workflow execution status for a session."""
    session = await sessions.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")

    return {
        "session_id": session_id,
        "workflow_id": session.workflow_id,
        "status": session.status.value,
        "current_stage_id": session.current_stage_id,
        "completed_stages": session.completed_stages,
        "active_subagents": [
            {
                "subagent_id": s.subagent_id,
                "subagent_type": s.subagent_type,
                "stage_id": s.stage_id,
                "is_active": s.is_active,
            }
            for s in session.active_subagents.values()
        ],
        "artifacts": session.artifacts,
        "switch_pending": session.switch_pending,
        "switch_target": session.switch_target,
    }


@sessions_router.post("/{session_id}/cancel")
async def cancel_workflow(
    session_id: str,
    sessions: SessionManager = Depends(get_sessions)
):
    """Cancel workflow execution for a session."""
    session = await sessions.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")

    # Update status
    await sessions.update_status(session_id, SessionStatus.CANCELLING)

    # Cancel the task
    await sessions.cancel_task(session_id)

    # Clear active subagents
    await sessions.clear_active_subagents(session_id)

    # Update final status
    await sessions.update_status(session_id, SessionStatus.IDLE)

    return {"success": True, "session_id": session_id}
