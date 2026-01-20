"""Enhanced logging configuration with improved readability."""

import logging
import sys
from typing import Optional
from datetime import datetime


# ANSI color codes for terminal output
class Colors:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"

    # Foreground colors
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"
    GRAY = "\033[90m"

    # Background colors
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"
    BG_BLUE = "\033[44m"


# Module name mappings for shorter display
MODULE_ALIASES = {
    "backend.agent.research_agent": "Agent",
    "backend.api.websocket": "WS",
    "backend.api.routes.chat": "Chat",
    "backend.api.routes.commands": "Cmd",
    "backend.core.session_manager": "Session",
    "backend.core.event_bus": "EventBus",
    "backend.agent.hooks.realtime_hooks": "Hooks",
    "backend.main": "Main",
    "uvicorn.access": "HTTP",
    "uvicorn.error": "Server",
}

# Event type icons
EVENT_ICONS = {
    "tool_start": "🔧",
    "tool_complete": "✅",
    "subagent_spawn": "🚀",
    "subagent_complete": "🏁",
    "text_delta": "💬",
    "message_complete": "📨",
    "error": "❌",
    "message_received": "📥",
}

# Message type icons
MSG_TYPE_ICONS = {
    "UserMessage": "👤",
    "AssistantMessage": "🤖",
    "ToolUseBlock": "🔧",
    "TextBlock": "📝",
}


class PrettyFormatter(logging.Formatter):
    """Custom formatter with colors, icons, and structured output."""

    LEVEL_FORMATS = {
        logging.DEBUG: (Colors.GRAY, "DBG"),
        logging.INFO: (Colors.GREEN, "INF"),
        logging.WARNING: (Colors.YELLOW, "WRN"),
        logging.ERROR: (Colors.RED, "ERR"),
        logging.CRITICAL: (Colors.BG_RED + Colors.WHITE, "CRT"),
    }

    def __init__(self, use_colors: bool = True):
        super().__init__()
        self.use_colors = use_colors
        self._last_session_id: Optional[str] = None
        self._message_count = 0

    def format(self, record: logging.LogRecord) -> str:
        # Get level formatting
        color, level_short = self.LEVEL_FORMATS.get(
            record.levelno, (Colors.WHITE, "???")
        )

        # Get module alias
        module = MODULE_ALIASES.get(record.name, record.name.split(".")[-1])

        # Format timestamp (shorter)
        timestamp = datetime.fromtimestamp(record.created).strftime("%H:%M:%S.%f")[:-3]

        # Process message for better readability
        message = self._enhance_message(record.getMessage(), module)

        if self.use_colors:
            # Colored output
            level_str = f"{color}{level_short}{Colors.RESET}"
            module_str = f"{Colors.CYAN}{module:8}{Colors.RESET}"
            time_str = f"{Colors.DIM}{timestamp}{Colors.RESET}"

            return f"{time_str} {level_str} {module_str} {message}"
        else:
            # Plain output
            return f"{timestamp} {level_short} {module:8} {message}"

    def _enhance_message(self, message: str, module: str) -> str:
        """Enhance log messages with icons and better formatting."""

        # WebSocket events
        if "[WS]" in message:
            message = message.replace("[WS] ", "")

            # Add event icons
            for event_type, icon in EVENT_ICONS.items():
                if event_type in message:
                    message = f"{icon} {message}"
                    break

            # Simplify session IDs
            if "session" in message.lower():
                message = self._shorten_session_id(message)

        # Agent messages
        elif module == "Agent":
            # Message types
            if "Received message type:" in message:
                msg_type = message.split(":")[-1].strip()
                icon = MSG_TYPE_ICONS.get(msg_type, "📦")
                message = f"{icon} ← {msg_type}"

            # Block types
            elif "Block type:" in message:
                block_type = message.split(":")[-1].strip()
                icon = MSG_TYPE_ICONS.get(block_type, "📦")
                message = f"  └─ {icon} {block_type}"

            # Processing blocks
            elif "Processing message with" in message:
                count = message.split()[3]
                message = f"  ├─ Processing {count} block(s)"

        # Hooks events
        elif module == "Hooks":
            if "Subagent spawned:" in message:
                parts = message.replace("Subagent spawned: ", "").split(" - ")
                if len(parts) >= 2:
                    message = f"🚀 Spawned [{parts[0]}] {parts[1]}"
            elif "Publishing text_delta:" in message:
                text = message.replace("Publishing text_delta: ", "")
                if len(text) > 60:
                    text = text[:60] + "..."
                message = f"💬 Delta: \"{text}\""

        # EventBus
        elif module == "EventBus":
            if "Publishing" in message:
                message = self._shorten_session_id(message)
                parts = message.split()
                if len(parts) >= 2:
                    event_type = parts[1]
                    icon = EVENT_ICONS.get(event_type, "📤")
                    message = f"{icon} {message}"

        # SSE events
        elif "[SSE]" in message:
            message = message.replace("[SSE] ", "📡 ")
            message = self._shorten_session_id(message)

        return message

    def _shorten_session_id(self, message: str) -> str:
        """Shorten session IDs in messages for readability."""
        import re
        # Match patterns like "8e5a01ab..." or full UUIDs
        pattern = r'([a-f0-9]{8})[a-f0-9-]*\.{3}|([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})'

        def replacer(match):
            short_id = match.group(1) or match.group(2)[:8]
            return f"[{short_id}]"

        return re.sub(pattern, replacer, message)


class AgentActivityFilter(logging.Filter):
    """Filter to reduce noise from repetitive agent messages."""

    def __init__(self):
        super().__init__()
        self._last_message_type = None
        self._repeat_count = 0

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()

        # Skip very verbose messages in INFO level
        if record.levelno == logging.INFO:
            # Skip repetitive UserMessage logs (keep first one)
            if "Received message type: UserMessage" in msg:
                if self._last_message_type == "UserMessage":
                    self._repeat_count += 1
                    return False
                self._last_message_type = "UserMessage"
                self._repeat_count = 0
            elif "Received message type:" in msg:
                self._last_message_type = msg.split(":")[-1].strip()
                self._repeat_count = 0

        return True


def setup_logging(
    level: int = logging.INFO,
    use_colors: bool = True,
    log_file: Optional[str] = None
) -> None:
    """
    Configure enhanced logging for the application.

    Args:
        level: Logging level (default: INFO)
        use_colors: Whether to use colored output (default: True)
        log_file: Optional file path for logging
    """
    # Create root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # Clear existing handlers
    root_logger.handlers.clear()

    # Console handler with pretty formatting
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(PrettyFormatter(use_colors=use_colors))
    console_handler.addFilter(AgentActivityFilter())
    root_logger.addHandler(console_handler)

    # Optional file handler (without colors)
    if log_file:
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(level)
        file_handler.setFormatter(PrettyFormatter(use_colors=False))
        root_logger.addHandler(file_handler)

    # Reduce noise from third-party libraries
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("asyncio").setLevel(logging.WARNING)
    logging.getLogger("websockets").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Get a logger with the specified name."""
    return logging.getLogger(name)
