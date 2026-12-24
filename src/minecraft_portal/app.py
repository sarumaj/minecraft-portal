"""The portal as a Flask application in one mode (Config.mode); server.py serves it.

Every mode checks the person's groups itself on every request (the proxy's headers), refuses a
POST from another site and one without its form's token, and answers only its own routes:

    view    GET  /                  the pack page                          (family or maintainers)
            GET  /packs/<name>      a pack's download                      (family or maintainers)
            GET  /join              the join page                          (family or maintainers)
            POST /join              a request                              (family)
            GET  /icon, /favicon.ico  the icon
            GET  /static/portal.css   the pages' style
            GET  /join/admin        303 to /join (the maintainers' page of before)
            GET  /files[/...], /download[/...]  301 to / (File Browser's pages of before)
    decide  POST /join/decide       a decision, then 303 to /join          (maintainers)
    packs   POST /packs/upload      an upload, then 303 to /              (maintainers)
            POST /packs/delete      a deletion, then 303 to /             (maintainers)
    all     GET  /healthz           the health check

A GET of a writer's path (in whichever mode it reaches) is sent to its page (303).
"""

from __future__ import annotations

import functools
import json
import pathlib
import re
import sys
import threading
import time
import urllib.parse
from collections.abc import Callable, Iterator
from typing import Any, BinaryIO, cast

from flask import Flask, Response, g, redirect, render_template, request
from werkzeug.exceptions import HTTPException, MethodNotAllowed, RequestEntityTooLarge
from werkzeug.http import parse_options_header
from werkzeug.sansio.multipart import Data, Epilogue, Field, File, MultipartDecoder, NeedData

from . import branding, i18n, packs, signup, ui
from .config import Config
from .security import Unreadable, in_group, make_token, read_capped, same_site, token_valid

# A form's body at most (the requests', the decisions', a deletion's).
BODY_MAX = 4096
# What an upload's body may hold besides the file: the token and the parts' headers.
UPLOAD_OVERHEAD = 65536
# An upload's parts at most (the token, the file, and a few a browser may add), a part's
# headers at most, a token at most.
MAX_PARTS = 8
HEADERS_MAX = 8192
TOKEN_MAX = 256
STATUS_MAX = 1_000_000
ACCOUNT = re.compile(r"^[0-9a-f]{32}$")
# A boundary as RFC 2046 allows it (1 to 70 characters of its set, a space not last).
BOUNDARY = re.compile(r"^[0-9A-Za-z'()+_,./:=? -]{0,69}[0-9A-Za-z'()+_,./:=?-]$")
CSP = (
    "default-src 'none'; style-src 'self'; img-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
)
SECURITY_HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cache-Control": "no-store",
}
STYLE_HEADERS = {"Cache-Control": "private, max-age=3600"}
WRITER_PATHS = {"/join/decide": "/join", "/packs/upload": "/", "/packs/delete": "/"}
PURPOSE_REQUEST, PURPOSE_DECIDE, PURPOSE_PACKS = "request", "decide", "packs"
# Deadlines: a request's form within REQUEST_SECONDS, an upload within Config.upload_seconds, a
# download within DOWNLOAD_SECONDS (a slow reader gives its connection back); each read and
# write of the socket within SOCKET_SECONDS (server.py serves; the proxy sends whole headers).
REQUEST_SECONDS = 10
DOWNLOAD_SECONDS = 3600
SOCKET_SECONDS = 30
CHUNK = 1 << 16


class BodyError(Exception):
    """A body that did not arrive whole and in time, or is no well-formed form."""


def plain(status: int, text: str, **headers: str) -> Response:
    """A short text answer."""
    return Response(text, status, headers, content_type="text/plain; charset=utf-8")


def see_other(location: str) -> Response:
    """303 See Other, the answer to a form (no input is reflected: location is fixed)."""
    return cast(Response, redirect(location, 303))


def person() -> dict[str, str]:
    """The request's headers, names in lower case (the proxy's Remote-* among them)."""
    return {key.lower(): value for key, value in request.headers.items()}


def words() -> ui.Words:
    """The texts in the language the browser asks for."""
    return ui.Words(i18n.choose(request.headers.get("Accept-Language", "")))


