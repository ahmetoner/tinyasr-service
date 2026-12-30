import threading
import time

import numpy as np
import pytest
from tinyasr_kit import NativeError, UnsupportedLanguageError, _native
from tinyasr_kit.transcriber import DETECTION_WINDOW

from app.asr_models.tinyasr_engine import TinyASR
from app.config import CONFIG
from tests.conftest import FakeLanguageIdentifier, FakeRecognizer

AUDIO = np.zeros(16000, dtype=np.float32)


def create_engine(monkeypatch, **config) -> TinyASR:
    for name, value in config.items():
        monkeypatch.setattr(CONFIG, name, value)
    engine = TinyASR()
    engine.load()
    return engine


def test_uses_the_model_of_the_language(monkeypatch, calls):
    engine = create_engine(monkeypatch)
    assert engine.loaded_models() == []
    assert engine.transcribe(AUDIO, "tr")["text"] == "Hello world. How are you?"
    assert calls[-1]["model"] == "tr-az.tzf" and calls[-1]["language"] == "tr"
    assert engine.loaded_models() == ["tr-az.tzf"]


def test_detects_the_language(monkeypatch, calls):
    engine = create_engine(monkeypatch)
    result = engine.transcribe(AUDIO)
    assert result["language"] == "en"
    assert calls[0]["candidates"] == engine.languages
    engine.transcribe(AUDIO, candidates=["en", "de"])
    assert calls[-2]["candidates"] == ["en", "de"]


def test_no_detection_with_a_single_language(monkeypatch, calls):
    create_engine(monkeypatch, LANGUAGES=["vi"]).transcribe(AUDIO)
    assert [call.get("language") for call in calls] == ["vi"]


def test_audio_without_speech(monkeypatch, calls):
    monkeypatch.setattr(FakeLanguageIdentifier, "result", None)
    result = create_engine(monkeypatch).transcribe(AUDIO)
    assert result == {"language": None, "duration": 1.0, "text": "", "segments": []}


def test_language_detection_continues_until_somebody_speaks(monkeypatch):
    results = iter([None, None, ("de", 0.8)])
    monkeypatch.setattr(FakeLanguageIdentifier, "detect", lambda self, audio, candidates: next(results))
    minutes = np.zeros(4 * DETECTION_WINDOW, dtype=np.float32)
    assert create_engine(monkeypatch).detect_language(minutes) == ("de", 0.8)


def test_languages_setting_limits_and_preloads(monkeypatch):
    engine = create_engine(monkeypatch, LANGUAGES=["Turkish", "en-US", "tr"])
    assert engine.languages == ["tr", "en"]
    assert engine.loaded_models() == ["tr-az.tzf", "en-ru-uk.tzf"]
    with pytest.raises(UnsupportedLanguageError):
        engine.find_language("de")


def test_unknown_language_in_the_settings(monkeypatch):
    with pytest.raises(ValueError, match="ASR_LANGUAGES: xx"):
        create_engine(monkeypatch, LANGUAGES=["xx"])


def test_least_recently_used_model_is_unloaded(monkeypatch):
    engine = create_engine(monkeypatch, MAX_LOADED_MODELS=2)
    for language in ("en", "tr", "en", "vi"):
        engine.transcribe(AUDIO, language)
    assert engine.loaded_models() == ["en-ru-uk.tzf", "vi.tzf"]


def test_models_in_use_are_not_unloaded(monkeypatch):
    engine = create_engine(monkeypatch, MAX_LOADED_MODELS=1, MODEL_IDLE_TIMEOUT=0)
    segments = engine.segments(AUDIO, "en")
    next(segments)
    engine.transcribe(AUDIO, "tr")
    engine.unload_idle()
    assert engine.loaded_models() == ["en-ru-uk.tzf"]
    segments.close()
    engine.transcribe(AUDIO, "tr")
    assert engine.loaded_models() == ["tr-az.tzf"]


def test_idle_models_are_unloaded_and_loaded_again(monkeypatch):
    engine = create_engine(monkeypatch, MODEL_IDLE_TIMEOUT=60)
    engine.transcribe(AUDIO, "en")
    engine.unload_idle()
    assert engine.loaded_models() == ["en-ru-uk.tzf"]
    monkeypatch.setattr(CONFIG, "MODEL_IDLE_TIMEOUT", -1)
    engine.unload_idle()
    assert engine.loaded_models() == []
    assert engine.transcribe(AUDIO, "en")["text"]


def test_concurrent_requests_share_one_model(monkeypatch):
    created, together = [], threading.Barrier(4, timeout=5)

    class SlowRecognizer(FakeRecognizer):
        def __init__(self, *args):
            created.append(1)
            time.sleep(0.05)  # long enough for the other requests to arrive while the model is loading
            super().__init__(*args)

        def transcribe(self, audio, *args):
            if len(audio):
                together.wait()  # passes only when all requests are transcribing at the same time
            return super().transcribe(audio, *args)

    monkeypatch.setattr(_native, "Recognizer", SlowRecognizer)
    engine = create_engine(monkeypatch)
    results = []
    threads = [threading.Thread(target=lambda: results.append(engine.transcribe(AUDIO, "en"))) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(results) == 4 and created == [1]


def test_failed_loading_is_retried(monkeypatch):
    engine = create_engine(monkeypatch)

    def fail(*args):
        raise NativeError("broken")

    with monkeypatch.context() as patch:
        patch.setattr(_native, "Recognizer", fail)
        with pytest.raises(NativeError):
            engine.transcribe(AUDIO, "en")
    assert engine.transcribe(AUDIO, "en")["text"]
