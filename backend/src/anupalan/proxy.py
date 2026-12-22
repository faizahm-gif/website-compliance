"""A proxy on this machine that the crawler's browser sends all its traffic through.

It refuses connections to private networks. Checking here, rather than before
opening a page, also covers redirects, images, scripts and frames. It connects to
the exact address it checked, so a host name can't point elsewhere a moment later.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from anupalan.addresses import resolve_allowed
from anupalan.settings import Settings

CONNECT_TIMEOUT_SECONDS = 10


@asynccontextmanager
async def filtering_proxy(settings: Settings) -> AsyncIterator[str]:
    """Run the proxy and yield its address."""
    connections: set[asyncio.Task] = set()

    async def on_connect(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        connections.add(asyncio.current_task())
        try:
            await _handle(reader, writer, settings)
        except (OSError, ValueError, UnicodeError, TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            pass  # Refused, unreachable or broken off. The browser sees a closed connection.
        except asyncio.CancelledError:
            pass  # The crawl is over.
        finally:
            connections.discard(asyncio.current_task())
            writer.close()

    server = await asyncio.start_server(on_connect, "127.0.0.1", 0)
    try:
        yield f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}"
    finally:
        server.close()
        for connection in list(connections):
            connection.cancel()
        await asyncio.gather(*connections, return_exceptions=True)


async def _handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, settings: Settings) -> None:
    head = await reader.readuntil(b"\r\n\r\n")
    request, *headers = head[:-4].split(b"\r\n")
    method, target, version = request.split(b" ")
    if method == b"CONNECT":
        parts = urlsplit(b"//" + target)
        upstream = await _connect(parts.hostname.decode(), parts.port or 443, settings)
        writer.write(b"HTTP/1.1 200 Connection established\r\n\r\n")
    else:
        parts = urlsplit(target)
        upstream = await _connect(parts.hostname.decode(), parts.port or 80, settings)
        path = (parts.path or b"/") + (b"?" + parts.query if parts.query else b"")
        # One request per connection, so that the next one, perhaps for another host, is checked too.
        kept = [h for h in headers if h.split(b":")[0].lower() not in (b"connection", b"proxy-connection")]
        upstream[1].write(b"\r\n".join([b" ".join([method, path, version]), *kept, b"Connection: close"]) + b"\r\n\r\n")
    up_reader, up_writer = upstream
    try:
        async with asyncio.TaskGroup() as group:
            sending = group.create_task(_copy(reader, up_writer))
            await _copy(up_reader, writer)
            sending.cancel()
    finally:
        up_writer.close()


async def _connect(host: str, port: int, settings: Settings) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
    error: OSError | None = None
    for address in await asyncio.to_thread(resolve_allowed, host, settings):
        try:
            async with asyncio.timeout(CONNECT_TIMEOUT_SECONDS):
                return await asyncio.open_connection(address, port)
        except OSError as e:  # Includes TimeoutError.
            error = e
    raise error or OSError(f"No address for {host}")


async def _copy(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except OSError:
        pass
