"""ORM models for agent configuration persistence."""

from datetime import datetime
from typing import Optional, List
from sqlalchemy import String, Text, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass


class PromptTemplate(Base):
    """Prompt template storage for agents."""

    __tablename__ = "prompt_templates"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    agent_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    version: Mapped[int] = mapped_column(default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationship
    agents: Mapped[List["AgentConfig"]] = relationship(
        "AgentConfig", back_populates="prompt_template"
    )

    def __repr__(self) -> str:
        return f"<PromptTemplate(name='{self.name}', agent_type='{self.agent_type}')>"


class AgentConfig(Base):
    """Agent configuration storage."""

    __tablename__ = "agent_configs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    tools: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    model: Mapped[str] = mapped_column(String(20), nullable=False, default="haiku")
    prompt_template_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("prompt_templates.id"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationship
    prompt_template: Mapped[Optional["PromptTemplate"]] = relationship(
        "PromptTemplate", back_populates="agents"
    )

    def __repr__(self) -> str:
        return f"<AgentConfig(name='{self.name}', model='{self.model}')>"
