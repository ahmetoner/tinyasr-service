import json
import logging
import math
import time
from itertools import chain
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Security, UploadFile
from fastapi.responses import PlainTextResponse, StreamingResponse
from tinyasr_kit import SAMPLE_RATE, UnsupportedLanguageError

from app import service
from app.results import format_result, join_text, verbose_json

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", dependencies=[Security(service.verify_api_key)])

MODEL_IDS = ["whisper-1", "tinyasr"]


def openai_error(status_code: int, message: str, param: str | None = None, code: str | None = None):
    return HTTPException(status_code=status_code, detail={"message": message, "param": param, "code": code})


def _language_code(value: str) -> str:
    try:
        return service.asr_model.find_language(value)
    except UnsupportedLanguageError as e:
        raise openai_error(400, str(e), param="language", code="unsupported_language") from e


def _usage(duration: float) -> dict:
    return {"type": "duration", "seconds": math.ceil(duration)}


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


def _model_object(model_id: str) -> dict:
    return {"id": model_id, "object": "model", "created": 0, "owned_by": "tinyasr-service"}


@router.get("/models", tags=["Models"])
def list_models():
    return {"object": "list", "data": [_model_object(model_id) for model_id in MODEL_IDS]}


@router.get("/models/{model_id}", tags=["Models"])
def retrieve_model(model_id: str):
    if model_id not in MODEL_IDS:
        raise openai_error(404, f"The model '{model_id}' does not exist", param="model", code="model_not_found")
    return _model_object(model_id)


def _respond(result: dict, response_format: str, granularities: list[str]):
    usage = _usage(result["duration"])
    if response_format == "json":
        return {"text": result["text"], "usage": usage}
    if response_format == "verbose_json":
        return {**verbose_json(result, "segment" in granularities, "word" in granularities), "usage": usage}
    return PlainTextResponse(format_result(result, "txt" if response_format == "text" else response_format))


def _stream(segments, duration: float, filename: str, start: float):
    sent = []
    for segment in segments:
        yield _sse({"type": "transcript.text.delta", "delta": segment["formatted"] if sent else join_text([segment])})
        sent.append(segment)
    yield _sse({"type": "transcript.text.done", "text": join_text(sent), "usage": _usage(duration)})
    logger.info("Streamed %r (%.1fs of audio) in %.1fs", filename, duration, time.time() - start)


@router.post("/audio/transcriptions", tags=["Audio"], dependencies=[Depends(service.limit_pending_requests)])
def create_transcription(
    file: Annotated[UploadFile, File()],
    model: Annotated[str, Form(description="Any value is accepted; the model is chosen by the language")],
    language: Annotated[str | None, Form()] = None,
    languages: Annotated[list[str] | None, Form(alias="languages[]")] = None,
    prompt: Annotated[str | None, Form()] = None,
    keywords: Annotated[list[str] | None, Form(alias="keywords[]")] = None,
    response_format: Annotated[Literal["json", "text", "srt", "verbose_json", "vtt"], Form()] = "json",
    timestamp_granularities: Annotated[
        list[Literal["word", "segment"]], Form(alias="timestamp_granularities[]")
    ] = ["segment"],  # noqa: B006
    stream: Annotated[bool, Form()] = False,
):
    start = time.time()
    code = _language_code(language) if language else None
    candidates = [_language_code(item) for item in languages or []]
    audio = service.read_audio(file)
    duration = len(audio) / SAMPLE_RATE
    if stream:
        code = code or service.asr_model.choose_language(audio, candidates)
        segments = service.asr_model.segments(audio, code, prompt, keywords or [])
        # Recognize the first segment before the response starts, so that errors still get an error status
        first = next(segments, None)
        segments = chain([first], segments) if first else []
        return StreamingResponse(_stream(segments, duration, file.filename, start), media_type="text/event-stream")
    result = service.asr_model.transcribe(audio, code, prompt, keywords or [], candidates)
    logger.info(
        "Transcribed %r (%.1fs of audio, language %s, format %s) in %.1fs",
        file.filename, duration, result["language"], response_format, time.time() - start,
    )
    return _respond(result, response_format, timestamp_granularities)
