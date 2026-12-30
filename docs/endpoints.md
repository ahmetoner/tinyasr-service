# ASR API

These endpoints are compatible with [Whisper ASR Webservice](https://github.com/ahmetoner/whisper-asr-webservice), so
applications made for it can use TinyASR by changing the address. Both accept a file upload as `multipart/form-data` in
the `audio_file` field. Interactive documentation is available at `/docs`, and the OpenAPI schema at `/openapi.json`.

| Method | Path               | Description                                 |
|--------|--------------------|---------------------------------------------|
| `POST` | `/asr`             | Transcribe an audio file                    |
| `POST` | `/detect-language` | Detect the spoken language of an audio file |

## Transcription

`POST /asr`

### Parameters

| Name              | Type    | Default       | Description                                                              |
|-------------------|---------|---------------|--------------------------------------------------------------------------|
| `audio_file`      | file    | required      | Audio or video file                                                      |
| `language`        | string  | auto-detected | Language of the audio, e.g. `en`, see [Languages](languages.md)          |
| `output`          | string  | `txt`         | `txt`, `json`, `vtt`, `srt` or `tsv`                                     |
| `initial_prompt`  | string  | none          | Names and rare terms to prefer when they fit what is heard               |
| `word_timestamps` | boolean | `false`       | Include word-level timestamps in the JSON output                         |
| `encode`          | boolean | `true`        | Decode the file. Set to `false` to send raw PCM (see below)              |
| `task`            | string  | `transcribe`  | Only `transcribe`; TinyASR cannot translate                              |

All parameters except `audio_file` are query parameters. Other parameters of Whisper ASR Webservice, such as
`vad_filter` and `diarize`, are ignored.

### Examples

```shell
# Plain text transcript
curl -F "audio_file=@meeting.mp3" "http://localhost:9000/asr"

# SRT subtitles for a Turkish video
curl -F "audio_file=@video.mp4" "http://localhost:9000/asr?output=srt&language=tr" -o video.srt
```

### Output Formats

| `output` | Content type                | Description                                        |
|----------|-----------------------------|----------------------------------------------------|
| `txt`    | `text/plain`                | Plain transcript, with paragraphs if it is long    |
| `json`   | `application/json`          | Full result with segments, timestamps and metadata |
| `vtt`    | `text/vtt`                  | WebVTT subtitles                                   |
| `srt`    | `application/x-subrip`      | SubRip subtitles                                   |
| `tsv`    | `text/tab-separated-values` | Segment start, end (in milliseconds) and text      |

The JSON output follows OpenAI's `verbose_json` format:

- `task`: always `transcribe`
- `language`: the detected or requested language, as a lowercase name such as `english`, or `unknown` without speech
- `duration`: the length of the audio in seconds
- `text`: the full transcript
- `segments`: one entry per segment with `id`, `start`, `end` and `text`. The decoding statistics of OpenAI's format,
  such as `avg_logprob`, are present but always `0`, because TinyASR does not report them.
- `words`: word timestamps with `word`, `start` and `end`, included when `word_timestamps` is enabled

### Input

With `encode=true` (the default), any audio or video format supported by FFmpeg is accepted, including MP3, WAV,
FLAC, OGG, Opus, M4A, MP4, MOV, MKV and WebM. The file is decoded in-process with PyAV and converted to 16 kHz mono
before transcription.

With `encode=false`, the file must be raw 16-bit little-endian mono PCM at 16 kHz. This skips decoding and is useful
when the client already has decoded audio.

## Language Detection

`POST /detect-language`

Detects the language from the first 30 seconds of speech; silence, noise and music are skipped.

| Name         | Type    | Default  | Description         |
|--------------|---------|----------|---------------------|
| `audio_file` | file    | required | Audio or video file |
| `encode`     | boolean | `true`   | Decode the file     |

```shell
curl -F "audio_file=@audio.mp3" "http://localhost:9000/detect-language"
```

```json
{
  "detected_language": "english",
  "language_code": "en",
  "confidence": 0.88
}
```

If nobody speaks in the audio, `detected_language` and `language_code` are `null` and `confidence` is `0`.

## Health Check

The service starts accepting connections right away and loads the models in the background. Until they are loaded,
`GET /health` returns `503` with `{"status": "loading"}`, and other requests wait. Afterwards it returns
`{"status": "ok"}`. It does not require the API key, so container orchestrators and load balancers can use it.

## Authentication

When the `API_KEY` environment variable is set, both endpoints require the key in the `X-API-Key` header or as
`Authorization: Bearer <key>`. The documentation pages stay public, and the Swagger UI provides an **Authorize** button
to enter the key.

```shell
curl -H "X-API-Key: your-secret-key" -F "audio_file=@audio.mp3" "http://localhost:9000/asr"
```

## Errors

| Status | Cause                                                                                        |
|--------|----------------------------------------------------------------------------------------------|
| `400`  | The file could not be decoded or contains no audio                                           |
| `401`  | `API_KEY` is set and the key is missing or wrong                                             |
| `413`  | The upload is larger than `MAX_UPLOAD_SIZE_MB`                                               |
| `422`  | A parameter has an invalid value, e.g. an unknown `output` or `language`                     |
| `503`  | `MAX_PENDING_REQUESTS` requests are already being processed, or a model cannot be downloaded |

Error responses are JSON objects with a `detail` field describing the problem, except `413`, which is plain text.