def read(size: int) -> bytes:
    """Up to size bytes of what is left of the body, b"" at its end; BodyError when the client
    stops sending, or is too slow for the request's deadline."""
    left = cast(float, g.deadline) - time.monotonic()
    if left <= 0:
        raise BodyError("too slow")
    if g.sock is not None:
        # A read that waits ends with the deadline too.
        g.sock.settimeout(min(SOCKET_SECONDS, left))
    try:
        return request.stream.read(size)
    except (OSError, HTTPException) as error:  # a socket's timeout, a body cut short
        raise BodyError("broken off") from error


def drain() -> None:
    """Reads what is left of the body (so the browser sees the answer), as far as it comes."""
    try:
        while read(CHUNK):
            pass
    except BodyError:
        pass


class Portal:  # pylint: disable=too-many-public-methods  # a method per route and check
    """The portal's routes in one mode, on the configured folders."""

    def __init__(self, config: Config, clock: Callable[[], float] = time.time) -> None:
        self.config = config
        self.clock = clock
        self.requests = signup.Store(config.requests_file, signup.read_requests)
        self.decisions = signup.Store(config.decisions_file, signup.read_decisions)
        self.uploading = threading.Lock()

    # Who may do what.

    def member(self, headers: dict[str, str]) -> bool:
        """Whether the person may use the portal at all (family or maintainers)."""
        return in_group(headers, self.config.family_group) or self.maintainer(headers)

    def maintainer(self, headers: dict[str, str]) -> bool:
        """Whether the person is a maintainer."""
        return in_group(headers, self.config.maintainer_group)

    # Pages.

    def page(self, template: str, status: int = 200, **context: Any) -> Response:
        """A page in the person's language."""
        html = render_template(template, t=words(), site=self.config.title, **context)
        return Response(html, status, content_type="text/html; charset=utf-8")

    def page_error(self, status: int, key: str) -> Response:
        """An error page with a fixed text."""
        return self.page("error.html", status, key=key)

    def message(self) -> str:
        """The message a form's answer names (?m=), when it is one of ui.MESSAGES."""
        key = request.args.get("m", "")
        return key if key in ui.MESSAGES else ""

    def pack_page(self) -> Response:
        """The pack page for this person."""
        headers = person()
        if not self.member(headers):
            return self.page_error(403, "forbidden")
        maintainer = self.maintainer(headers)
        token = make_token(self.config.secret, PURPOSE_PACKS, headers["remote-user"], self.clock())
        content = ui.pack_page(
            words(),
            packs.list_packs(self.config.packs_dir),
            packs.current_pack(self.config.packs_dir),
            packs.failed_pack(self.config.applied_dir),
            maintainer,
        )
        max_upload = ui.size(self.config.max_upload, words().lang)
        token = token if maintainer else ""
        return self.page("pack.html", page=content, token=token, max_upload=max_upload, message=self.message())

    def join_page(self) -> Response:
        """The join page for this person (GET), or their request (POST)."""
        if request.method == "POST":
            return self.post_request()
        headers = person()
        if not self.member(headers):
            return self.page_error(403, "forbidden")
        user, secret, now = headers["remote-user"], self.config.secret, self.clock()
        family = in_group(headers, self.config.family_group)
        maintainer = self.maintainer(headers)
        states = self.states()
        return self.page(
            "join.html",
            request_token=make_token(secret, PURPOSE_REQUEST, user, now) if family else "",
            decide_token=make_token(secret, PURPOSE_DECIDE, user, now) if maintainer else "",
            mine=[s for s in ui.newest_first(states, "created") if s["requested_by"] == user] if family else [],
            cards=ui.decision_cards(words(), states, self.accounts(), now) if maintainer else [],
            note_max=signup.NOTE_MAX,
            when=ui.when,
            state_class=ui.state_class,
            state_text=ui.state_text,
            message=self.message(),
        )

    def states(self) -> list[signup.Json]:
        """Every request with its state."""
        return signup.request_states(
            signup.read_requests(self.config.requests_file), signup.read_decisions(self.config.decisions_file)
        )

    def accounts(self) -> signup.Json:
        """The names' Minecraft accounts, from minecraft-whitelist's status (a hint only)."""
        try:
            data: Any = json.loads(read_capped(self.config.status_file, STATUS_MAX) or b"{}")
        except Unreadable, ValueError:
            return {}
        found: Any = cast(dict[str, Any], data).get("accounts") if isinstance(data, dict) else None
        if not isinstance(found, dict):
            return {}
        items = cast(dict[Any, Any], found).items()
        return {str(key): str(value) for key, value in items if ACCOUNT.fullmatch(str(value))}

    def download(self, name: str) -> Response:
        """A pack, as a file to save, streamed until DOWNLOAD_SECONDS are up."""
        if not self.member(person()):
            return self.page_error(403, "forbidden")
        opened = packs.open_pack(self.config.packs_dir, name)
        if opened is None:
            return self.page_error(404, "not_found")
        file, length = opened
        fallback = re.sub(r"[^A-Za-z0-9 ._+-]", "_", name)
        disposition = f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{urllib.parse.quote(name, safe='')}"
        headers = {"Content-Disposition": disposition, "Content-Length": str(length)}
        return Response(
            stream(file), 200, headers, content_type="application/x-modrinth-modpack+zip", direct_passthrough=True
        )

    def icon(self) -> Response:
        """The icon (the deployment's, else the neutral one)."""
        data, kind = branding.icon(self.config.branding_dir)
        return Response(data, 200, {"Cache-Control": "private, max-age=86400"}, content_type=kind)

    # Forms.

    def refused(self, allowed: bool) -> Response | None:
        """The answer to a POST the person may not send, or that comes from another site; None
        when it may go on."""
        if not allowed:
            return self.page_error(403, "forbidden")
        if not same_site(person()):
            return plain(403, "refused\n")
        return None

    def form(self) -> dict[str, str] | Response:
        """A form's fields (the first of each name), or the answer to a body that is none."""
        if request.mimetype != "application/x-www-form-urlencoded":
            return plain(415, "unsupported media type\n")
        length = request.content_length or 0
        if length > BODY_MAX:
            return plain(413, "too large\n")
        data = b""
        try:
            while len(data) < length:
                chunk = read(length - len(data))
                if not chunk:
                    raise BodyError("short")
                data += chunk
            fields = urllib.parse.parse_qs(data.decode("utf-8"), max_num_fields=16, keep_blank_values=True)
        except BodyError, UnicodeDecodeError, ValueError:
            return plain(400, "bad request\n")
        return {key: values[0] for key, values in fields.items()}

    def writer(self, path: str) -> Response:
        """A writer's path: its form in its own mode, 404 in the others, a GET sent to its page."""
        if request.method != "POST":
            return see_other(WRITER_PATHS[path])
        posts: dict[tuple[str, str], Callable[[], Response]] = {
            ("decide", "/join/decide"): self.post_decision,
            ("packs", "/packs/upload"): self.post_upload,
            ("packs", "/packs/delete"): self.post_delete,
        }
        handler = posts.get((self.config.mode, path))
        return handler() if handler else self.page_error(404, "not_found")

    def checked_form(self, allowed: bool, purpose: str, page: str) -> dict[str, str] | Response:
        """A writer's form when the person may send it, it comes from the page and its token is
        theirs; else the answer."""
        refusal = self.refused(allowed)
        if refusal is not None:
            return refusal
        form = self.form()
        if isinstance(form, Response):
            return form
        if not token_valid(self.config.secret, purpose, person()["remote-user"], form.get("token", ""), self.clock()):
            return see_other(f"{page}?m=token")
        return form

    def post_request(self) -> Response:
        """A family member's request (view)."""
        headers = person()
        form = self.checked_form(in_group(headers, self.config.family_group), PURPOSE_REQUEST, "/join")
        if isinstance(form, Response):
            return form
        try:
            with self.requests.changing() as own:
                signup.add_request(
                    own,
                    signup.request_states(own, signup.read_decisions(self.config.decisions_file)),
                    user=headers["remote-user"],
                    email=headers.get("remote-email", ""),
                    kind=form.get("kind", "self"),
                    name=form.get("name", "").strip(),
                    note=form.get("note", ""),
                    reserved=self.config.reserved,
                    max_friends=self.config.max_friends,
                    max_per_day=self.config.max_per_day,
                    now=self.clock(),
                )
        except signup.Refused as refusal_key:
            return see_other(f"/join?m={refusal_key}")
        return see_other("/join?m=requested")

    def post_decision(self) -> Response:
        """A maintainer's decision (decide)."""
        form = self.checked_form(self.maintainer(person()), PURPOSE_DECIDE, "/join")
        if isinstance(form, Response):
            return form
        try:
            with self.decisions.changing() as own:
                states = signup.request_states(signup.read_requests(self.config.requests_file), own)
                user = person()["remote-user"]
                signup.decide(
                    own, states, form.get("id", ""), form.get("name", ""), form.get("action", ""), user, self.clock()
                )
        except signup.Refused as refusal_key:
            return see_other(f"/join?m={refusal_key}")
        return see_other("/join?m=decided")

    def post_delete(self) -> Response:
        """A maintainer's deletion of a pack (packs)."""
        form = self.checked_form(self.maintainer(person()), PURPOSE_PACKS, "/")
        if isinstance(form, Response):
            return form
        try:
            packs.delete_pack(self.config.packs_dir, form.get("name", ""))
        except packs.PackRefused as refusal_key:
            return see_other(f"/?m={refusal_key}")
        return see_other("/?m=deleted")

    def post_upload(self) -> Response:
        """A maintainer's upload of a pack (packs), read as it arrives: the token must come
        before the file, which is written beside its place and checked whole."""
        refusal = self.refused(self.maintainer(person()))
        if refusal is not None:
            return refusal
        kind, options = parse_options_header(request.headers.get("Content-Type", ""))
        boundary = options.get("boundary", "")
        if kind.lower() != "multipart/form-data" or not BOUNDARY.fullmatch(boundary):
            return plain(415, "unsupported media type\n")
        if (request.content_length or 0) > self.config.max_upload + UPLOAD_OVERHEAD:
            return self.page_error(413, "m_large")
        # One upload at a time: the free space is checked for it alone.
        if not self.uploading.acquire(blocking=False):  # pylint: disable=consider-using-with  # released below
            drain()
            return see_other("/?m=busy")
        try:
            return self.upload(boundary.encode("ascii"))
        finally:
            self.uploading.release()

    def upload(self, boundary: bytes) -> Response:
        """post_upload's work, one at a time."""
        now = self.clock()
        packs.remove_stale(self.config.packs_dir, now)
        if packs.free_bytes(self.config.packs_dir) - (request.content_length or 0) < self.config.min_free:
            drain()
            return see_other("/?m=space")
        holder: list[packs.Incoming] = []
        placed = False
        try:
            name = self.receive(boundary, now, holder)
            holder[0].place(name)
            placed = True
        except packs.PackRefused as refusal_key:
            drain()
            return see_other(f"/?m={refusal_key}")
        except BodyError:
            return plain(400, "bad request\n")
        finally:
            # Whatever went wrong, nothing of an upload not placed stays.
            if not placed:
                for incoming in holder:
                    incoming.discard()
        return see_other("/?m=uploaded")

    def receive(  # pylint: disable=too-many-branches,too-many-locals  # one per kind of part
        self, boundary: bytes, now: float, holder: list[packs.Incoming]
    ) -> str:
        """Reads an upload's parts as they arrive (Werkzeug's multipart decoder): the token, then
        the file, written to an Incoming put into holder; the file's name. PackRefused for a
        missing or wrong token, no file, a name not allowed or a file too large; BodyError for a
        body that is no well-formed form or does not arrive."""
        # Its buffer: a chunk and what it keeps of the one before (a part's headers at most).
        decoder = MultipartDecoder(boundary, max_form_memory_size=CHUNK + HEADERS_MAX, max_parts=MAX_PARTS)
        token, token_ok, token_seen, name, part, ended, seen = b"", False, False, "", "", False, False
        while True:
            try:
                event = decoder.next_event()
            except (ValueError, RequestEntityTooLarge) as error:
                raise BodyError("no form") from error
            seen = seen or isinstance(event, (Field, File))
            if isinstance(event, NeedData):
                if ended:
                    raise BodyError("the body ends in a part")
                chunk = read(CHUNK)
                ended = not chunk
                try:
                    decoder.receive_data(chunk or None)
                except RequestEntityTooLarge as error:
                    raise BodyError("a part's headers are too long") from error
            elif isinstance(event, Epilogue):
                if not seen:
                    raise BodyError("no part")
                break
            elif isinstance(event, File) and event.name == "file" and not holder:
                if not token_ok:
                    raise packs.PackRefused("token")
                name = event.filename or ""
                if not name:
                    raise packs.PackRefused("nofile")
                if not packs.UPLOAD_NAME.fullmatch(name):
                    raise packs.PackRefused("filename")
                holder.append(packs.Incoming(self.config.packs_dir, self.config.max_upload))
                part = "file"
            elif isinstance(event, Field) and event.name == "token" and not holder and not token_seen:
                part, token_seen = "token", True
            elif isinstance(event, (Field, File)):
                part = ""
            elif isinstance(event, Data) and part == "file":
                holder[0].write(event.data)
                part = "file" if event.more_data else ""
            elif isinstance(event, Data) and part == "token":
                # A token is far shorter: one longer is no token.
                token = (token + event.data)[: TOKEN_MAX + 1]
                if not event.more_data:
                    text = token.decode("utf-8", "replace")
                    token_ok = token_valid(self.config.secret, PURPOSE_PACKS, person()["remote-user"], text, now)
                    part = ""
        if not holder:
            raise packs.PackRefused("nofile" if token_ok else "token")
        return name


