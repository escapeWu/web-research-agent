# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Multi-agent research system using Claude Agent SDK. Coordinates specialized subagents (researcher, data-analyst, report-writer) to research topics and generate PDF reports with data visualizations.

## Development Commands

```bash
# Backend (Python/FastAPI)
uv sync                              # Install dependencies
uv run python -m backend.main        # Start backend server (port 8000)

# Frontend (React/Vite)
cd frontend
pnpm install                         # Install dependencies
pnpm dev                             # Start dev server (port 5173)
pnpm build                           # Production build
pnpm lint                            # Run ESLint

# Environment
export ANTHROPIC_API_KEY="your-key"  # Required
```

## Architecture

### Backend (`backend/`)
- **main.py**: FastAPI entry point with CORS, routers, lifespan
- **agent/research_agent.py**: `AgentManager` - manages Claude SDK client, defines subagents, processes messages via hooks
- **agent/prompts/**: System prompts for lead_agent, researcher, data_analyst, report_writer
- **agent/hooks/**: Real-time hooks for tool tracking and WebSocket events
- **api/websocket.py**: WebSocket endpoint (`/api/ws/{session_id}`) for real-time streaming
- **api/routes/**: REST endpoints for chat, commands, files
- **core/session_manager.py**: Session state management
- **models/events.py**: Pydantic event types for WebSocket communication

### Frontend (`frontend/src/`)
- **stores/agentStore.ts**: Zustand store for agent state, WebSocket messages
- **hooks/useWebSocket.ts**: WebSocket connection hook
- **components/Chat/**: Chat UI components
- **components/Status/**: Agent status display

### Subagent Definitions (`backend/agent/research_agent.py`)
```python
agents = {
    "researcher": AgentDefinition(tools=["WebSearch", "Write"], model="haiku"),
    "data-analyst": AgentDefinition(tools=["Glob", "Read", "Bash", "Write"], model="haiku"),
    "report-writer": AgentDefinition(tools=["Skill", "Write", "Glob", "Read", "Bash"], model="haiku"),
}
```

Lead agent uses only `Task` tool to spawn subagents.

### Output Files
- `files/research_notes/` - Researcher markdown findings
- `files/data/` - Data analyst summaries
- `files/charts/` - PNG visualizations (matplotlib)
- `files/reports/` - Final PDF reports

### Skills (`.claude/skills/`)
- **pdf**: PDF creation skill used by report-writer
- **executive-briefing**: Executive summary generation

## Key Patterns

### Hook System
Pre/PostToolUse hooks track all tool calls with `parent_tool_use_id` to identify which subagent made each call.

### WebSocket Events
Backend streams events to frontend: `text_delta`, `tool_start`, `tool_end`, `subagent_spawn`, `message_complete`, `artifacts_ready`.

### Windows Compatibility
Uses `WindowsProactorEventLoopPolicy` for asyncio subprocess support.
