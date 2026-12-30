Changelog
=========

Unreleased
----------

### Added

- OpenAI-compatible API: `/v1/audio/transcriptions` and `/v1/models`, with word timestamps and streaming
- `/asr` and `/detect-language` endpoints compatible with Whisper ASR Webservice
- MCP server with the tools `transcribe`, `detect_language` and `list_languages`, at `/mcp` and over stdio
- Transcription in 73 languages with TinyASR, with automatic language detection
- Models are downloaded and loaded on first use, or at startup for the languages in `ASR_LANGUAGES`
- Docker images for amd64 and arm64
