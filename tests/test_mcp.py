import base64
import http.server
import socket
import threading

import anyio
import pytest
from fastapi.testclient import TestClient
from mcp import Client

from app import mcp_server, remote_audio, service, webservice
from app.config import CONFIG

TEXT = "Hello world. How are you?"
INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}},
}
HEADERS = {"Accept": "application/json, text/event-stream"}


def call(tool: str, arguments: dict | None = None, allow_files: bool = False):
    async def run():
        async with Client(mcp_server.create_server(allow_files)) as client:
            return await client.call_tool(tool, arguments or {})

    return anyio.run(run)


@pytest.fixture
def data_uri(wav_bytes):
    return "data:audio/wav;base64," + base64.b64encode(wav_bytes).decode()


@pytest.fixture
def web_server(wav_bytes):
    """Serves /tone.wav and redirects from any other path to it."""

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            found = self.path == "/tone.wav"
            self.send_response(200 if found else 302)
            self.send_header("Content-Length", str(len(wav_bytes) if found else 0))
            if not found:
                self.send_header("Location", "/tone.wav" if self.path == "/redirect" else "file:///etc/passwd")
            self.end_headers()
            if found:
                self.wfile.write(wav_bytes)

        def log_message(self, *args):
            pass

    requests = []
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    server.url, server.requests = f"http://127.0.0.1:{server.server_address[1]}", requests
    yield server
    server.shutdown()
    server.server_close()


def test_transcribe(data_uri, calls):
    result = call("transcribe", {"audio": data_uri, "language": "german", "context": "Öner"})
    assert result.structured_content == {"language": "de", "duration": 1.0, "text": TEXT}
    assert calls[-1]["language"] == "de" and calls[-1]["keywords"] == "Öner"


def test_transcribe_to_subtitles(data_uri):
    text = call("transcribe", {"audio": data_uri, "format": "srt"}).structured_content["text"]
    assert text.startswith("1\n00:00:00,000 --> 00:00:00,900\nHello world.")


def test_detect_language(data_uri):
    result = call("detect_language", {"audio": data_uri})
    assert result.structured_content == {"language": "en", "name": "english", "confidence": 0.99}


def test_list_languages():
    languages = call("list_languages").structured_content["result"]
    assert {"code": "tr", "name": "turkish"} in languages


@pytest.mark.parametrize(
    "arguments,message",
    [
        ({"audio": "data:audio/wav;base64,!!!"}, "Invalid base64 data"),
        ({"audio": "data:audio/wav,abc"}, "must be base64-encoded"),
        ({"audio": "data:audio/wav;base64,bm90IGF1ZGlv"}, "Could not decode the audio"),
        ({"audio": "/etc/passwd"}, "must be an http(s) URL"),
        ({"audio": "file:///etc/passwd"}, "must be an http(s) URL"),
        ({"audio": "ftp://example.com/a.wav"}, "must be an http(s) URL"),
        ({"audio": "data:,", "language": "xx"}, "Unsupported language: xx"),
    ],
)
def test_errors_are_explained(arguments, message):
    result = call("transcribe", arguments)
    assert result.is_error
    assert message in result.content[0].text


def test_too_many_requests(data_uri, monkeypatch):
    monkeypatch.setattr(service, "pending_requests", threading.BoundedSemaphore(1))
    with service.pending_request():
        result = call("transcribe", {"audio": data_uri})
    assert result.is_error and "Too many pending requests" in result.content[0].text


def test_local_files_only_with_allow_files(tmp_path, wav_bytes):
    path = tmp_path / "tone.wav"
    path.write_bytes(wav_bytes)
    assert call("transcribe", {"audio": str(path)}, allow_files=True).structured_content["text"] == TEXT
    assert call("transcribe", {"audio": path.as_uri()}, allow_files=True).structured_content["text"] == TEXT
    assert call("transcribe", {"audio": str(path)}).is_error


def test_urls_on_private_networks_are_blocked(web_server):
    result = call("transcribe", {"audio": f"{web_server.url}/tone.wav"})
    assert result.is_error and "private network" in result.content[0].text
    assert web_server.requests == []


