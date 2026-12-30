"""Model Context Protocol server: at /mcp of the web service, or as a local server over stdio."""

import importlib.metadata
import logging
import time
from contextlib import asynccontextmanager, contextmanager
from threading import Thread
from typing import Annotated, Literal

import anyio.from_thread
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from tinyasr_kit import SAMPLE_RATE, DownloadError, UnsupportedLanguageError
from tinyasr_kit.languages import language_name

from app import service
from app.config import CONFIG
from app.remote_audio import open_audio
from app.results import build_result, format_result
from app.utils import load_audio

logger = logging.getLogger(__name__)

# Audio in data URIs makes requests far larger than the 4 MB the SDK allows by default
DEFAULT_MAX_REQUEST_MB = 64
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=True)


class Transcript(BaseModel):
    language: str | None = Field(description="Language code, or null if there is no speech")
    duration: float = Field(description="Length of the audio in seconds")
    text: str = Field(description="The transcript in the requested format")


class DetectedLanguage(BaseModel):
    language: str | None = Field(description="Language code, or null if there is no speech")
    name: str | None = Field(description="English name of the language")
    confidence: float = Field(description="Probability between 0 and 1")


class Language(BaseModel):
    code: str
    name: str


@contextmanager
def _tool_errors():
    """Passes the message of expected errors on to the client. Of others, it only learns that they happened."""
    try:
        yield
    except (UnsupportedLanguageError, DownloadError, service.TooManyRequestsError) as e:
        raise ToolError(str(e)) from e


def create_server(allow_files: bool) -> MCPServer:
    """Creates the server. With allow_files, clients can also name files on the machine it runs on."""
    sources = "http(s) URL of an audio or video file, or a base64 data URI such as data:audio/wav;base64,..."
    if allow_files:
        sources = f"Path of a local audio or video file, {sources}"
    Audio = Annotated[str, Field(description=sources)]

    server = MCPServer(
        "tinyasr-service",
        title="TinyASR Service",
        description="Transcribes speech and detects spoken languages with TinyASR",
        version=importlib.metadata.version("tinyasr-service"),
        log_level=None,
    )

    def read(audio: str):
        try:
            with open_audio(audio, allow_files) as file:
                return load_audio(file)
        except ValueError as e:
            raise ToolError(str(e)) from e

    @server.tool(annotations=READ_ONLY)
    def transcribe(
        ctx: Context,
        audio: Audio,
        language: Annotated[
            str | None, Field(description="Language code or English name, e.g. 'en'. Detected from the audio if omitted.")
        ] = None,
        format: Annotated[
            Literal["text", "srt", "vtt"], Field(description="Plain text, or subtitles with timestamps")
        ] = "text",
        context: Annotated[
            str | None, Field(description="Names and rare terms that occur in the audio, to help spell them correctly")
        ] = None,
    ) -> Transcript:
        """Transcribe the speech in an audio or video file."""
        start = time.time()
        with _tool_errors(), service.pending_request():
            code = service.asr_model.find_language(language) if language else None
            samples = read(audio)
            duration = len(samples) / SAMPLE_RATE
            code = code or service.asr_model.choose_language(samples)
            segments = []
            for segment in service.asr_model.segments(samples, code, keywords=[context] if context else []):
                segments.append(segment)
                anyio.from_thread.run(ctx.report_progress, min(segment["end"], duration), duration)
        logger.info("Transcribed %.1fs of audio over MCP (language %s) in %.1fs", duration, code, time.time() - start)
        text = format_result(build_result(segments, code, duration), "txt" if format == "text" else format)
        return Transcript(language=code, duration=round(duration, 2), text=text.strip())

    @server.tool(annotations=READ_ONLY)
    def detect_language(audio: Audio) -> DetectedLanguage:
        """Detect which language is spoken in an audio or video file."""
        with _tool_errors(), service.pending_request():
            code, confidence = service.asr_model.detect_language(read(audio)) or (None, 0.0)
        return DetectedLanguage(language=code, name=language_name(code) if code else None, confidence=confidence)

    @server.tool(annotations=READ_ONLY)
    def list_languages() -> list[Language]:
        """List the languages that can be transcribed."""
        return [Language(code=code, name=language_name(code)) for code in service.asr_model.languages]

    return server


class MCPEndpoint:
    """ASGI app for /mcp. It checks the API key itself, because FastAPI's dependencies do not apply to it."""

    def __init__(self):
        self._app = None

    @asynccontextmanager
    async def run(self):
        server = create_server(allow_files=False)
        any_origin = "*" in CONFIG.CORS_ALLOW_ORIGINS
        self._app = server.streamable_http_app(
            stateless_http=True,
            max_request_body_size=(CONFIG.MAX_UPLOAD_SIZE_MB or DEFAULT_MAX_REQUEST_MB) * 1024 * 1024,
            # The host names of the service are unknown. Checking the origin is enough to keep websites, also those
            # using DNS rebinding, from calling the tools through the browser of somebody who can reach the service.
            transport_security=TransportSecuritySettings(
                validate_host=False, validate_origin=not any_origin, allowed_origins=CONFIG.CORS_ALLOW_ORIGINS
            ),
        )
        async with server.session_manager.run():
            yield
        self._app = None

    async def __call__(self, scope, receive, send):
        headers = Headers(scope=scope)
        scheme, _, token = headers.get("authorization", "").partition(" ")
        key = headers.get("x-api-key") or (token.strip() if scheme.lower() == "bearer" else None)
        if not service.is_authorized(key):
            response = JSONResponse(
                {"detail": "Invalid or missing API key"}, status_code=401, headers={"WWW-Authenticate": "Bearer"}
            )
            await response(scope, receive, send)
            return
        await self._app(scope, receive, send)


def start():
    """Runs the MCP server over stdio, for clients on the same machine."""
    # The protocol uses stdout, so the log goes to stderr, where basicConfig writes to by default
    logging.basicConfig(level=CONFIG.LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    Thread(target=service.load_initial_model, daemon=True).start()
    create_server(allow_files=True).run("stdio")
