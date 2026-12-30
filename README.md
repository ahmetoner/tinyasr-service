# TinyASR Service

[![Release](https://img.shields.io/github/v/release/ahmetoner/tinyasr-service.svg)](https://github.com/ahmetoner/tinyasr-service/releases)
[![Docker Pulls](https://img.shields.io/docker/pulls/onerahmet/tinyasr-service.svg)](https://hub.docker.com/r/onerahmet/tinyasr-service)
[![Test](https://img.shields.io/github/actions/workflow/status/ahmetoner/tinyasr-service/test.yml?label=test)](https://github.com/ahmetoner/tinyasr-service/actions/workflows/test.yml)
[![License](https://img.shields.io/github/license/ahmetoner/tinyasr-service.svg)](LICENCE)

A self-hosted REST API and MCP server for speech recognition and language identification based on
[TinyASR](https://github.com/dkaraush/tinyasr). It runs as a Docker container on any CPU, without a GPU.

## Features

- OpenAI-compatible API: works with the OpenAI SDKs and any application that lets you set the OpenAI base URL
- [MCP](https://modelcontextprotocol.io) server that lets AI assistants transcribe audio, over HTTP and stdio
- 73 languages, with models of 30–40 MB that are downloaded when a language is first used
- Detects the spoken language and picks the right model for it
- Output as plain text with paragraphs, JSON, WebVTT, SRT or TSV, with word-level timestamps
- Streams the transcript while it is being recognized
- Accepts any audio or video file FFmpeg can decode, decoded in-process with PyAV
- Drop-in replacement for the `/asr` and `/detect-language` endpoints of [Whisper ASR Webservice](https://github.com/ahmetoner/whisper-asr-webservice)
- Optional API key authentication
- Interactive API documentation (Swagger UI)

TinyASR only transcribes. For translation or speaker diarization, use
[Whisper ASR Webservice](https://github.com/ahmetoner/whisper-asr-webservice).

## Quick Start

```shell
docker run -d -p 9000:9000 -v tinyasr-cache:/root/.cache onerahmet/tinyasr-service:latest
```

The image is available for amd64 and arm64. Open <http://localhost:9000/docs> to use the API from your browser, or send
a request directly:

```shell
curl http://localhost:9000/v1/audio/transcriptions -F model=whisper-1 -F file=@audio.mp3
```

Or use any OpenAI SDK by setting its base URL:

```python
from openai import OpenAI

client = OpenAI(base_url="http://localhost:9000/v1", api_key="unused")
print(client.audio.transcriptions.create(model="whisper-1", file=open("audio.mp3", "rb")).text)
```

## MCP

The service is also an MCP server, at `http://localhost:9000/mcp`. For example, to add it to Claude Code:

```shell
claude mcp add --transport http tinyasr http://localhost:9000/mcp
```

It can also run locally over stdio with access to your audio files. See the
[MCP documentation](https://ahmetoner.github.io/tinyasr-service/mcp/).

## Configuration

The most common settings are listed below. See the [configuration reference](https://ahmetoner.github.io/tinyasr-service/environmental-variables/) for all of them.

| Variable                | Default                     | Description                                                              |
|-------------------------|-----------------------------|--------------------------------------------------------------------------|
| `ASR_LANGUAGES`         | all                         | Languages to load at startup and to choose from when detecting, e.g. `en,tr` |
| `ASR_CPU_THREADS`       | number of cores, at most 4  | CPU threads per model                                                    |
| `ASR_MAX_LOADED_MODELS` | `4`                         | Models kept in memory, about 50 MB each                                  |
| `MODEL_IDLE_TIMEOUT`    | `0`                         | Seconds of inactivity before a model is unloaded                         |
| `API_KEY`               | unset                       | Require this key in the `X-API-Key` or `Authorization` header            |
| `MCP_ENABLED`           | `true`                      | Serve the MCP server at `/mcp`                                           |

If you know which languages your audio is in, set `ASR_LANGUAGES`: detection is more accurate with fewer candidates.

## Documentation

Full documentation is available at <https://ahmetoner.github.io/tinyasr-service>.

## Development

Requires Python 3.12 or 3.13 and [uv](https://docs.astral.sh/uv/).

```shell
uv sync
uv run tinyasr-service --host 0.0.0.0 --port 9000
uv run pytest
```

The recognition itself is in [tinyasr-kit](https://github.com/ahmetoner/tinyasr-kit), which can also be used directly from
Python. See the [development guide](https://ahmetoner.github.io/tinyasr-service/build/) for more.

## Support

Report bugs and request features on [GitHub Issues](https://github.com/ahmetoner/tinyasr-service/issues). Problems with
the recognition itself are best reported to [TinyASR](https://github.com/dkaraush/tinyasr/issues).

## License

Released under the [MIT License](LICENCE). [TinyASR](https://github.com/dkaraush/tinyasr) and its models are licensed
under the [Apache License 2.0](https://github.com/dkaraush/tinyasr/blob/main/LICENSE). Audio is decoded with
[PyAV](https://pyav.org), which bundles [FFmpeg](https://ffmpeg.org) libraries licensed under the
[LGPL v3](https://www.gnu.org/licenses/lgpl-3.0.html).
