"""Configuration management for the backend."""

import os
from pathlib import Path

# Optionally load .env as fallback (won't override existing env vars)
try:
    from dotenv import load_dotenv
    load_dotenv(override=False)
except ImportError:
    pass

# Base paths
BASE_DIR = Path(__file__).parent.parent
PROMPTS_DIR = Path(__file__).parent / "agent" / "prompts"
FILES_DIR = BASE_DIR / "files"
LOGS_DIR = BASE_DIR / "logs"

# Ensure directories exist
FILES_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)
(FILES_DIR / "research_notes").mkdir(exist_ok=True)
(FILES_DIR / "charts").mkdir(exist_ok=True)
(FILES_DIR / "data").mkdir(exist_ok=True)
(FILES_DIR / "reports").mkdir(exist_ok=True)
(FILES_DIR / "artifacts").mkdir(exist_ok=True)  # For packaged research artifacts (zip)

# API Configuration
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",")

# Agent Configuration - read directly from system environment
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "haiku")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")


def check_api_key() -> bool:
    """Check if the Anthropic API key is configured in system environment."""
    return bool(ANTHROPIC_API_KEY)