def stream(file: BinaryIO) -> Iterator[bytes]:
    """A file's content in chunks, closed at the end, until DOWNLOAD_SECONDS are up."""
    deadline = time.monotonic() + DOWNLOAD_SECONDS
    with file:
        while (chunk := file.read(CHUNK)) and time.monotonic() < deadline:
            yield chunk


def moved(**_: str) -> Response:
    """File Browser's pages of before: the pack page, for good."""
    return cast(Response, redirect("/", 301))


def create_app(  # pylint: disable=too-many-locals  # the handlers are its locals
    config: Config, clock: Callable[[], float] = time.time
) -> Flask:
    """The portal in the configured mode: its routes alone, every answer with the security
    headers, errors as fixed texts."""
    portal = Portal(config, clock)
    view = config.mode == "view"
    app = Flask(__name__, static_folder=None)
    # //join is no page (no redirect to /join): paths are matched as they come.
    app.url_map.merge_slashes = False
    app.extensions["portal"] = portal
    app.jinja_env.trim_blocks = app.jinja_env.lstrip_blocks = True
    style = (pathlib.Path(__file__).parent / "static" / "portal.css").read_bytes()
    inner = app.wsgi_app

    def trimmed(environ: dict[str, Any], start_response: Any) -> Any:
        # /join/ is /join: the paths are matched without a trailing slash.
        environ["PATH_INFO"] = str(environ.get("PATH_INFO", "")).rstrip("/") or "/"
        return inner(environ, start_response)

    app.wsgi_app = trimmed  # type: ignore[method-assign]

    def route(path: str, endpoint: str, func: Callable[..., Response], methods: tuple[str, ...] = ("GET",)) -> None:
        app.add_url_rule(path, endpoint, func, methods=list(methods), provide_automatic_options=False)

    route("/healthz", "healthz", lambda: plain(200, "ok\n"))
    for path in WRITER_PATHS:
        route(path, path, functools.partial(portal.writer, path), ("GET", "POST"))
    if view:
        route("/", "pack_page", portal.pack_page)
        route("/join", "join_page", portal.join_page, ("GET", "POST"))
        route("/packs/<name>", "download", portal.download)
        route("/icon", "icon", portal.icon)
        route("/favicon.ico", "favicon", portal.icon)
        route("/static/portal.css", "style", lambda: Response(style, 200, STYLE_HEADERS, content_type="text/css"))
        route("/join/admin", "admin", lambda: see_other("/join"))
        for old in ("/files", "/download"):
            route(old, old, moved)
            route(old + "/<path:_rest>", old + "/", moved)

    @app.before_request
    def deadline() -> Response | None:
        # A body in chunks has no length to check before it is read: refused.
        if request.headers.get("Transfer-Encoding"):
            return plain(400, "bad request\n")
        g.sock = request.environ.get("gunicorn.socket")
        if g.sock is not None:
            g.sock.settimeout(SOCKET_SECONDS)
        upload = request.method == "POST" and request.path == "/packs/upload"
        g.deadline = time.monotonic() + (config.upload_seconds if upload else REQUEST_SECONDS)
        return None

    @app.after_request
    def headers(response: Response) -> Response:
        for key, value in (SECURITY_HEADERS | {"Vary": "Accept-Language"}).items():
            response.headers.setdefault(key, value)
        return response

    @app.errorhandler(Unreadable)
    def unreadable(_: Unreadable) -> Response:
        return portal.page_error(503, "unreadable")

    @app.errorhandler(HTTPException)
    def http_error(error: HTTPException) -> Response:
        if error.code == 404:
            return portal.page_error(404, "not_found")
        if isinstance(error, MethodNotAllowed):
            allowed = ", ".join(sorted(set(error.valid_methods or ()) - {"HEAD", "OPTIONS"}))
            return plain(405, "method not allowed\n", Allow=allowed)
        return plain(error.code or 500, f"{(error.name or 'error').lower()}\n")

    @app.errorhandler(Exception)
    def failure(error: Exception) -> Response:
        print(f"error: {type(error).__name__}: {error}", file=sys.stderr, flush=True)
        return plain(500, "internal error\n")

    return app
