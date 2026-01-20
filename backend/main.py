"""FastAPI application entry point."""

import asyncio
import sys
from contextlib import asynccontextmanager

# Fix for Windows asyncio subprocess support
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import CORS_ORIGINS, check_api_key
from backend.api.routes.chat import router as chat_router
from backend.api.routes.commands import router as commands_router
from backend.api.routes.files import router as files_router
from backend.api.websocket import router as websocket_router
from backend.core.logging_config import setup_logging, get_logger

# Configure enhanced logging
setup_logging(use_colors=True)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info("Starting Research Agent Web Backend...")

    if not check_api_key():
        logger.warning("ANTHROPIC_API_KEY not set! API calls will fail.")
    else:
        logger.info("API key configured successfully.")

    yield

    # Shutdown
    logger.info("Shutting down Research Agent Web Backend...")


# Create FastAPI app
app = FastAPI(
    title="Research Agent API",
    description="Multi-agent research system with real-time WebSocket streaming",
    version="0.3.0",
    lifespan=lifespan,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(chat_router, prefix="/api")
app.include_router(commands_router, prefix="/api")
app.include_router(files_router, prefix="/api")
app.include_router(websocket_router, prefix="/api")


@app.get("/")
async def root():
    """Root endpoint - health check."""
    return {
        "status": "ok",
        "service": "Research Agent API",
        "version": "0.2.0",
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "api_key_configured": check_api_key(),
    }


if __name__ == "__main__":
    import uvicorn
    from backend.config import API_HOST, API_PORT

    uvicorn.run(
        "backend.main:app",
        host=API_HOST,
        port=API_PORT,
        reload=False,  # Disabled for Windows subprocess compatibility
    )
