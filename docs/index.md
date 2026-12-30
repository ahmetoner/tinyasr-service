# TinyASR Service

TinyASR Service is a self-hosted REST API and MCP server for speech recognition and language identification based on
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

Open <http://localhost:9000/docs> to use the API from your browser, or send a request directly:

```shell
curl http://localhost:9000/v1/audio/transcriptions -F model=whisper-1 -F file=@audio.mp3
```

## Next Steps

- [Installation](run.md): Docker images, model caching and offline use
- [OpenAI API](openai.md): the OpenAI-compatible endpoints and SDK examples
- [ASR API](endpoints.md): the endpoints compatible with Whisper ASR Webservice
- [MCP Server](mcp.md): connecting AI assistants
- [Languages](languages.md): language codes and models
- [Configuration](environmental-variables.md): all environment variables
- [Development](build.md): running from source, tests and building images

## Support

Report bugs and request features on [GitHub Issues](https://github.com/ahmetoner/tinyasr-service/issues). Problems with
the recognition itself are best reported to [TinyASR](https://github.com/dkaraush/tinyasr/issues).

## License

Released under the [MIT License](licence.md). [TinyASR](https://github.com/dkaraush/tinyasr) and its models are licensed
under the [Apache License 2.0](https://github.com/dkaraush/tinyasr/blob/main/LICENSE). Audio is decoded with
[PyAV](https://pyav.org), which bundles [FFmpeg](https://ffmpeg.org) libraries licensed under the
[LGPL v3](https://www.gnu.org/licenses/lgpl-3.0.html).
