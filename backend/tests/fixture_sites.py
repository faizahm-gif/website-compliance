"""Serves the websites in tests/sites on this machine, one port each."""

import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SITES = Path(__file__).parent / "sites"


@contextmanager
def _serve(respond):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            status, body = respond(self.path)
            location = body if status == 302 else None
            try:
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                if location:
                    self.send_header("Location", location.decode())
                self.end_headers()
                self.wfile.write(body)
            except ConnectionError:
                pass  # The crawler went away, as it does when a scan is interrupted.

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()


def serve_site(name: str):
    pages = {
        "/" + path.relative_to(SITES / name).with_suffix("").as_posix(): path.read_bytes()
        for path in (SITES / name).rglob("*.html")
    }
    pages["/"] = pages.pop("/index")
    return serve_pages(pages)


def serve_pages(pages: dict):
    """Serve pages by path. A value is the HTML, or a (status, HTML) pair; for status 302 the address to go to."""

    def respond(path):
        page = pages.get(path, (404, "<h1>Not found</h1>"))
        status, body = page if isinstance(page, tuple) else (200, page)
        return status, body if isinstance(body, bytes) else body.encode()

    return _serve(respond)


def serve_redirect(to: str):
    """A host that redirects everything, as example.com does to www.example.com."""
    return _serve(lambda path: (302, to.encode()))


@contextmanager
def serve_hanging_site():
    """A site that accepts requests and never answers. Yields its address and an event set by the first request."""
    requested, release = threading.Event(), threading.Event()

    def respond(path):
        requested.set()
        release.wait(30)
        return 200, b""

    with _serve(respond) as url:
        try:
            yield url, requested
        finally:
            release.set()
