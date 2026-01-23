"""Database initialization with default seed data."""

import logging
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.config import engine, AsyncSessionLocal
from backend.db.models import Base, AgentConfig, PromptTemplate

logger = logging.getLogger(__name__)

# Default agent configurations matching the original hardcoded values
DEFAULT_AGENTS = [
    {
        "name": "researcher",
        "description": (
            "Use this agent when you need to gather research information on any topic. "
            "The researcher uses web search to find relevant information, articles, and sources "
            "from across the internet. Writes research findings to files/research_notes/ "
            "for later use by report writers. Ideal for complex research tasks "
            "that require deep searching and cross-referencing."
        ),
        "tools": ["WebSearch", "Write"],
        "model": "haiku",
    },
    {
        "name": "data-analyst",
        "description": (
            "Use this agent AFTER researchers have completed their work to generate quantitative "
            "analysis and visualizations. The data-analyst reads research notes from files/research_notes/, "
            "extracts numerical data (percentages, rankings, trends, comparisons), and generates "
            "charts using Python/matplotlib via Bash. Saves charts to files/charts/ and writes "
            "a data summary to files/data/. Use this before the report-writer to add visual insights."
        ),
        "tools": ["Glob", "Read", "Bash", "Write"],
        "model": "haiku",
    },
    {
        "name": "report-writer",
        "description": (
            "Use this agent when you need to create a formal research report document. "
            "The report-writer reads research findings from files/research_notes/, data analysis "
            "from files/data/, and charts from files/charts/, then synthesizes them into clear, "
            "concise, professionally formatted PDF reports in files/reports/ using reportlab. "
            "Ideal for creating structured documents with proper citations, data, and embedded visuals. "
            "Does NOT conduct web searches - only reads existing research notes and creates PDF reports."
        ),
        "tools": ["Skill", "Write", "Glob", "Read", "Bash"],
        "model": "haiku",
    },
]

# Prompt template file mapping
PROMPT_FILES = {
    "researcher": "researcher.txt",
    "data_analyst": "data_analyst.txt",
    "report_writer": "report_writer.txt",
    "lead_agent": "lead_agent.txt",
}


def load_prompt_from_file(filename: str) -> str:
    """Load prompt content from file."""
    prompts_dir = Path(__file__).parent.parent / "agent" / "prompts"
    prompt_path = prompts_dir / filename
    if prompt_path.exists():
        with open(prompt_path, "r", encoding="utf-8") as f:
            return f.read().strip()
    return ""


async def init_db():
    """Initialize database and create tables."""
    from sqlalchemy import text

    async with engine.begin() as conn:
        # Enable WAL mode for SQLite (use text() for raw SQL in SQLAlchemy 2.x)
        await conn.execute(text("PRAGMA journal_mode=WAL"))
        await conn.run_sync(Base.metadata.create_all)

    logger.info("Database tables created successfully")


async def seed_default_data():
    """Seed default agents and prompts if database is empty."""
    async with AsyncSessionLocal() as session:
        # Check if agents already exist
        result = await session.execute(select(AgentConfig).limit(1))
        if result.scalar_one_or_none() is not None:
            logger.info("Database already seeded, skipping")
            return

        logger.info("Seeding default data...")

        # Create prompt templates first
        prompt_templates = {}
        for agent_type, filename in PROMPT_FILES.items():
            content = load_prompt_from_file(filename)
            if content:
                template = PromptTemplate(
                    name=f"{agent_type}_default",
                    content=content,
                    agent_type=agent_type,
                    version=1,
                    is_active=True,
                )
                session.add(template)
                prompt_templates[agent_type] = template
                logger.info(f"Created prompt template: {agent_type}_default")

        await session.flush()  # Get IDs for templates

        # Create agent configurations
        for agent_data in DEFAULT_AGENTS:
            # Map agent name to prompt template key
            prompt_key = agent_data["name"].replace("-", "_")
            template = prompt_templates.get(prompt_key)

            agent = AgentConfig(
                name=agent_data["name"],
                description=agent_data["description"],
                tools=agent_data["tools"],
                model=agent_data["model"],
                prompt_template_id=template.id if template else None,
                is_active=True,
            )
            session.add(agent)
            logger.info(f"Created agent config: {agent_data['name']}")

        await session.commit()
        logger.info("Default data seeded successfully")


async def initialize_database():
    """Full database initialization: create tables and seed data."""
    await init_db()
    await seed_default_data()
