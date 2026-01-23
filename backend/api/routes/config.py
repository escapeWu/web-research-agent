"""Configuration API endpoints for agent and prompt management."""

import logging
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.config import get_async_session
from backend.db.repository import AgentConfigRepository, PromptTemplateRepository
from backend.models.config_schemas import (
    AgentConfigCreate,
    AgentConfigUpdate,
    AgentConfigResponse,
    PromptTemplateCreate,
    PromptTemplateUpdate,
    PromptTemplateResponse,
    RefreshResponse,
)
from backend.agent.research_agent import get_agent_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/config", tags=["configuration"])


# ==================== Agent Config Endpoints ====================


@router.get("/agents", response_model=List[AgentConfigResponse])
async def list_agents(
    session: AsyncSession = Depends(get_async_session),
):
    """List all active agent configurations."""
    repo = AgentConfigRepository(session)
    agents = await repo.get_all()
    return agents


@router.get("/agents/{name}", response_model=AgentConfigResponse)
async def get_agent(
    name: str,
    session: AsyncSession = Depends(get_async_session),
):
    """Get agent configuration by name."""
    repo = AgentConfigRepository(session)
    agent = await repo.get_by_name(name)
    if not agent:
        raise HTTPException(status_code=404, detail=f"Agent '{name}' not found")
    return agent


@router.post("/agents", response_model=AgentConfigResponse, status_code=status.HTTP_201_CREATED)
async def create_agent(
    data: AgentConfigCreate,
    session: AsyncSession = Depends(get_async_session),
):
    """Create a new agent configuration."""
    repo = AgentConfigRepository(session)

    # Check for duplicate name
    existing = await repo.get_by_name(data.name)
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Agent with name '{data.name}' already exists"
        )

    agent = await repo.create(
        name=data.name,
        description=data.description,
        tools=data.tools,
        model=data.model,
        prompt_template_id=data.prompt_template_id,
    )
    logger.info(f"Created agent: {data.name}")
    return agent


@router.put("/agents/{agent_id}", response_model=AgentConfigResponse)
async def update_agent(
    agent_id: int,
    data: AgentConfigUpdate,
    session: AsyncSession = Depends(get_async_session),
):
    """Update an agent configuration."""
    repo = AgentConfigRepository(session)

    # Check if agent exists
    existing = await repo.get_by_id(agent_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Agent with id {agent_id} not found")

    # Check for name conflict if name is being changed
    if data.name and data.name != existing.name:
        name_conflict = await repo.get_by_name(data.name)
        if name_conflict:
            raise HTTPException(
                status_code=409,
                detail=f"Agent with name '{data.name}' already exists"
            )

    update_data = data.model_dump(exclude_unset=True)
    agent = await repo.update(agent_id, **update_data)
    logger.info(f"Updated agent: {agent.name}")
    return agent


@router.delete("/agents/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agent(
    agent_id: int,
    session: AsyncSession = Depends(get_async_session),
):
    """Soft delete an agent configuration."""
    repo = AgentConfigRepository(session)
    success = await repo.delete(agent_id, soft=True)
    if not success:
        raise HTTPException(status_code=404, detail=f"Agent with id {agent_id} not found")
    logger.info(f"Deleted agent: {agent_id}")


# ==================== Prompt Template Endpoints ====================


@router.get("/prompts", response_model=List[PromptTemplateResponse])
async def list_prompts(
    session: AsyncSession = Depends(get_async_session),
):
    """List all active prompt templates."""
    repo = PromptTemplateRepository(session)
    prompts = await repo.get_all()
    return prompts


@router.get("/prompts/{template_id}", response_model=PromptTemplateResponse)
async def get_prompt(
    template_id: int,
    session: AsyncSession = Depends(get_async_session),
):
    """Get prompt template by ID."""
    repo = PromptTemplateRepository(session)
    template = await repo.get_by_id(template_id)
    if not template:
        raise HTTPException(status_code=404, detail=f"Prompt template {template_id} not found")
    return template


@router.post("/prompts", response_model=PromptTemplateResponse, status_code=status.HTTP_201_CREATED)
async def create_prompt(
    data: PromptTemplateCreate,
    session: AsyncSession = Depends(get_async_session),
):
    """Create a new prompt template."""
    repo = PromptTemplateRepository(session)

    # Check for duplicate name
    existing = await repo.get_by_name(data.name)
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Prompt template with name '{data.name}' already exists"
        )

    template = await repo.create(
        name=data.name,
        content=data.content,
        agent_type=data.agent_type,
        version=data.version,
    )
    logger.info(f"Created prompt template: {data.name}")
    return template


@router.put("/prompts/{template_id}", response_model=PromptTemplateResponse)
async def update_prompt(
    template_id: int,
    data: PromptTemplateUpdate,
    session: AsyncSession = Depends(get_async_session),
):
    """Update a prompt template."""
    repo = PromptTemplateRepository(session)

    existing = await repo.get_by_id(template_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Prompt template {template_id} not found")

    update_data = data.model_dump(exclude_unset=True)
    template = await repo.update(template_id, **update_data)
    logger.info(f"Updated prompt template: {template.name}")
    return template


@router.delete("/prompts/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_prompt(
    template_id: int,
    session: AsyncSession = Depends(get_async_session),
):
    """Soft delete a prompt template."""
    repo = PromptTemplateRepository(session)
    success = await repo.delete(template_id, soft=True)
    if not success:
        raise HTTPException(status_code=404, detail=f"Prompt template {template_id} not found")
    logger.info(f"Deleted prompt template: {template_id}")


# ==================== Refresh Endpoint ====================


@router.post("/refresh", response_model=RefreshResponse)
async def refresh_configs():
    """Reload agent configurations from database."""
    manager = get_agent_manager()
    await manager.reload_configs()

    return RefreshResponse(
        success=True,
        message="Configurations reloaded successfully",
        agent_count=len(manager.agents),
    )
