# Configuration

The service is configured with environment variables. All of them are optional.

| Variable                   | Default                    | Description                                                                    |
|----------------------------|----------------------------|--------------------------------------------------------------------------------|
| `ASR_LANGUAGES`            | all                        | Comma-separated languages to load and to choose from, see [Languages](#languages) |
| `ASR_CPU_THREADS`          | number of cores, at most 4 | CPU threads per model, see [Performance](#performance)                         |
| `ASR_BEAM_SIZE`            | `1`                        | Beam size used for decoding, see [Performance](#performance)                   |
| `ASR_PARAGRAPHS`           | `true`                     | Divide long transcripts into paragraphs                                        |
| `ASR_MAX_LOADED_MODELS`    | `4`                        | Models kept in memory; `0` means no limit, see [Memory](#memory)               |
| `MODEL_IDLE_TIMEOUT`       | `0`                        | Seconds of inactivity before a model is unloaded; `0` keeps it loaded          |
| `ASR_MODEL_PATH`           | `$XDG_CACHE_HOME/tinyasr`  | Model download directory                                                       |
| `XDG_CACHE_HOME`           | `~/.cache`                 | Base directory for downloaded data                                             |
| `HF_ENDPOINT`              | `https://huggingface.co`   | Hugging Face mirror to download the models from                                |
| `API_KEY`                  | unset                      | Require this key in the `X-API-Key` or `Authorization` header                  |
| `MCP_ENABLED`              | `true`                     | Serve the [MCP server](mcp.md) at `/mcp`                                       |
| `MCP_ALLOW_PRIVATE_URLS`   | `false`                    | Let MCP clients pass URLs on private networks, see [Security](mcp.md#security) |
| `SUBTITLE_MAX_LINE_WIDTH`  | unset                      | Maximum characters per subtitle line, see [Subtitles](#subtitles)              |
| `SUBTITLE_MAX_LINE_COUNT`  | unset                      | Maximum lines per subtitle, see [Subtitles](#subtitles)                        |
| `SUBTITLE_HIGHLIGHT_WORDS` | `false`                    | Underline the current word in subtitles, see [Subtitles](#subtitles)           |
| `MAX_UPLOAD_SIZE_MB`       | `0`                        | Largest accepted upload in MB; `0` means no limit, see [Limits](#limits)       |
| `MAX_PENDING_REQUESTS`     | `0`                        | Requests processed at once; `0` means no limit, see [Limits](#limits)          |
| `CORS_ALLOW_ORIGINS`       | unset                      | Comma-separated origins allowed to call the API from a browser                 |
| `ROOT_PATH`                | unset                      | URL prefix when served behind a reverse proxy, e.g. `/tinyasr`                 |
| `LOG_LEVEL`                | `INFO`                     | `DEBUG`, `INFO`, `WARNING` or `ERROR`                                          |

## Languages

By default, every [language](languages.md) is available: the service detects the language of each request, and downloads
and loads its model on first use.

`ASR_LANGUAGES` limits the service to the languages you need, for example `ASR_LANGUAGES=en,tr`. This has two benefits:

- Detection only chooses among these languages, which makes it more accurate, in particular for short clips and similar
  languages such as Turkish and Azerbaijani. With a single language, detection is skipped.
- Their models are downloaded and loaded at startup, so the first request does not wait for them.

For languages with several writing systems or dialects, name the one to use, e.g. `ASR_LANGUAGES=en,uz-Cyrl`.

Each request is transcribed in one language. Audio of only a fraction of a second can be too short to detect the
language, in which case the transcript is empty; pass the `language` for such clips.

## Performance

`ASR_CPU_THREADS` sets how many threads a model uses. TinyASR recommends as many as the CPU has fast cores: on CPUs that
also have slower efficiency cores, using those as well is often slower. Several requests are processed at the same time
and share the threads, so more cores help with many requests even when a single one does not use them all.

`ASR_BEAM_SIZE=4` is slightly more accurate for clear speech, but slower, and it can
[lose whole sentences of fast speech](https://github.com/dkaraush/tinyasr/issues/91).

## Memory

A loaded model uses about 50 MB. When more than `ASR_MAX_LOADED_MODELS` models are loaded, the least recently used one is
unloaded; loading it again takes less than a second. `MODEL_IDLE_TIMEOUT` unloads models that have not been used for that
many seconds.

## Subtitles

By default, the `srt` and `vtt` outputs contain one subtitle per segment, which is usually a sentence. Set both
`SUBTITLE_MAX_LINE_WIDTH` and `SUBTITLE_MAX_LINE_COUNT` to split them into lines of at most that many characters instead,
for example `42` and `2`. `SUBTITLE_HIGHLIGHT_WORDS=true` underlines each word as it is spoken.

## Limits

Every request keeps its decoded audio in memory, about 230 MB per hour of audio. On a shared or public server, set limits
so that load cannot exhaust the memory:

```shell
export MAX_UPLOAD_SIZE_MB=500       # larger uploads are rejected with 413 while they are being received
export MAX_PENDING_REQUESTS=4       # further requests are rejected with 503 until one finishes
```

Both limits are off by default.

## Browser Clients and Reverse Proxies

Browser-based applications can only call the API from another origin when that origin is allowed. List the origins
in `CORS_ALLOW_ORIGINS`, for example `CORS_ALLOW_ORIGINS=https://app.example.com,http://localhost:3000`, or `*` to
allow every origin.

When a reverse proxy serves the service under a path prefix and removes the prefix before forwarding requests, set
`ROOT_PATH` to that prefix (e.g. `ROOT_PATH=/tinyasr`) so that redirects, the documentation and the Swagger UI use
the right URLs.

## Authentication

When `API_KEY` is set, all API endpoints and the MCP server return `401 Unauthorized` unless the request includes the
key, either as `Authorization: Bearer <key>` or in the `X-API-Key` header. The documentation pages and `/health` remain
public.
