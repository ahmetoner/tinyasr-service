import json
from collections.abc import Iterator

from tinyasr_kit import Segment
from tinyasr_kit.languages import LANGUAGES_WITHOUT_SPACES, base_code, language_name

from app.config import CONFIG

# Fields of OpenAI's segments that tinyasr has no values for
UNREPORTED_FIELDS = {
    "seek": 0, "tokens": [], "temperature": 0.0, "avg_logprob": 0.0, "compression_ratio": 0.0, "no_speech_prob": 0.0
}  # fmt: skip


def build_segment(index: int, segment: Segment) -> dict:
    """
    Turns a segment of tinyasr-kit into one like Whisper's, whose words and texts carry their leading space.
    "formatted" is the text with its line and paragraph breaks, which "text" and the words do not contain.
    """
    space = "" if base_code(segment.language) in LANGUAGES_WITHOUT_SPACES else " "
    words = [
        {"word": space + word.text.lstrip("\n") if word.text.startswith("\n") else word.text}
        | {"start": word.start, "end": word.end}
        for word in segment.words
    ]
    return {
        "id": index,
        "start": segment.start,
        "end": segment.end,
        "text": "".join(word["word"] for word in words),
        "formatted": "".join(word.text for word in segment.words),
        "words": words,
    }


def join_text(segments: list[dict]) -> str:
    return "".join(segment["formatted"] for segment in segments).strip()


def build_result(segments: list[dict], language: str | None, duration: float) -> dict:
    return {"language": language, "duration": duration, "text": join_text(segments), "segments": segments}


def verbose_json(result: dict, segments: bool = True, words: bool = False) -> dict:
    """OpenAI's verbose_json format."""
    output = {
        "task": "transcribe",
        "language": language_name(result["language"]) if result["language"] else "unknown",
        "duration": result["duration"],
        "text": result["text"],
    }
    if segments:
        output["segments"] = [
            {key: segment[key] for key in ("id", "start", "end", "text")} | UNREPORTED_FIELDS
            for segment in result["segments"]
        ]
    if words:
        output["words"] = [
            {**word, "word": word["word"].strip()} for segment in result["segments"] for word in segment["words"]
        ]
    return output


def _timestamp(seconds: float, decimal_marker: str, always_include_hours: bool) -> str:
    milliseconds = round(seconds * 1000)
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    seconds, milliseconds = divmod(milliseconds, 1000)
    prefix = f"{hours:02d}:" if always_include_hours or hours else ""
    return f"{prefix}{minutes:02d}:{seconds:02d}{decimal_marker}{milliseconds:03d}"


def _split_into_cues(words: list[dict]) -> Iterator[list[list[dict]]]:
    """Yields cues as lists of lines of words, limited by SUBTITLE_MAX_LINE_WIDTH and SUBTITLE_MAX_LINE_COUNT."""
    if not (CONFIG.SUBTITLE_MAX_LINE_WIDTH and CONFIG.SUBTITLE_MAX_LINE_COUNT):
        yield [words]
        return
    lines, width = [[]], 0
    for word in words:
        if lines[-1] and width + len(word["word"]) > CONFIG.SUBTITLE_MAX_LINE_WIDTH:
            if len(lines) == CONFIG.SUBTITLE_MAX_LINE_COUNT:
                yield lines
                lines = []
            lines.append([])
        if not lines[-1]:
            width = -1 if word["word"].startswith(" ") else 0
        lines[-1].append(word)
        width += len(word["word"])
    yield lines


def _render(lines: list[list[dict]], highlighted: dict | None = None) -> str:
    def text(word):
        stripped = word["word"].strip()
        return word["word"].replace(stripped, f"<u>{stripped}</u>") if word is highlighted else word["word"]

    return "\n".join("".join(text(word) for word in line).strip() for line in lines).replace("-->", "->")


def _cues(result: dict) -> Iterator[tuple[float, float, str]]:
    for segment in result["segments"]:
        for lines in _split_into_cues(segment["words"]):
            words = [word for line in lines for word in line]
            if CONFIG.SUBTITLE_HIGHLIGHT_WORDS:
                ends = [word["start"] for word in words[1:]] + [words[-1]["end"]]
                for word, end in zip(words, ends, strict=True):
                    yield word["start"], end, _render(lines, word)
            else:
                yield words[0]["start"], words[-1]["end"], _render(lines)


def _srt(result: dict) -> str:
    return "".join(
        f"{number}\n{_timestamp(start, ',', True)} --> {_timestamp(end, ',', True)}\n{text}\n\n"
        for number, (start, end, text) in enumerate(_cues(result), start=1)
    )


def _vtt(result: dict) -> str:
    return "WEBVTT\n\n" + "".join(
        f"{_timestamp(start, '.', False)} --> {_timestamp(end, '.', False)}\n{text}\n\n"
        for start, end, text in _cues(result)
    )


def _tsv(result: dict) -> str:
    rows = [
        f"{round(segment['start'] * 1000)}\t{round(segment['end'] * 1000)}\t{segment['text'].strip()}\n"
        for segment in result["segments"]
    ]
    return "start\tend\ttext\n" + "".join(rows)


def format_result(result: dict, output: str, words: bool = False) -> str:
    if output == "json":
        return json.dumps(verbose_json(result, words=words), ensure_ascii=False)
    if output == "txt":
        return result["text"] + "\n"
    return {"srt": _srt, "vtt": _vtt, "tsv": _tsv}[output](result)
