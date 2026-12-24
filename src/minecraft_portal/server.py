"""The HTTP server: http.server, a thread per connection up to MAX_CONNECTIONS (more are
answered 503 at once), one request per connection, and deadlines: the request line, headers and
a form's body within REQUEST_SECONDS, an upload within UPLOAD_SECONDS, every read and write of
the socket within SOCKET_SECONDS. No access log (the people's names)."""

from __future__ import annotations

import http.server
import socket
import sys
import threading
import time
import urllib.parse
from typing import Any, cast

from .app import App, BodyError, Request, Response

REQUEST_SECONDS = 10
# A download's whole time (a slow reader gives its connection back).
DOWNLOAD_SECONDS = 3600
SOCKET_SECONDS = 30
CHUNK = 1 << 16
# What is read of a body refused unread at most, before the answer.
DRAIN_MAX = 65536


class SocketBody:
    """The body of a request on the socket: exactly Content-Length bytes, by a deadline."""

    def __init__(self, rfile: Any, length: int, deadline: float) -> None:
        self.rfile = rfile
        self._length = length
        self.left = length
        self.deadline = deadline

    @property
    def length(self) -> int:
        """Content-Length."""
        return self._length

    def read(self, size: int) -> bytes:
        """Up to size bytes of what is left; BodyError when the client stops or is too slow."""
        if size <= 0 or self.left <= 0:
            return b""
        if time.monotonic() > self.deadline:
            raise BodyError("too slow")
        try:
            chunk: bytes = self.rfile.read1(min(size, self.left, CHUNK))
        except OSError as error:
            raise BodyError("broken off") from error
        if not chunk:
            raise BodyError("broken off")
        self.left -= len(chunk)
        return chunk


class Server(http.server.ThreadingHTTPServer):
    """A thread per connection, at most max_connections at once."""

    daemon_threads = True
    request_queue_size = 32

    def __init__(self, address: tuple[str, int], app: App, bind: bool = True) -> None:
        self.app = app
        self.slots = threading.BoundedSemaphore(app.config.max_connections)
        super().__init__(address, Handler, bind_and_activate=bind)

    def process_request(self, request: Any, client_address: Any) -> None:
        """Starts the connection's thread, or answers 503 when every slot is taken."""
        # Released by the thread at its end (process_request_thread), not here.
        if not self.slots.acquire(blocking=False):  # pylint: disable=consider-using-with
            try:
                request.sendall(b"HTTP/1.0 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            except OSError:
                pass
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def handle_error(self, request: Any, client_address: Any) -> None:
        """A connection that failed (mostly one the client or a deadline cut): one line, no
        traceback."""
        error = sys.exc_info()[1]
        print(f"connection error: {type(error).__name__}", file=sys.stderr, flush=True)

    def process_request_thread(self, request: Any, client_address: Any) -> None:
        """The connection, its slot given back at the end."""
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


class Handler(http.server.BaseHTTPRequestHandler):
    """Hands each request to the app; cuts the connection at its deadline."""

    server_version = "minecraft-portal"
    sys_version = ""
    timeout = SOCKET_SECONDS
    watchdog: threading.Timer | None = None

    def version_string(self) -> str:
        """The Server header: the name alone."""
        return self.server_version

    def setup(self) -> None:
        """The connection, with a watchdog cutting it once the request's time is up."""
        super().setup()
        self.arm(REQUEST_SECONDS)

    def arm(self, seconds: float) -> None:
        """Cuts the connection in seconds (instead of an earlier deadline)."""
        self.disarm()
        self.watchdog = threading.Timer(seconds, self.cut)
        self.watchdog.daemon = True
        self.watchdog.start()

    def disarm(self) -> None:
        """No deadline (the connection's end)."""
        if self.watchdog is not None:
            self.watchdog.cancel()
            self.watchdog = None

    def cut(self) -> None:
        """Ends a connection whose time is up."""
        try:
            self.connection.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def finish(self) -> None:
        """The connection's end."""
        self.disarm()
        super().finish()

    def body(self) -> SocketBody | None:
        """The body, Content-Length bytes (ASCII digits; none without); None (answered) for
        chunked encoding or a length that is no number."""
        length_text = self.headers.get("content-length") or "0"
        if (
            not (length_text.isascii() and length_text.isdigit())
            or len(length_text) > 18
            or self.headers.get("transfer-encoding")
        ):
            self.send_error(400)
            return None
        length = int(length_text)
        seconds = REQUEST_SECONDS
        if self.command == "POST" and (urllib.parse.urlsplit(self.path).path.rstrip("/") or "/") == "/packs/upload":
            seconds = cast(Server, self.server).app.config.upload_seconds
            self.arm(seconds)
        return SocketBody(self.rfile, length, time.monotonic() + seconds)

    def answer(self) -> None:
        """One request, through App.handle."""
        body = self.body()
        if body is None:
            return
        headers = {key.lower(): value for key, value in self.headers.items()}
        request = Request(self.command, self.path, headers, body)
        try:
            response = cast(Server, self.server).app.handle(request)
        except Exception as error:  # pylint: disable=broad-exception-caught  # any failure: 500, logged
            print(f"error: {type(error).__name__}: {error}", file=sys.stderr, flush=True)
            response = Response(500, {"content-type": "text/plain; charset=utf-8"}, b"internal error\n", close=True)
        # What the app left of the body is read (a browser shows an answer only once it has
        # sent its request), unless the app refused it unread and it is large.
        if body.left > 0 and (not response.close or body.left <= DRAIN_MAX):
            try:
                while body.read(CHUNK):
                    pass
            except BodyError:
                pass
        self.respond(response)

    def respond(self, response: Response) -> None:
        """Sends the response; a file is streamed and closed."""
        self.close_connection = True
        try:
            self.send_response(response.status)
            for key, value in response.headers.items():
                self.send_header(key, value)
            length = response.length if response.file is not None else len(response.body)
            self.send_header("content-length", str(length))
            self.send_header("connection", "close")
            self.end_headers()
            if response.file is None:
                self.wfile.write(response.body)
                return
            self.arm(DOWNLOAD_SECONDS)
            while chunk := response.file.read(CHUNK):
                self.wfile.write(chunk)
        finally:
            if response.file is not None:
                response.file.close()

    def do_GET(self) -> None:  # pylint: disable=invalid-name  # http.server's name
        """GET."""
        self.answer()

    def do_POST(self) -> None:  # pylint: disable=invalid-name  # http.server's name
        """POST."""
        self.answer()

    def log_message(self, format: str, *args: Any) -> None:  # pylint: disable=redefined-builtin  # http.server's
        """No access log (the people's names)."""


def serve(app: App) -> None:
    """Serves the app on its port until stopped."""
    with Server(("0.0.0.0", app.config.port), app) as server:  # nosec B104  # behind the proxy, its own network
        server.serve_forever()
