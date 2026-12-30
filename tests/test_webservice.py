import logging
import os
import subprocess
import sys
from threading import BoundedSemaphore, Event

import pytest
from fastapi.testclient import TestClient

from app import service, webservice
from tests.conftest import FakeLanguageIdentifier

TEXT = "Hello world. How are you?"


@pytest.fixture
def files(pcm_bytes):
    return {"audio_file": ("tone.pcm", pcm_bytes)}


def test_index_redirects_to_docs(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code in (302, 307)
    assert response.headers["location"].endswith("/docs")


def test_asr_returns_transcript(client, calls, files):
    response = client.post("/asr?encode=false&output=txt", files=files)
    assert response.status_code == 200
    assert response.text == TEXT + "\n"
    assert 'filename="tone.pcm.txt"' in response.headers["content-disposition"]
    assert response.headers["asr-engine"] == "tinyasr"
    assert len(calls[-1]["audio"]) == 16000


@pytest.mark.parametrize(
    "output,content_type",
    [
        ("txt", "text/plain"),
        ("vtt", "text/vtt"),
        ("srt", "application/x-subrip"),
        ("tsv", "text/tab-separated-values"),
        ("json", "application/json"),
    ],
)
def test_asr_content_type_matches_output(client, files, output, content_type):
    response = client.post(f"/asr?encode=false&output={output}", files=files)
    assert response.headers["content-type"].split(";")[0] == content_type


def test_asr_json_output(client, files):
    output = client.post("/asr?encode=false&output=json", files=files).json()
    assert output["task"] == "transcribe" and output["language"] == "english" and output["duration"] == 1.0
    assert output["text"] == TEXT
    assert output["segments"][0]["start"] == 0.0 and output["segments"][0]["text"] == " Hello world."
    assert "words" not in output
    output = client.post("/asr?encode=false&output=json&word_timestamps=true", files=files).json()
    assert output["words"][0]["word"] == "Hello"


def test_asr_options(client, calls, files):
    client.post("/asr?encode=false&language=tr&initial_prompt=Öner", files=files)
    assert calls[-1]["language"] == "tr" and calls[-1]["prompt"] == "Öner"


@pytest.mark.parametrize("query", ["output=docx", "language=xx", "task=translate"])
def test_asr_rejects_invalid_parameters(client, files, query):
    response = client.post(f"/asr?encode=false&{query}", files=files)
    assert response.status_code == 422
    assert "detail" in response.json()


def test_asr_accepts_parameters_of_whisper_asr_webservice(client, files):
    assert client.post("/asr?encode=false&task=transcribe&vad_filter=true&diarize=false", files=files).status_code == 200


def test_detect_language(client, files):
    response = client.post("/detect-language?encode=false", files=files)
    assert response.status_code == 200
    assert response.json() == {"detected_language": "english", "language_code": "en", "confidence": 0.99}


def test_detect_language_without_speech(client, files, monkeypatch):
    monkeypatch.setattr(FakeLanguageIdentifier, "result", None)
    response = client.post("/detect-language?encode=false", files=files)
    assert response.json() == {"detected_language": None, "language_code": None, "confidence": 0.0}


@pytest.mark.parametrize("data", [b"abc", b""])
def test_asr_rejects_invalid_raw_audio(client, calls, data):
    response = client.post("/asr?encode=false", files={"audio_file": ("x.pcm", data)})
    assert response.status_code == 400
    assert calls == []


def test_openapi(client):
    schema = client.get("/openapi.json").json()
    assert schema["info"]["title"] == "TinyASR Service"
    assert schema["info"]["contact"]["url"] == "https://github.com/ahmetoner/tinyasr-service/"
    assert "/asr" in schema["paths"] and "/mcp" not in schema["paths"]


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_reports_loading_until_the_model_is_loaded(client, monkeypatch):
    monkeypatch.setattr(service, "model_ready", Event())
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "loading"}


def test_models_are_loaded_in_the_background_on_startup(monkeypatch):
    monkeypatch.setattr(service, "model_ready", Event())
    with TestClient(webservice.app):
        assert service.model_ready.wait(timeout=5)


