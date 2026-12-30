import json
from threading import BoundedSemaphore

import pytest
from tinyasr_kit import DownloadError, transcriber

from app import service
from app.config import CONFIG

TEXT = "Hello world. How are you?"


@pytest.fixture
def transcribe(client, wav_bytes):
    def send(data=None, files=None, headers=None):
        data = {"model": "whisper-1", **(data or {})}
        files = files or {"file": ("tone.wav", wav_bytes, "audio/wav")}
        return client.post("/v1/audio/transcriptions", data=data, files=files, headers=headers or {})

    return send


def test_list_and_retrieve_models(client):
    models = client.get("/v1/models").json()
    assert models["object"] == "list"
    assert [model["id"] for model in models["data"]] == ["whisper-1", "tinyasr"]
    assert client.get("/v1/models/whisper-1").json()["object"] == "model"


def test_unknown_model_returns_an_openai_error(client):
    response = client.get("/v1/models/gpt-9")
    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "message": "The model 'gpt-9' does not exist",
            "type": "invalid_request_error",
            "param": "model",
            "code": "model_not_found",
        }
    }


def test_json_response(transcribe):
    response = transcribe()
    assert response.status_code == 200
    assert response.json() == {"text": TEXT, "usage": {"type": "duration", "seconds": 1}}


@pytest.mark.parametrize(
    "response_format,expected",
    [
        ("text", TEXT + "\n"),
        ("srt", "1\n00:00:00,000 --> 00:00:00,900\nHello world.\n\n2\n00:00:01,000 --> 00:00:02,400\nHow are you?\n\n"),
        ("vtt", "WEBVTT\n\n00:00.000 --> 00:00.900\nHello world.\n\n00:01.000 --> 00:02.400\nHow are you?\n\n"),
    ],
)
def test_text_responses(transcribe, response_format, expected):
    response = transcribe({"response_format": response_format})
    assert response.headers["content-type"].startswith("text/plain")
    assert response.text == expected


def test_verbose_json_response(transcribe):
    body = transcribe({"response_format": "verbose_json"}).json()
    assert body["task"] == "transcribe" and body["language"] == "english" and body["duration"] == 1.0
    assert body["segments"][0]["text"] == " Hello world."
    assert "words" not in body
    assert body["usage"] == {"type": "duration", "seconds": 1}


def test_word_timestamp_granularity(transcribe):
    body = transcribe({"response_format": "verbose_json", "timestamp_granularities[]": ["word"]}).json()
    assert body["words"][0] == {"word": "Hello", "start": 0.0, "end": 0.4}
    assert "segments" not in body


def test_request_options_are_passed_to_the_engine(transcribe, calls):
    transcribe({"language": "de", "prompt": "A talk", "keywords[]": ["Kubernetes", "Öner"], "temperature": "0.2"})
    assert calls[-1]["language"] == "de" and calls[-1]["model"] == "fr-de.tzf"
    assert calls[-1]["prompt"] == "A talk"
    assert calls[-1]["keywords"] == "Kubernetes, Öner"


@pytest.mark.parametrize("language,expected", [("en-US", "en"), ("german", "de"), ("zh-TW", "zh-Hant")])
def test_language_formats(transcribe, calls, language, expected):
    transcribe({"language": language})
    assert calls[-1]["language"] == expected


def test_several_languages_limit_the_detection(transcribe, calls):
    transcribe({"languages[]": ["en", "de-DE"]})
    assert calls[0] == {"candidates": ["en", "de"]}
    calls.clear()
    transcribe({"languages[]": ["tr"]})
    assert len(calls) == 1 and calls[0]["language"] == "tr"


@pytest.mark.parametrize(
    "data,param",
    [
        ({"model": None}, "model"),
        ({"response_format": "docx"}, "response_format"),
        ({"response_format": "diarized_json"}, "response_format"),
        ({"language": "xx"}, "language"),
        ({"languages[]": ["en", "xx"]}, "language"),
    ],
)
def test_invalid_requests_return_openai_errors(client, wav_bytes, data, param):
    data = {key: value for key, value in {"model": "whisper-1", **data}.items() if value is not None}
    response = client.post("/v1/audio/transcriptions", data=data, files={"file": ("a.wav", wav_bytes)})
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["type"] == "invalid_request_error"
    assert error["param"] == param


def test_undecodable_file_returns_an_openai_error(transcribe):
    response = transcribe(files={"file": ("notes.txt", b"not audio" * 100)})
    assert response.status_code == 400
    assert response.json()["error"]["message"].startswith("Could not decode the audio")


def test_translations_are_not_supported(client, wav_bytes):
    files = {"file": ("a.wav", wav_bytes)}
    response = client.post("/v1/audio/translations", data={"model": "whisper-1"}, files=files)
    assert response.status_code == 404
    assert response.json()["error"]["type"] == "invalid_request_error"


def test_streaming(transcribe):
    response = transcribe({"stream": "true"})
    assert response.headers["content-type"].startswith("text/event-stream")
    events = [json.loads(line.removeprefix("data: ")) for line in response.text.splitlines() if line.startswith("data: ")]
    assert events == [
        {"type": "transcript.text.delta", "delta": "Hello world."},
        {"type": "transcript.text.delta", "delta": " How are you?"},
        {"type": "transcript.text.done", "text": TEXT, "usage": {"type": "duration", "seconds": 1}},
    ]


@pytest.mark.parametrize("data", [{}, {"stream": "true"}])
def test_unavailable_model_returns_an_openai_error(transcribe, monkeypatch, data):
    def fail(*args):
        raise DownloadError("Could not download the model")

    monkeypatch.setattr(transcriber, "fetch_model", fail)
    response = transcribe({"language": "ko", **data})
    assert response.status_code == 503
    assert response.json()["error"] == {
        "message": "Could not download the model", "type": "server_error", "param": None, "code": None
    }


def test_api_key_accepts_bearer_and_x_api_key(transcribe, client, monkeypatch, pcm_bytes):
    monkeypatch.setattr(CONFIG, "API_KEY", "secret")
    assert transcribe(headers={"Authorization": "Bearer secret"}).status_code == 200
    assert transcribe(headers={"X-API-Key": "secret"}).status_code == 200
    files = {"audio_file": ("tone.pcm", pcm_bytes)}
    assert client.post("/asr?encode=false", files=files, headers={"Authorization": "Bearer secret"}).status_code == 200
    response = transcribe(headers={"Authorization": "Bearer wrong"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_api_key"


def test_too_many_pending_requests_returns_an_openai_error(transcribe, monkeypatch):
    semaphore = BoundedSemaphore(1)
    monkeypatch.setattr(service, "pending_requests", semaphore)
    semaphore.acquire()
    response = transcribe()
    semaphore.release()
    assert response.status_code == 503
    assert response.json()["error"]["type"] == "server_error"
    assert transcribe().status_code == 200
