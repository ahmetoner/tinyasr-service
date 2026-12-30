# MCP Server

The service is a [Model Context Protocol](https://modelcontextprotocol.io) server, so AI assistants can transcribe audio
with it.

| Tool              | Description                                                                                        |
|-------------------|----------------------------------------------------------------------------------------------------|
| `transcribe`      | Transcribes an audio or video file as text, SRT or WebVTT, optionally with a `language` and `context` |
| `detect_language` | Detects the spoken language of an audio or video file                                              |
| `list_languages`  | Lists the languages that can be transcribed                                                        |

There are two ways to connect: to the running web service over HTTP, or by starting a local server over stdio. The
difference is which audio the assistant can use:

| Audio source                                   | HTTP | stdio |
|------------------------------------------------|------|-------|
| URL of an audio or video file                  | yes  | yes   |
| Base64 data URI (`data:audio/wav;base64,...`)  | yes  | yes   |
| Path of a local file                           | no   | yes   |

URLs must point directly to a media file, not to a web page with a player.

## HTTP

The web service serves the MCP server at `/mcp` with the Streamable HTTP transport.

=== "Claude Code"

    ```shell
    claude mcp add --transport http tinyasr http://localhost:9000/mcp
    ```

    With an API key:

    ```shell
    claude mcp add --transport http tinyasr http://localhost:9000/mcp --header "Authorization: Bearer your-api-key"
    ```

=== "Cursor"

    ```json
    {
      "mcpServers": {
        "tinyasr": {
          "url": "http://localhost:9000/mcp",
          "headers": { "Authorization": "Bearer your-api-key" }
        }
      }
    }
    ```

=== "VS Code"

    ```json
    {
      "servers": {
        "tinyasr": {
          "type": "http",
          "url": "http://localhost:9000/mcp",
          "headers": { "Authorization": "Bearer your-api-key" }
        }
      }
    }
    ```

Leave out the header if `API_KEY` is not set.

## stdio

The `tinyasr-mcp` command runs the server over stdio. With Docker, mount the directory with your audio files; the
assistant refers to them by their path inside the container, here `/audio`:

=== "Claude Code"

    ```shell
    claude mcp add tinyasr -- docker run -i --rm \
      -v tinyasr-cache:/root/.cache -v "$HOME/Recordings:/audio:ro" \
      --entrypoint tinyasr-mcp onerahmet/tinyasr-service:latest
    ```

=== "Claude Desktop"

    ```json
    {
      "mcpServers": {
        "tinyasr": {
          "command": "docker",
          "args": [
            "run", "-i", "--rm",
            "-v", "tinyasr-cache:/root/.cache",
            "-v", "/Users/you/Recordings:/audio:ro",
            "--entrypoint", "tinyasr-mcp",
            "onerahmet/tinyasr-service:latest"
          ]
        }
      }
    }
    ```

The [environment variables](environmental-variables.md) apply to this command as well, e.g. `-e ASR_LANGUAGES=en,tr`.

## Security

- When `API_KEY` is set, `/mcp` requires it like the rest of the API.
- URLs that lead to private or local network addresses are refused, including through redirects, so that the tools
  cannot be used to reach services in your network. `MCP_ALLOW_PRIVATE_URLS=true` allows them, for example to
  transcribe files from a local media server.
- Requests from websites are refused unless their origin is listed in `CORS_ALLOW_ORIGINS`.
- Downloads are limited to `MAX_UPLOAD_SIZE_MB`, or to 1 GB if it is not set. Requests to `/mcp`, which contain the
  data URIs, are limited to `MAX_UPLOAD_SIZE_MB`, or to 64 MB if it is not set.
- `MCP_ENABLED=false` turns the server at `/mcp` off.
