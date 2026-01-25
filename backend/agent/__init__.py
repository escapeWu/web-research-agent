"""Agent module for research agent web backend.

Uses lazy imports to avoid circular dependency issues.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .research_agent import AgentManager

# Lazy import functions to avoid circular imports
def get_agent_manager() -> "AgentManager":
    """Get the global agent manager instance (lazy import)."""
    from .research_agent import get_agent_manager as _get_agent_manager
    return _get_agent_manager()


def get_AgentManager():
    """Get AgentManager class (lazy import)."""
    from .research_agent import AgentManager
    return AgentManager


__all__ = ["get_agent_manager", "get_AgentManager"]
