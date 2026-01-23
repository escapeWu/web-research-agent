# OpenSpec Project Configuration

## Project: Multi-Agent Research System

### Overview
Multi-agent research system using Claude Agent SDK. Coordinates specialized subagents (researcher, data-analyst, report-writer) to research topics and generate PDF reports with data visualizations.

### Architecture Domains

#### Backend (`backend/`)
- FastAPI application with WebSocket real-time streaming
- Agent management via Claude SDK
- Subagent coordination with hooks system

#### Frontend (`frontend/`)
- React/Vite application
- Zustand state management
- Real-time WebSocket updates

#### Agents
| Agent | Tools | Purpose |
|-------|-------|---------|
| Lead Agent | `Task` | Coordinates research, delegates to subagents |
| Researcher | `WebSearch`, `Write` | Gathers information from the web |
| Data Analyst | `Glob`, `Read`, `Bash`, `Write` | Extracts metrics, generates charts |
| Report Writer | `Skill`, `Write`, `Glob`, `Read`, `Bash` | Creates PDF reports with embedded visuals |

### Output Directories
- `files/research_notes/` - Researcher markdown findings
- `files/data/` - Data analyst summaries
- `files/charts/` - PNG visualizations (matplotlib)
- `files/reports/` - Final PDF reports

### Development Commands
```bash
# Backend
uv sync
uv run python -m backend.main

# Frontend
cd frontend && pnpm install && pnpm dev
```

### Constraints
- Windows compatibility required (asyncio ProactorEventLoop)
- WebSocket real-time streaming for all agent events
- Subagent tool calls tracked with `parent_tool_use_id`