def test_urls_are_downloaded(web_server, monkeypatch):
    monkeypatch.setattr(CONFIG, "MCP_ALLOW_PRIVATE_URLS", True)
    result = call("transcribe", {"audio": f"{web_server.url}/redirect"})
    assert result.structured_content["text"] == TEXT
    assert web_server.requests == ["/redirect", "/tone.wav"]


def test_redirects_to_files_are_not_followed(web_server, monkeypatch):
    monkeypatch.setattr(CONFIG, "MCP_ALLOW_PRIVATE_URLS", True)
    result = call("transcribe", {"audio": f"{web_server.url}/file"}, allow_files=True)
    assert result.is_error and "root:" not in result.content[0].text


def test_redirects_to_private_networks_are_blocked(web_server, monkeypatch):
    """The first host counts as public, the one it redirects to does not."""
    monkeypatch.setattr(remote_audio, "_is_public", lambda ip: len(web_server.requests) == 0)
    result = call("transcribe", {"audio": f"{web_server.url}/redirect"})
    assert result.is_error and "private network" in result.content[0].text
    assert web_server.requests == ["/redirect"]


def test_download_size_limit(web_server, monkeypatch):
    monkeypatch.setattr(CONFIG, "MCP_ALLOW_PRIVATE_URLS", True)
    monkeypatch.setattr(CONFIG, "MAX_UPLOAD_SIZE_MB", 0.01)
    result = call("transcribe", {"audio": f"{web_server.url}/tone.wav"})
    assert result.is_error and "larger than" in result.content[0].text


@pytest.mark.parametrize(
    "address,public",
    [
        ("1.1.1.1", True), ("2606:4700:4700::1111", True), ("64:ff9b::101:101", True),
        ("127.0.0.1", False), ("10.0.0.1", False), ("192.168.1.1", False), ("172.17.0.1", False), ("0.0.0.0", False),
        ("169.254.169.254", False), ("100.64.0.1", False), ("224.0.0.1", False), ("::1", False), ("fd00::1", False),
        ("fe80::1%eth0", False), ("::ffff:127.0.0.1", False), ("64:ff9b::7f00:1", False), ("2002:7f00:1::", False),
    ],
)  # fmt: skip
def test_public_addresses(address, public):
    assert remote_audio._is_public(address) is public


def test_host_with_a_public_and_a_private_address_is_blocked(monkeypatch):
    infos = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 80)) for ip in ("1.1.1.1", "127.0.0.1")]
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: infos)
    with pytest.raises(PermissionError):
        remote_audio._connect(("example.com", 80))


def test_api_key_is_required(monkeypatch):
    monkeypatch.setattr(CONFIG, "API_KEY", "secret")
    with TestClient(webservice.app) as client:
        assert client.post("/mcp", json=INITIALIZE, headers=HEADERS).status_code == 401
        for key in ({"Authorization": "Bearer wrong"}, {"Authorization": "Basic secret"}, {"X-API-Key": "wrong"}):
            assert client.post("/mcp", json=INITIALIZE, headers=HEADERS | key).status_code == 401
        for key in ({"Authorization": "Bearer secret"}, {"X-API-Key": "secret"}):
            assert client.post("/mcp", json=INITIALIZE, headers=HEADERS | key).status_code == 200


def test_requests_from_other_websites_are_rejected(monkeypatch):
    origin = {"Origin": "https://evil.example"}
    with TestClient(webservice.app, base_url="http://asr.home:9000") as client:
        assert client.post("/mcp", json=INITIALIZE, headers=HEADERS).status_code == 200
        assert client.post("/mcp", json=INITIALIZE, headers=HEADERS | origin).status_code == 403
    monkeypatch.setattr(CONFIG, "CORS_ALLOW_ORIGINS", ["https://evil.example"])
    with TestClient(webservice.app) as client:
        assert client.post("/mcp", json=INITIALIZE, headers=HEADERS | origin).status_code == 200
