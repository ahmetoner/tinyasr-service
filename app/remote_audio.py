"""Opens the audio that MCP clients refer to: URLs, data URIs and, for local servers, files."""

import base64
import binascii
import http.client
import socket
import tempfile
from ipaddress import IPv4Address, IPv6Address, ip_address, ip_network
from pathlib import Path
from typing import BinaryIO
from urllib.error import URLError
from urllib.request import (
    HTTPDefaultErrorHandler,
    HTTPErrorProcessor,
    HTTPHandler,
    HTTPRedirectHandler,
    HTTPSHandler,
    OpenerDirector,
    Request,
)

from app.config import CONFIG

TIMEOUT = 30
# Downloads need some limit even without MAX_UPLOAD_SIZE_MB, because they are written to the disk
DEFAULT_MAX_DOWNLOAD_MB = 1024
NAT64 = ip_network("64:ff9b::/96")


def _is_public(address: str) -> bool:
    ip = ip_address(address.split("%")[0])
    if isinstance(ip, IPv6Address):
        # These contain an IPv4 address, which is where the connection really goes
        embedded = IPv4Address(int(ip) & 0xFFFFFFFF) if ip in NAT64 else ip.ipv4_mapped or ip.sixtofour
        ip = embedded or ip
    return ip.is_global and not ip.is_multicast


def _connect(address: tuple[str, int], timeout=TIMEOUT, source_address=None) -> socket.socket:
    """
    Replaces socket.create_connection() for every connection, including those to follow redirects. It connects to the
    address it has checked, so the name cannot resolve to a different one in between.
    """
    host, port = address
    resolved = [info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]
    if not CONFIG.MCP_ALLOW_PRIVATE_URLS and not all(_is_public(ip) for ip in resolved):
        raise PermissionError(f"{host} is on a private network. Set MCP_ALLOW_PRIVATE_URLS=true to allow this.")
    for index, ip in enumerate(resolved):
        try:
            return socket.create_connection((ip, port), timeout, source_address)
        except OSError:
            if index == len(resolved) - 1:
                raise


class _HTTPConnection(http.client.HTTPConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = _connect


class _HTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = _connect


class _HTTPHandler(HTTPHandler):
    def http_open(self, request):
        return self.do_open(_HTTPConnection, request)


class _HTTPSHandler(HTTPSHandler):
    def https_open(self, request):
        return self.do_open(_HTTPSConnection, request, context=self._context)


# Unlike build_opener(), this leaves out the handlers for file:, ftp: and data: URLs and for proxies
_opener = OpenerDirector()
for _handler in (_HTTPHandler, _HTTPSHandler, HTTPRedirectHandler, HTTPDefaultErrorHandler, HTTPErrorProcessor):
    _opener.add_handler(_handler())


def _download(url: str) -> BinaryIO:
    limit = CONFIG.MAX_UPLOAD_SIZE_MB or DEFAULT_MAX_DOWNLOAD_MB
    file = tempfile.TemporaryFile()  # noqa: SIM115
    try:
        with _opener.open(Request(url, headers={"User-Agent": "tinyasr-service"}), timeout=TIMEOUT) as response:
            while chunk := response.read(1 << 20):
                file.write(chunk)
                if file.tell() > limit * 1024 * 1024:
                    raise ValueError(f"The file is larger than {limit} MB")
    except BaseException:
        file.close()
        raise
    file.seek(0)
    return file


def _decode_data_uri(uri: str) -> BinaryIO:
    header, _, data = uri.partition(",")
    if not header.endswith(";base64"):
        raise ValueError("Data URIs must be base64-encoded, e.g. data:audio/wav;base64,...")
    file = tempfile.SpooledTemporaryFile()  # noqa: SIM115
    file.write(base64.b64decode(data, validate=True))
    file.seek(0)
    return file


def open_audio(source: str, allow_files: bool) -> BinaryIO:
    """Raises ValueError with a message for the client if the source cannot be opened."""
    scheme = source.partition(":")[0].lower()
    try:
        if scheme in ("http", "https"):
            return _download(source)
        if scheme == "data":
            return _decode_data_uri(source)
        if allow_files:
            return Path(source.removeprefix("file://")).expanduser().open("rb")
    except binascii.Error as e:
        raise ValueError(f"Invalid base64 data: {e}") from e
    except (URLError, http.client.HTTPException, OSError) as e:
        raise ValueError(f"Could not open {source[:200]}: {getattr(e, 'reason', None) or e}") from e
    raise ValueError("The audio must be an http(s) URL or a base64 data URI")
