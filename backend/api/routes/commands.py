"""Commands API routes."""

from fastapi import APIRouter
from backend.models.schemas import CommandInfo, CommandListResponse

router = APIRouter(prefix="/commands", tags=["commands"])


# Available commands for the research agent
COMMANDS = [
    CommandInfo(
        name="research",
        description="Start a comprehensive research task on any topic. The agent will spawn multiple researchers, a data analyst, and a report writer.",
        usage="/research quantum computing trends"
    ),
    CommandInfo(
        name="status",
        description="Check the current status of running subagents and tasks.",
        usage="/status"
    ),
    CommandInfo(
        name="cancel",
        description="Cancel the current research task.",
        usage="/cancel"
    ),
    CommandInfo(
        name="help",
        description="Show available commands and usage information.",
        usage="/help"
    ),
]


@router.get("/list", response_model=CommandListResponse)
async def list_commands():
    """Get the list of available commands."""
    return CommandListResponse(commands=COMMANDS)


@router.get("/{command_name}")
async def get_command(command_name: str):
    """Get details about a specific command."""
    for cmd in COMMANDS:
        if cmd.name == command_name:
            return cmd
    return {"error": f"Command '{command_name}' not found"}
