import json

import pytest
from tinyasr_kit import Segment, Word

from app.config import CONFIG
from app.results import build_result, build_segment, format_result


def words(text: str, start: float = 0.0, separator: str = " ") -> list[Word]:
    """The first word starts with the separator, the others with a space."""
    return [
        Word((" " if index else separator) + word, start + index / 2, start + index / 2 + 0.4)
        for index, word in enumerate(text.split())
    ]


def result(*segments: list[Word], language="en"):
    built = [build_segment(index, Segment(words, language)) for index, words in enumerate(segments)]
    return build_result(built, language, 9.0)


def test_text_joins_words_and_segments_with_spaces():
    output = result(words("Hello world."), words("Bye.", 2))
    assert output["text"] == "Hello world. Bye."
    assert [segment["text"] for segment in output["segments"]] == [" Hello world.", " Bye."]


def test_text_of_languages_without_spaces():
    assert result(words("你好。", separator=""), words("再见。", separator=""), language="zh-Hans")["text"] == "你好。再见。"


def test_paragraph_breaks_are_only_in_the_text():
    output = result(words("First."), words("Second. End.", 2, separator="\n\n"))
    assert output["text"] == "First.\n\nSecond. End."
    assert output["segments"][1]["text"] == " Second. End."
    assert [word["word"] for word in output["segments"][1]["words"]] == [" Second.", " End."]
    assert "\n\nSecond." not in format_result(output, "srt")


def test_paragraph_break_in_languages_without_spaces():
    output = result(words("你好。", separator=""), words("再见。", separator="\n\n"), language="zh-Hans")
    assert output["text"] == "你好。\n\n再见。"
    assert output["segments"][1]["text"] == "再见。"


def test_formats():
    output = result(words("Hello world."), words("Bye.", 3600))
    assert format_result(output, "txt") == "Hello world. Bye.\n"
    assert format_result(output, "tsv") == "start\tend\ttext\n0\t900\tHello world.\n3600000\t3600400\tBye.\n"
    assert format_result(output, "srt") == (
        "1\n00:00:00,000 --> 00:00:00,900\nHello world.\n\n2\n01:00:00,000 --> 01:00:00,400\nBye.\n\n"
    )
    assert format_result(output, "vtt") == (
        "WEBVTT\n\n00:00.000 --> 00:00.900\nHello world.\n\n01:00:00.000 --> 01:00:00.400\nBye.\n\n"
    )


def test_json_format():
    output = json.loads(format_result(result(words("Hello world.")), "json", words=True))
    assert output["task"] == "transcribe" and output["language"] == "english" and output["duration"] == 9.0
    assert output["segments"][0]["tokens"] == [] and output["segments"][0]["no_speech_prob"] == 0.0
    assert output["words"][0] == {"word": "Hello", "start": 0.0, "end": 0.4}
    assert "words" not in json.loads(format_result(result(words("Hello world.")), "json"))


@pytest.mark.parametrize("output", ["txt", "srt", "vtt", "tsv", "json"])
def test_formats_without_speech(output):
    assert isinstance(format_result(build_result([], None, 3.0), output), str)


def test_subtitles_are_split_into_lines(monkeypatch):
    monkeypatch.setattr(CONFIG, "SUBTITLE_MAX_LINE_WIDTH", 11)
    monkeypatch.setattr(CONFIG, "SUBTITLE_MAX_LINE_COUNT", 2)
    srt = format_result(result(words("Hello world this is a longer sentence.")), "srt")
    assert [cue.split("\n", 2)[2] for cue in srt.strip().split("\n\n")] == ["Hello world\nthis is a", "longer\nsentence."]


def test_subtitles_highlight_words(monkeypatch):
    monkeypatch.setattr(CONFIG, "SUBTITLE_HIGHLIGHT_WORDS", True)
    srt = format_result(result(words("Hello world.")), "srt")
    assert "00:00:00,000 --> 00:00:00,500\n<u>Hello</u> world." in srt
    assert "00:00:00,500 --> 00:00:00,900\nHello <u>world.</u>" in srt