@pytest.mark.parametrize("endpoint", ["/asr", "/detect-language"])
def test_api_key_required_when_configured(client, monkeypatch, files, endpoint):
    monkeypatch.setattr(webservice.CONFIG, "API_KEY", "secret")
    assert client.post(f"{endpoint}?encode=false", files=files).status_code == 401
    for key in ("wrong", "ö".encode()):
        assert client.post(f"{endpoint}?encode=false", files=files, headers={"X-API-Key": key}).status_code == 401
    assert client.post(f"{endpoint}?encode=false", files=files, headers={"X-API-Key": "secret"}).status_code == 200


def test_docs_and_health_stay_public_when_api_key_configured(client, monkeypatch):
    monkeypatch.setattr(webservice.CONFIG, "API_KEY", "secret")
    for path in ("/docs", "/openapi.json", "/health"):
        assert client.get(path).status_code == 200


def test_requests_are_logged(client, files, caplog):
    caplog.set_level(logging.INFO, logger="app")
    client.post("/asr?encode=false", files=files)
    client.post("/detect-language?encode=false", files=files)
    assert "Transcribed 'tone.pcm' (1.0s of audio" in caplog.text
    assert "Detected language en (0.99) in 'tone.pcm'" in caplog.text


def test_requests_are_rejected_when_too_many_are_pending(client, monkeypatch, files):
    semaphore = BoundedSemaphore(1)
    monkeypatch.setattr(service, "pending_requests", semaphore)
    semaphore.acquire()
    for endpoint in ("/asr", "/detect-language"):
        response = client.post(f"{endpoint}?encode=false", files=files)
        assert response.status_code == 503
        assert response.json() == {"detail": "Too many pending requests, try again later"}
    semaphore.release()
    assert client.post("/asr?encode=false", files=files).status_code == 200
    assert client.post("/asr?encode=false", files=files).status_code == 200


def run_python(code, check=True, **env):
    return subprocess.run([sys.executable, "-c", code], env=os.environ | env, capture_output=True, text=True, check=check)


def run_with_env(code, **env):
    script = (
        "import os\nfrom tests.conftest import webservice\nfrom fastapi.testclient import TestClient\n"
        "client = TestClient(webservice.app, root_path=os.environ.get('ROOT_PATH', ''))\n"
    )
    return run_python(script + code, **env).stdout.strip().splitlines()[-1]


def test_model_path_follows_xdg_cache_home(tmp_path):
    code = "from app.config import CONFIG; print(CONFIG.MODEL_PATH)"
    assert run_python(code, XDG_CACHE_HOME=str(tmp_path)).stdout.strip() == str(tmp_path / "tinyasr")


@pytest.mark.parametrize(
    "module,env,message",
    [
        ("app.config", {"LOG_LEVEL": "LOUD"}, "Invalid LOG_LEVEL"),
        ("app.service", {"ASR_LANGUAGES": "en,xx"}, "Unsupported language in ASR_LANGUAGES: xx"),
    ],
)
def test_invalid_settings_are_rejected(module, env, message):
    result = run_python(f"import {module}", check=False, **env)
    assert result.returncode != 0
    assert message in result.stderr


def test_uploads_over_max_upload_size_are_rejected():
    code = """
files = {"audio_file": ("big.pcm", bytes(2 * 1024 * 1024))}
print(client.post("/asr?encode=false", files=files).status_code)
"""
    assert run_with_env(code, MAX_UPLOAD_SIZE_MB="1") == "413"


def test_cors_allow_origins():
    code = """
headers = {"Origin": "https://app.example", "Access-Control-Request-Method": "POST"}
print(client.options("/v1/audio/transcriptions", headers=headers).headers.get("access-control-allow-origin"))
"""
    assert run_with_env(code, CORS_ALLOW_ORIGINS="https://app.example, https://other.example") == "https://app.example"


def test_root_path_is_used_for_docs_and_redirects():
    code = """
response = client.get("/", follow_redirects=False)
print(response.headers["location"], client.get("/docs").text.count("/tinyasr/openapi.json"))
"""
    assert run_with_env(code, ROOT_PATH="/tinyasr") == "/tinyasr/docs 1"


def test_mcp_can_be_disabled():
    assert run_with_env("with client: print(client.post('/mcp', json={}).status_code)", MCP_ENABLED="false") == "404"
