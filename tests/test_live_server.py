"""Tests with real clients, which need a listening server."""

import base64
import socket
import threading
import time

import anyio
import openai
import pytest
import uvicorn
from mcp import Client

from app import webservice
from app.config import CONFIG

TEXT = "Hello world. How are you?"


@pytest.fixture(scope="module")
def base_url():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(webservice.app, host="127.0.0.1", port=port, log_config=None))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join()


@pytest.fixture
def client(base_url):
    return openai.OpenAI(base_url=f"{base_url}/v1", api_key="secret", max_retries=0)


@pytest.fixture
def audio(wav_bytes):
    return ("tone.wav", wav_bytes)


def test_sdk_transcription(client, audio):
    transcript = client.audio.transcriptions.create(model="whisper-1", file=audio)
    assert transcript.text == TEXT
    assert transcript.usage.seconds == 1


def test_sdk_verbose_json(client, audio):
    transcript = client.audio.transcriptions.create(
        model="whisper-1", file=audio, response_format="verbose_json", timestamp_granularities=["segment", "word"]
    )
    assert transcript.language == "english"
    assert transcript.segments[0].text == " Hello world."
    assert transcript.words[0].word == "Hello"


def test_sdk_text(client, audio):
    assert client.audio.transcriptions.create(model="whisper-1", file=audio, response_format="text") == TEXT + "\n"


def test_sdk_streaming(client, audio):
    events = list(client.audio.transcriptions.create(model="gpt-4o-transcribe", file=audio, stream=True))
    assert [event.type for event in events] == ["transcript.text.delta"] * 2 + ["transcript.text.done"]
    assert events[-1].text == TEXT


def test_sdk_ignores_unsupported_options(client, audio):
    chunking = {"type": "server_vad", "threshold": 0.6}
    transcript = client.audio.transcriptions.create(
        model="whisper-1", file=audio, chunking_strategy=chunking, temperature=0.5
    )
    assert transcript.text == TEXT


def test_sdk_errors(client, audio, monkeypatch):
    with pytest.raises(openai.BadRequestError, match="Unsupported language"):
        client.audio.transcriptions.create(model="whisper-1", file=audio, language="xx")
    monkeypatch.setattr(CONFIG, "API_KEY", "another-key")
    with pytest.raises(openai.AuthenticationError):
        client.audio.transcriptions.create(model="whisper-1", file=audio)


def test_mcp_client(base_url, wav_bytes):
    async def run():
        progress = []

        async def on_progress(value, total, message):
            progress.append((value, total))

        async with Client(f"{base_url}/mcp") as mcp:
            tools = {tool.name for tool in (await mcp.list_tools()).tools}
            data_uri = "data:audio/wav;base64," + base64.b64encode(wav_bytes).decode()
            result = await mcp.call_tool("transcribe", {"audio": data_uri}, progress_callback=on_progress)
        return tools, result, progress

    tools, result, progress = anyio.run(run)
    assert tools == {"transcribe", "detect_language", "list_languages"}
    assert result.structured_content == {"language": "en", "duration": 1.0, "text": TEXT}
    assert progress == [(0.9, 1.0), (1.0, 1.0)]
