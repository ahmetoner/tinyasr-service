import logging
import time
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from threading import Lock, Thread

import numpy as np
from tinyasr_kit import SAMPLE_RATE, Transcriber, UnsupportedLanguageError
from tinyasr_kit.languages import find_language
from tinyasr_kit.models import MODEL_FILES

from app.config import CONFIG
from app.results import build_result, build_segment

logger = logging.getLogger(__name__)

# Transcribing it loads the models, which tinyasr-kit otherwise does on first use
NO_AUDIO = np.zeros(0, dtype=np.float32)


def _create_transcriber(languages: list[str]) -> Transcriber:
    return Transcriber(
        languages, threads=CONFIG.CPU_THREADS, paragraphs=CONFIG.PARAGRAPHS, model_dir=CONFIG.MODEL_PATH
    )


class _Slot:
    """
    A speech model that is loaded on demand, in a transcriber of its own so that it can be unloaded separately. While
    `users` is above zero it must not be unloaded.
    """

    def __init__(self):
        self.load_lock = Lock()
        self.transcriber: Transcriber | None = None
        self.users = 0
        self.last_used = 0.0


class TinyASR:
    """Detects languages, picks the model for a language, and loads and unloads the models."""

    def __init__(self):
        self.languages = self._enabled_languages()
        self._slots = {MODEL_FILES[code]: _Slot() for code in self.languages}
        # Guards the users, last_used and unloading of all slots; never held while loading or transcribing
        self._lock = Lock()
        self._detector = _create_transcriber(self.languages)

    @staticmethod
    def _enabled_languages() -> list[str]:
        languages = []
        for value in CONFIG.LANGUAGES:
            code = find_language(value, MODEL_FILES)
            if code is None:
                raise ValueError(f"Unsupported language in ASR_LANGUAGES: {value}")
            languages.append(code)
        return list(dict.fromkeys(languages)) or list(MODEL_FILES)

    def load(self):
        """Loads the language identification model, and the speech models if ASR_LANGUAGES selects some."""
        self._detector.detect_language(NO_AUDIO)
        if CONFIG.LANGUAGES:
            for language in self.languages:
                with self._transcriber(language):
                    pass
        if CONFIG.MODEL_IDLE_TIMEOUT > 0:
            Thread(target=self._monitor_idleness, daemon=True).start()

    def find_language(self, value: str) -> str:
        code = find_language(value, self.languages)
        if code is None:
            raise UnsupportedLanguageError(f"Unsupported language: {value}")
        return code

    def detect_language(self, audio: np.ndarray, candidates: list[str] | None = None) -> tuple[str, float] | None:
        """Returns the code and probability of the language spoken first, or None if there is no speech."""
        return self._detector.detect_language(audio, candidates)

    def choose_language(self, audio: np.ndarray, candidates: list[str] | None = None) -> str | None:
        """Returns the language to transcribe in, or None if there is no speech."""
        candidates = candidates or self.languages
        if len(candidates) == 1:
            return candidates[0]
        detected = self.detect_language(audio, candidates)
        return detected[0] if detected else None

    def segments(
        self, audio: np.ndarray, language: str | None, prompt: str | None = None, keywords: Iterable[str] = ()
    ) -> Iterator[dict]:
        """Yields the segments as soon as they are recognized; no language means there is no speech."""
        if language is None:
            return
        with self._transcriber(language) as transcriber:
            segments = transcriber.stream(
                audio, language, beam_size=CONFIG.BEAM_SIZE, keywords=keywords, prompt=prompt
            )
            for index, segment in enumerate(segments):
                yield build_segment(index, segment)

    def transcribe(
        self, audio: np.ndarray, language: str | None = None, prompt: str | None = None,
        keywords: Iterable[str] = (), candidates: list[str] | None = None,
    ) -> dict:
        language = language or self.choose_language(audio, candidates)
        segments = list(self.segments(audio, language, prompt, keywords))
        return build_result(segments, language, len(audio) / SAMPLE_RATE)

    @contextmanager
    def _transcriber(self, language: str):
        name = MODEL_FILES[language]
        slot = self._slots[name]
        with self._lock:
            slot.users += 1
        try:
            with slot.load_lock:
                if slot.transcriber is None:
                    slot.transcriber = self._load(name, language)
            self._unload_excess()
            yield slot.transcriber
        finally:
            with self._lock:
                slot.users -= 1
                slot.last_used = time.monotonic()
            self._unload_excess()

    @staticmethod
    def _load(name: str, language: str) -> Transcriber:
        start = time.time()
        transcriber = _create_transcriber([language])
        transcriber.transcribe(NO_AUDIO, language)
        logger.info("Loaded the model %s in %.1fs", name, time.time() - start)
        return transcriber

    def loaded_models(self) -> list[str]:
        return [name for name, slot in self._slots.items() if slot.transcriber]

    def _unload(self, name: str, reason: str):
        self._slots[name].transcriber = None
        logger.info("Unloaded the model %s: %s", name, reason)

    def _unload_excess(self):
        """Unloads the least recently used models beyond ASR_MAX_LOADED_MODELS, except those in use."""
        if CONFIG.MAX_LOADED_MODELS <= 0:
            return
        with self._lock:
            loaded = self.loaded_models()
            unused = sorted((n for n in loaded if not self._slots[n].users), key=lambda n: self._slots[n].last_used)
            for name in unused[: max(0, len(loaded) - CONFIG.MAX_LOADED_MODELS)]:
                self._unload(name, f"more than {CONFIG.MAX_LOADED_MODELS} models are loaded")

    def unload_idle(self):
        with self._lock:
            for name in self.loaded_models():
                slot = self._slots[name]
                if not slot.users and time.monotonic() - slot.last_used > CONFIG.MODEL_IDLE_TIMEOUT:
                    self._unload(name, f"idle for {CONFIG.MODEL_IDLE_TIMEOUT}s")

    def _monitor_idleness(self):
        while True:
            time.sleep(min(CONFIG.MODEL_IDLE_TIMEOUT, 15))
            self.unload_idle()
