"""FastAPI application entry point."""

import asyncio
import sys
from contextlib import asynccontextmanager

# Fix for Windows asyncio subprocess support
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from backend.config import CORS_ORIGINS, check_api_key
from backend.api.routes.chat import router as chat_router
from backend.api.routes.commands import router as commands_router
from backend.api.routes.files import router as files_router
from backend.api.routes.config import router as config_router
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

    # Initialize database
    try:
        from backend.db.init import initialize_database
        await initialize_database()
        logger.info("Database initialized successfully.")

        # Load agent configs from database
        from backend.agent.research_agent import get_agent_manager
        manager = get_agent_manager()
        await manager.load_configs_from_db()
    except Exception as e:
        logger.warning(f"Database initialization failed: {e}. Using default configs.")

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
app.include_router(config_router, prefix="/api")
app.include_router(websocket_router, prefix="/api")


# Exception handler: Map 422 validation errors to 400 (per API constraints spec)
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Convert Pydantic validation errors (422) to 400 Bad Request per spec."""
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "detail": exc.errors(),
            "body": exc.body if hasattr(exc, 'body') else None,
        },
    )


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
