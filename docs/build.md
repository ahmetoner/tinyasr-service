# Development

## Requirements

- Python 3.12 or 3.13
- [uv](https://docs.astral.sh/uv/)

Languages, model downloads, audio decoding and the TinyASR library itself come from
[tinyasr-kit](https://github.com/ahmetoner/tinyasr-kit).

## Request Flow

```mermaid
flowchart LR
    openai["/v1/audio/transcriptions"] --> decode
    asr["/asr"] --> decode
    mcp["/mcp"] --> fetch["Fetch URL or data URI"] --> decode
    decode["Decode to 16 kHz mono<br>(PyAV)"] --> known{Language given?}
    known -- no --> detect["Detect the language<br>(tinylid)"] --> model
    known -- yes --> model["Load the model of the language,<br>download it if needed"]
    model --> recognize["Recognize segment by segment<br>(tinyasr)"] --> format["Text, JSON, SRT, VTT, TSV<br>or event stream"]
```

## Project Structure

| Path                               | Responsibility                                                           |
|------------------------------------|--------------------------------------------------------------------------|
| `app/webservice.py`                | FastAPI application, `/asr` and `/detect-language`, CLI entry point      |
| `app/openai_api.py`                | OpenAI-compatible endpoints                                              |
| `app/mcp_server.py`                | MCP tools, the `/mcp` endpoint and the stdio entry point                 |
| `app/remote_audio.py`              | Opens the URLs, data URIs and files that MCP clients pass                |
| `app/service.py`                   | What the APIs share: the engine, API key check and request limit         |
| `app/asr_models/tinyasr_engine.py` | Loads and unloads the models of tinyasr-kit, and transcribes with them   |
| `app/results.py`                   | Segments and output formats                                              |
| `app/config.py`                    | Reads the environment variables                                          |
| `app/utils.py`                     | Reads audio files and raw PCM                                            |

## Install

```shell
uv sync
```

## Run

```shell
uv run tinyasr-service --host 0.0.0.0 --port 9000
```

Configure the service with the [environment variables](environmental-variables.md), for example
`ASR_LANGUAGES=en uv run tinyasr-service`.

## Test and Lint

```shell
uv run pytest
uv run ruff check app scripts tests
```

The tests replace the TinyASR library with a stub, so they run without downloading models. To test a
Docker image with the real library, models and a recording:

```shell
docker build -t tinyasr-service .
scripts/smoke_test.sh tinyasr-service
```

## Docker Compose

```shell
docker compose up --build
```

The Compose file mounts `./app` into the container, so code changes take effect after a restart without a rebuild.

## Updating TinyASR

The library and its models come with tinyasr-kit. Raise its version in `pyproject.toml`, run
`uv lock --upgrade-package tinyasr-kit`, then build the image and run the smoke test.

## Documentation

```shell
uv run mkdocs serve
```

The site is served at <http://localhost:8000> and reloads on changes.

## Releases

Pushing a version tag publishes the Docker images, creates a GitHub release and deploys this documentation.
Pushing to the `debug` branch publishes the `debug` image for testing.

Each architecture is built on a native GitHub runner, tested with a real recording and scanned with Trivy before the
multi-platform tags are published, so a failure never updates a published tag. The per-architecture images stay
available as `<tag>-amd64` and `<tag>-arm64`. Builds of the `debug` branch reuse the layer cache stored in the
`buildcache-*` tags; version tags are always built from scratch.

The workflow needs the repository secrets `DOCKER_USER` and `DOCKER_PASSWORD`. The image is named after the repository.
