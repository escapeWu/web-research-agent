"""Pydantic schemas for configuration API."""

from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, Field, field_validator
import re


class PromptTemplateBase(BaseModel):
    """Base schema for prompt templates."""
    name: str = Field(..., min_length=3, max_length=50)
    content: str = Field(..., min_length=1)
    agent_type: str = Field(..., min_length=3, max_length=50)
    version: int = Field(default=1, ge=1)


class PromptTemplateCreate(PromptTemplateBase):
    """Schema for creating a prompt template."""
    pass


class PromptTemplateUpdate(BaseModel):
    """Schema for updating a prompt template."""
    name: Optional[str] = Field(None, min_length=3, max_length=50)
    content: Optional[str] = Field(None, min_length=1)
    agent_type: Optional[str] = Field(None, min_length=3, max_length=50)
    version: Optional[int] = Field(None, ge=1)


class PromptTemplateResponse(PromptTemplateBase):
    """Schema for prompt template response."""
    id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AgentConfigBase(BaseModel):
    """Base schema for agent configurations."""
    name: str = Field(..., min_length=3, max_length=50)
    description: str = Field(..., min_length=10)
    tools: List[str] = Field(..., min_length=1)
    model: str = Field(default="haiku")

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Validate agent name: alphanumeric + hyphen only."""
        if not re.match(r"^[a-zA-Z0-9-]+$", v):
            raise ValueError("Name must contain only alphanumeric characters and hyphens")
        return v

    @field_validator("model")
    @classmethod
    def validate_model(cls, v: str) -> str:
        """Validate model: must be haiku, sonnet, or opus."""
        allowed = {"haiku", "sonnet", "opus"}
        if v not in allowed:
            raise ValueError(f"Model must be one of: {', '.join(allowed)}")
        return v

    @field_validator("tools")
    @classmethod
    def validate_tools(cls, v: List[str]) -> List[str]:
        """Validate tools: must be from allowed list."""
        allowed = {"WebSearch", "Write", "Read", "Glob", "Bash", "Skill", "Task"}
        invalid = set(v) - allowed
        if invalid:
            raise ValueError(f"Invalid tools: {invalid}. Allowed: {allowed}")
        return v


class AgentConfigCreate(AgentConfigBase):
    """Schema for creating an agent configuration."""
    prompt_template_id: Optional[int] = None


class AgentConfigUpdate(BaseModel):
    """Schema for updating an agent configuration."""
    name: Optional[str] = Field(None, min_length=3, max_length=50)
    description: Optional[str] = Field(None, min_length=10)
    tools: Optional[List[str]] = None
    model: Optional[str] = None
    prompt_template_id: Optional[int] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not re.match(r"^[a-zA-Z0-9-]+$", v):
            raise ValueError("Name must contain only alphanumeric characters and hyphens")
        return v

    @field_validator("model")
    @classmethod
    def validate_model(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            allowed = {"haiku", "sonnet", "opus"}
            if v not in allowed:
                raise ValueError(f"Model must be one of: {', '.join(allowed)}")
        return v

    @field_validator("tools")
    @classmethod
    def validate_tools(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is not None:
            allowed = {"WebSearch", "Write", "Read", "Glob", "Bash", "Skill", "Task"}
            invalid = set(v) - allowed
            if invalid:
                raise ValueError(f"Invalid tools: {invalid}. Allowed: {allowed}")
        return v


class AgentConfigResponse(AgentConfigBase):
    """Schema for agent configuration response."""
    id: int
    prompt_template_id: Optional[int]
    is_active: bool
    created_at: datetime
    updated_at: datetime
    prompt_template: Optional[PromptTemplateResponse] = None

    model_config = {"from_attributes": True}


class RefreshResponse(BaseModel):
    """Response for configuration refresh endpoint."""
    success: bool
    message: str
    agent_count: int
