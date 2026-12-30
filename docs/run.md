# Installation

The service is published on [Docker Hub](https://hub.docker.com/r/onerahmet/tinyasr-service) as
`onerahmet/tinyasr-service`.

| Tag         | Platforms                    | Description        |
|-------------|------------------------------|--------------------|
| `latest`    | `linux/amd64`, `linux/arm64` | Latest release     |
| `<version>` | `linux/amd64`, `linux/arm64` | A specific release |

Pin a version tag in production so that upgrades happen only when you choose. All releases are listed on the
[releases page](https://github.com/ahmetoner/tinyasr-service/releases).

## Docker

```shell
docker run -d -p 9000:9000 \
  -e ASR_LANGUAGES=en,tr \
  -v tinyasr-cache:/root/.cache \
  onerahmet/tinyasr-service:latest
```

`ASR_LANGUAGES` is optional, see [Languages](environmental-variables.md#languages). TinyASR has no GPU support, and it
does not need one: it is much faster than real time on a few CPU cores.

## Docker Compose

```yaml
services:
  tinyasr:
    image: onerahmet/tinyasr-service:latest
    environment:
      - ASR_LANGUAGES=en,tr
    ports:
      - "9000:9000"
    volumes:
      - tinyasr-cache:/root/.cache

volumes:
  tinyasr-cache:
```

## Model Cache

Models are downloaded from [Hugging Face](https://huggingface.co/TelegramMessenger/TinyASR) and verified with a
checksum. Mount a volume at `/root/.cache`, as above, to keep them between container restarts. Each release of the
service uses one version of the models, so an upgrade can download them again into a new directory.

## Running Offline

Once the models are in the cache, the service does not access the internet. Start it once with internet access and
`ASR_LANGUAGES` set to the languages you need, which downloads their models, and wait until `/health` reports `ok`.

To download the models from a mirror, set `HF_ENDPOINT` to its address.

## Running as a Non-Root User

The image runs as root by default. To run as another user, set `XDG_CACHE_HOME` to a directory that user can write to
and mount the cache there:

```shell
mkdir -p cache
docker run -d -p 9000:9000 \
  --user "$(id -u):$(id -g)" \
  -e XDG_CACHE_HOME=/cache \
  -v $PWD/cache:/cache \
  onerahmet/tinyasr-service:latest
```

## Verify

Once the container is running, open <http://localhost:9000/docs> to see the interactive API documentation.
