"""Repository layer for agent configuration CRUD operations."""

import logging
from typing import Optional, List
from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.db.models import AgentConfig, PromptTemplate

logger = logging.getLogger(__name__)


class AgentConfigRepository:
    """Repository for AgentConfig CRUD operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_all(self, active_only: bool = True) -> List[AgentConfig]:
        """Get all agent configurations."""
        query = select(AgentConfig).options(selectinload(AgentConfig.prompt_template))
        if active_only:
            query = query.where(AgentConfig.is_active == True)
        query = query.order_by(AgentConfig.name)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def get_by_id(self, agent_id: int) -> Optional[AgentConfig]:
        """Get agent configuration by ID."""
        query = (
            select(AgentConfig)
            .options(selectinload(AgentConfig.prompt_template))
            .where(AgentConfig.id == agent_id)
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_by_name(self, name: str) -> Optional[AgentConfig]:
        """Get agent configuration by name."""
        query = (
            select(AgentConfig)
            .options(selectinload(AgentConfig.prompt_template))
            .where(AgentConfig.name == name)
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def create(
        self,
        name: str,
        description: str,
        tools: List[str],
        model: str = "haiku",
        prompt_template_id: Optional[int] = None,
    ) -> AgentConfig:
        """Create a new agent configuration."""
        agent = AgentConfig(
            name=name,
            description=description,
            tools=tools,
            model=model,
            prompt_template_id=prompt_template_id,
            is_active=True,
        )
        self.session.add(agent)
        await self.session.commit()
        await self.session.refresh(agent)
        logger.info(f"Created agent config: {name}")
        return agent

    async def update(
        self,
        agent_id: int,
        **kwargs,
    ) -> Optional[AgentConfig]:
        """Update an agent configuration."""
        agent = await self.get_by_id(agent_id)
        if not agent:
            return None

        for key, value in kwargs.items():
            if hasattr(agent, key) and value is not None:
                setattr(agent, key, value)

        await self.session.commit()
        await self.session.refresh(agent)
        logger.info(f"Updated agent config: {agent.name}")
        return agent

    async def delete(self, agent_id: int, soft: bool = True) -> bool:
        """Delete an agent configuration (soft delete by default)."""
        agent = await self.get_by_id(agent_id)
        if not agent:
            return False

        if soft:
            agent.is_active = False
            await self.session.commit()
            logger.info(f"Soft deleted agent config: {agent.name}")
        else:
            await self.session.delete(agent)
            await self.session.commit()
            logger.info(f"Hard deleted agent config: {agent.name}")

        return True


class PromptTemplateRepository:
    """Repository for PromptTemplate CRUD operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_all(self, active_only: bool = True) -> List[PromptTemplate]:
        """Get all prompt templates."""
        query = select(PromptTemplate)
        if active_only:
            query = query.where(PromptTemplate.is_active == True)
        query = query.order_by(PromptTemplate.agent_type, PromptTemplate.name)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def get_by_id(self, template_id: int) -> Optional[PromptTemplate]:
        """Get prompt template by ID."""
        query = select(PromptTemplate).where(PromptTemplate.id == template_id)
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_by_name(self, name: str) -> Optional[PromptTemplate]:
        """Get prompt template by name."""
        query = select(PromptTemplate).where(PromptTemplate.name == name)
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_by_agent_type(self, agent_type: str) -> List[PromptTemplate]:
        """Get all prompt templates for an agent type."""
        query = (
            select(PromptTemplate)
            .where(PromptTemplate.agent_type == agent_type)
            .where(PromptTemplate.is_active == True)
            .order_by(PromptTemplate.version.desc())
        )
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def create(
        self,
        name: str,
        content: str,
        agent_type: str,
        version: int = 1,
    ) -> PromptTemplate:
        """Create a new prompt template."""
        template = PromptTemplate(
            name=name,
            content=content,
            agent_type=agent_type,
            version=version,
            is_active=True,
        )
        self.session.add(template)
        await self.session.commit()
        await self.session.refresh(template)
        logger.info(f"Created prompt template: {name}")
        return template

    async def update(
        self,
        template_id: int,
        **kwargs,
    ) -> Optional[PromptTemplate]:
        """Update a prompt template."""
        template = await self.get_by_id(template_id)
        if not template:
            return None

        for key, value in kwargs.items():
            if hasattr(template, key) and value is not None:
                setattr(template, key, value)

        await self.session.commit()
        await self.session.refresh(template)
        logger.info(f"Updated prompt template: {template.name}")
        return template

    async def delete(self, template_id: int, soft: bool = True) -> bool:
        """Delete a prompt template (soft delete by default)."""
        template = await self.get_by_id(template_id)
        if not template:
            return False

        if soft:
            template.is_active = False
            await self.session.commit()
            logger.info(f"Soft deleted prompt template: {template.name}")
        else:
            await self.session.delete(template)
            await self.session.commit()
            logger.info(f"Hard deleted prompt template: {template.name}")

        return True
