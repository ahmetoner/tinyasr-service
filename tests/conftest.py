import io
import wave
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from tinyasr_kit import _native, transcriber

CALLS = []


def words(text: str, start: float = 0.0) -> list[dict]:
    return [
        {"text": word, "start": start + index / 2, "end": start + index / 2 + 0.4}
        for index, word in enumerate(text.split())
    ]


class FakeRecognizer:
    """Stands in for the native library, so the tests run without it and without downloading models."""

    pieces = [words("Hello world."), words("How are you?", 1.0)]

    def __init__(self, model: Path, vad: Path, paragraphs: Path | None, threads: int):
        self.model = model.name

    def transcribe(self, audio, language, beam_size, keywords=None, prompt=None):
        if not len(audio):  # only loads the model
            return
        CALLS.append({
            "model": self.model, "audio": audio, "language": language, "keywords": keywords or None, "prompt": prompt,
        })
        yield from self.pieces


class FakeLanguageIdentifier:
    result = ("en", 0.99)

    def __init__(self, model: Path, vad: Path, threads: int):
        pass

    def detect(self, audio, candidates):
        CALLS.append({"candidates": candidates})
        return self.result


_native.Recognizer = FakeRecognizer
_native.LanguageIdentifier = FakeLanguageIdentifier
transcriber.fetch_model = lambda name, model_dir: Path(name)

from app import service, webservice  # noqa: E402  (must be imported after the native library is replaced)

service.load_initial_model()


@pytest.fixture
def client():
    CALLS.clear()
    return TestClient(webservice.app)


@pytest.fixture
def calls():
    CALLS.clear()
    return CALLS


@pytest.fixture
def pcm_bytes():
    """One second of a 440 Hz tone as raw 16 kHz mono s16le PCM."""
    t = np.arange(16000) / 16000
    return (np.sin(2 * np.pi * 440 * t) * 10000).astype(np.int16).tobytes()


@pytest.fixture
def wav_bytes(pcm_bytes):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(pcm_bytes)
    return buffer.getvalue()
