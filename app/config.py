import os

from tinyasr_kit.downloads import default_model_dir
from tinyasr_kit.transcriber import default_threads


def _optional_int(name: str) -> int | None:
    return int(os.environ[name]) if os.getenv(name) else None


def _flag(name: str, default: bool) -> bool:
    return (os.getenv(name) or str(default)).lower() == "true"


def _list(name: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, "").split(",") if item.strip()]


class CONFIG:
    """Reads the environment variables for runtime configuration, with sensible defaults."""

    # Languages to recognize. Their models are loaded at startup, and automatic detection only chooses among them.
    # When unset, every language is available and models are downloaded and loaded on first use.
    LANGUAGES = _list("ASR_LANGUAGES")

    # Models are stored in $XDG_CACHE_HOME/tinyasr (~/.cache/tinyasr). tinyasr-kit also reads HF_ENDPOINT.
    MODEL_PATH = os.getenv("ASR_MODEL_PATH") or str(default_model_dir())

    CPU_THREADS = _optional_int("ASR_CPU_THREADS") or default_threads()

    # Beam width; 1 is greedy decoding. More is slightly more accurate for clear speech, but can lose whole sentences of
    # fast speech (https://github.com/dkaraush/tinyasr/issues/91).
    BEAM_SIZE = _optional_int("ASR_BEAM_SIZE") or 1

    # Split long transcripts into paragraphs
    PARAGRAPHS = _flag("ASR_PARAGRAPHS", True)

    # Models kept in memory at once (about 50 MB each); 0 means no limit
    MAX_LOADED_MODELS = int(os.getenv("ASR_MAX_LOADED_MODELS") or 4)

    # Seconds without requests after which a model is unloaded; 0 keeps models loaded
    MODEL_IDLE_TIMEOUT = int(os.getenv("MODEL_IDLE_TIMEOUT") or 0)

    # Optional API key. When set, requests must send it in the X-API-Key or Authorization header.
    API_KEY = os.getenv("API_KEY", "")

    # Subtitle output options
    SUBTITLE_MAX_LINE_WIDTH = _optional_int("SUBTITLE_MAX_LINE_WIDTH")
    SUBTITLE_MAX_LINE_COUNT = _optional_int("SUBTITLE_MAX_LINE_COUNT")
    SUBTITLE_HIGHLIGHT_WORDS = _flag("SUBTITLE_HIGHLIGHT_WORDS", False)

    MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB") or 0)
    MAX_PENDING_REQUESTS = int(os.getenv("MAX_PENDING_REQUESTS") or 0)

    # Model Context Protocol server at /mcp
    MCP_ENABLED = _flag("MCP_ENABLED", True)
    # Let MCP clients pass URLs that point to private or local network addresses
    MCP_ALLOW_PRIVATE_URLS = _flag("MCP_ALLOW_PRIVATE_URLS", False)

    CORS_ALLOW_ORIGINS = _list("CORS_ALLOW_ORIGINS")
    ROOT_PATH = os.getenv("ROOT_PATH", "").rstrip("/")

    LOG_LEVEL = (os.getenv("LOG_LEVEL") or "INFO").upper()
    if LOG_LEVEL not in {"DEBUG", "INFO", "WARNING", "ERROR"}:
        raise ValueError("Invalid LOG_LEVEL. Choose 'DEBUG', 'INFO', 'WARNING' or 'ERROR'.")
