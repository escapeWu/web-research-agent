# Multi-Agent Research System

A multi-agent research system that coordinates specialized subagents to research any topic and generate comprehensive PDF reports with data visualizations.

## Features

- **Multi-Agent Orchestration**: Lead agent coordinates specialized subagents in parallel
- **Real-time Web UI**: React frontend with WebSocket-based live streaming
- **Dynamic Agent Configuration**: Database-backed agent configs with REST API management
- **PDF Report Generation**: Professional reports with embedded charts using ReportLab
- **Data Visualization**: Matplotlib-generated charts and graphs

## Architecture

```
┌─────────────────┐     WebSocket      ┌──────────────────┐
│  Frontend       │◄──────────────────►│  Backend         │
│  (React/Vite)   │                    │  (FastAPI)       │
│  :5173          │     REST API       │  :8000           │
└─────────────────┘◄──────────────────►└──────────────────┘
                                              │
                                              ▼
                                       ┌──────────────────┐
                                       │  Claude SDK      │
                                       │  + Subagents     │
                                       └──────────────────┘
                                              │
                                              ▼
                                       ┌──────────────────┐
                                       │  SQLite DB       │
                                       │  (Agent Configs) │
                                       └──────────────────┘
```

## Quick Start

### Prerequisites

- Python 3.10+
- Node.js 18+
- pnpm
- uv (Python package manager)

### Environment Setup

```bash
export ANTHROPIC_API_KEY="your-api-key"
```

### Backend

```bash
# Install dependencies
uv sync

# Start server (port 8000)
uv run python -m backend.main
```

### Frontend

```bash
cd frontend

# Install dependencies
pnpm install

# Start dev server (port 5173)
pnpm dev
```

## How It Works

1. **Lead Agent** breaks your request into 2-4 subtopics
2. Spawns **Researcher** subagents in parallel to search the web
3. Each Researcher saves findings to `files/research_notes/`
4. Spawns **Data Analyst** to extract metrics and generate charts in `files/charts/`
5. Spawns **Report Writer** to create final PDF report in `files/reports/`

## Agents

| Agent | Tools | Purpose |
|-------|-------|---------|
| **Lead Agent** | `Task` | Coordinates research, delegates to subagents |
| **Researcher** | `WebSearch`, `Write` | Gathers information from the web |
| **Data Analyst** | `Glob`, `Read`, `Bash`, `Write` | Extracts metrics, generates charts |
| **Report Writer** | `Skill`, `Write`, `Glob`, `Read`, `Bash` | Creates PDF reports with embedded visuals |

## API Endpoints

### Chat & Research

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/chat` | Send research request |
| WS | `/api/ws/{session_id}` | Real-time streaming |

### Agent Configuration

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/config/agents` | List all agents |
| GET | `/api/config/agents/{name}` | Get agent by name |
| POST | `/api/config/agents` | Create agent |
| PUT | `/api/config/agents/{id}` | Update agent |
| DELETE | `/api/config/agents/{id}` | Delete agent |
| POST | `/api/config/refresh` | Reload runtime configs |

### Files & Artifacts

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/files/artifacts` | List generated files |
| GET | `/api/files/download/{path}` | Download file |

## Output Structure

```
files/
├── research_notes/     # Markdown files from researchers
├── data/               # Data summaries from analyst
├── charts/             # PNG visualizations
└── reports/            # Final PDF reports

data/
└── research_agent.db   # SQLite database (agent configs)
```

## Database

SQLite database at `data/research_agent.db` stores:
- `agent_configs` - Agent definitions (name, tools, model, description)
- `prompt_templates` - System prompts for each agent type

Agent configurations can be managed via the REST API without restarting the server.

## Example Queries

- "Research quantum computing developments"
- "What are current trends in renewable energy?"
- "Analyze the electric vehicle market"

## Development

```bash
# Backend
uv run python -m backend.main

# Frontend
cd frontend && pnpm dev

# Lint frontend
cd frontend && pnpm lint
```

## License

MIT
