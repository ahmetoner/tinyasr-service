#!/usr/bin/env bash
# Starts a Docker image and transcribes a real recording with it: scripts/smoke_test.sh IMAGE
set -euo pipefail

audio=$(dirname "$0")/../tests/data/jfk.flac
container=$(docker run -d -p 127.0.0.1::9000 "$1")
trap 'status=$?; [ "$status" = 0 ] || docker logs "$container"; docker rm -f "$container" > /dev/null' EXIT
url=http://$(docker port "$container" 9000/tcp | head -n 1)

for _ in $(seq 120); do
    if curl -sf "$url/health" > /dev/null; then break; fi
    sleep 1
done

expect() {
    if grep -qF "$1" <<< "$2"; then echo "ok: $1"; else echo "expected '$1' in: $2"; exit 1; fi
}

transcript=$(curl -sS "$url/v1/audio/transcriptions" -F model=whisper-1 -F "file=@$audio" -F response_format=verbose_json)
expect 'what your country can do for you' "$transcript"
expect '"language":"english"' "$transcript"
expect '"language_code":"en"' "$(curl -sS "$url/detect-language" -F "audio_file=@$audio")"
expect '00:00:00,' "$(curl -sS "$url/asr?output=srt&language=en" -F "audio_file=@$audio")"
expect '"name":"transcribe"' "$(curl -sS "$url/mcp" -H 'Content-Type: application/json' \
    -H 'Accept: application/json, text/event-stream' -d '{"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}')"
