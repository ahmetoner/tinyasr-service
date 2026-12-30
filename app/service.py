import logging
import os
import secrets
from contextlib import contextmanager
from threading import BoundedSemaphore, Event
from typing import Annotated

from fastapi import HTTPException, Security, UploadFile
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer

from app.asr_models.tinyasr_engine import TinyASR
from app.config import CONFIG
from app.utils import load_audio

logger = logging.getLogger(__name__)

asr_model = TinyASR()
model_ready = Event()


def load_initial_model():
    try:
        asr_model.load()
    except Exception:
        logger.exception("Failed to load the models")
        os._exit(1)
    model_ready.set()


api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
bearer = HTTPBearer(auto_error=False)


def is_authorized(key: str | None) -> bool:
    if not CONFIG.API_KEY or (key and secrets.compare_digest(key.encode(), CONFIG.API_KEY.encode())):
        return True
    logger.warning("Rejected a request with a missing or invalid API key")
    return False


def verify_api_key(
    api_key: Annotated[str | None, Security(api_key_header)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer)],
):
    if not is_authorized(api_key or (credentials.credentials if credentials else None)):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


pending_requests = BoundedSemaphore(CONFIG.MAX_PENDING_REQUESTS) if CONFIG.MAX_PENDING_REQUESTS > 0 else None


class TooManyRequestsError(RuntimeError):
    pass


@contextmanager
def pending_request():
    """Counts a request towards MAX_PENDING_REQUESTS and waits until the service is ready."""
    if pending_requests and not pending_requests.acquire(blocking=False):
        logger.warning("Rejected a request because %s requests are already pending", CONFIG.MAX_PENDING_REQUESTS)
        raise TooManyRequestsError("Too many pending requests, try again later")
    try:
        model_ready.wait()
        yield
    finally:
        if pending_requests:
            pending_requests.release()


def limit_pending_requests():
    with pending_request():
        yield


def read_audio(audio_file: UploadFile, encode: bool = True):
    try:
        return load_audio(audio_file.file, encode)
    except ValueError as e:
        logger.warning("Could not read %r: %s", audio_file.filename, e)
        raise HTTPException(status_code=400, detail=str(e)) from e
