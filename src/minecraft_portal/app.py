"""The portal's answers, without the server: App.handle takes a request and gives a response.

Every mode checks the person's groups itself on every request (the proxy's headers), refuses a
POST from another site and one without its form's token, and answers only its own paths:

    view    GET  /                  the pack page                          (family or maintainers)
            GET  /packs/<name>      a pack's download                      (family or maintainers)
            GET  /join              the join page                          (family or maintainers)
            POST /join              a request                              (family)
            GET  /icon, /favicon.ico  the icon
            GET  /join/admin        303 to /join (the maintainers' page of before)
            GET  /files[/...], /download[/...]  301 to / (File Browser's pages of before)
    decide  POST /join/decide       a decision, then 303 to /join          (maintainers)
    packs   POST /packs/upload      an upload, then 303 to /              (maintainers)
            POST /packs/delete      a deletion, then 303 to /             (maintainers)
    all     GET  /healthz           the health check

A GET of a writer's path (in whichever mode it reaches) is sent to its page (303).
"""

from __future__ import annotations

import dataclasses
import json
import re
import threading
import time
import urllib.parse
from collections.abc import Callable
from typing import Any, BinaryIO, Protocol, cast

from . import branding, i18n, packs, signup, ui
from .config import Config
from .multipart import MultipartError, MultipartReader, boundary_of
from .security import Unreadable, in_group, make_token, read_capped, same_site, token_valid

# A form's body at most (the requests', the decisions', a deletion's).
BODY_MAX = 4096
# What an upload's body may hold besides the file: the token and the parts' headers.
UPLOAD_OVERHEAD = 65536
STATUS_MAX = 1_000_000
ACCOUNT = re.compile(r"^[0-9a-f]{32}$")
SECURITY_HEADERS = {
    "content-security-policy": ui.CSP,
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
    "cross-origin-opener-policy": "same-origin",
    "cross-origin-resource-policy": "same-origin",
    "permissions-policy": "camera=(), microphone=(), geolocation=()",
    "cache-control": "no-store",
}
WRITER_PATHS = {"/join/decide": "/join", "/packs/upload": "/", "/packs/delete": "/"}
OLD_PREFIXES = ("/files", "/download")
PURPOSE_REQUEST, PURPOSE_DECIDE, PURPOSE_PACKS = "request", "decide", "packs"


class BodyError(Exception):
    """A body that did not arrive whole and in time."""


class Body(Protocol):
    """A request's body: Content-Length bytes, read in pieces."""

    @property
    def length(self) -> int:
        """Content-Length."""
        raise NotImplementedError

    def read(self, size: int) -> bytes:
        """Up to size bytes of what is left, b"" at the end; BodyError when the client stops
        sending or the request's time is up."""
        raise NotImplementedError


@dataclasses.dataclass
class Request:
    """A request: its method, target (path and query), headers (names in lower case), body."""

    method: str
    target: str
    headers: dict[str, str]
    body: Body


@dataclasses.dataclass
class Response:
    """An answer: a body, or a file streamed (length bytes) and closed by the server."""

    status: int
    headers: dict[str, str]
    body: bytes = b""
    file: BinaryIO | None = None
    length: int = 0
    # Whether the connection is closed without reading what is left of the body.
    close: bool = False


def read_all(body: Body, limit: int) -> bytes:
    """The whole body (at most limit bytes, else BodyError)."""
    if body.length > limit:
        raise BodyError("too large")
    data = b""
    while len(data) < body.length:
        chunk = body.read(body.length - len(data))
        if not chunk:
            raise BodyError("short")
        data += chunk
    return data


def drain(body: Body) -> bool:
    """Reads what is left of the body (so the browser sees the answer); False when that fails."""
    try:
        while body.read(1 << 16):
            pass
    except BodyError:
        return False
    return True


def plain(status: int, text: str, **headers: str) -> Response:
    """A short text answer."""
    return Response(status, {"content-type": "text/plain; charset=utf-8"} | headers, text.encode())


def see_other(location: str, close: bool = False) -> Response:
    """303 See Other, the answer to a form (no input is reflected: location is fixed)."""
    return Response(303, {"location": location, "content-type": "text/plain; charset=utf-8"}, close=close)


class App:
    """The portal in one mode (Config.mode)."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.requests = signup.Store(config.requests_file, signup.read_requests)
        self.decisions = signup.Store(config.decisions_file, signup.read_decisions)
        self.uploading = threading.Lock()

    def handle(self, request: Request, now: float | None = None) -> Response:
        """The answer to one request."""
        now = time.time() if now is None else now
        split = urllib.parse.urlsplit(request.target)
        path = split.path.rstrip("/") or "/"
        words = ui.Words(i18n.choose(request.headers.get("accept-language", "")))
        try:
            if path == "/healthz":
                response = plain(200, "ok\n")
            else:
                response = self.route(request, path, split.query, words, now)
        except Unreadable:
            html = ui.error_page(words, "unreadable", self.config.title)
            response = Response(503, {"content-type": "text/html; charset=utf-8"}, html.encode())
        response.headers = SECURITY_HEADERS | {"vary": "Accept-Language"} | response.headers
        return response

    def route(  # pylint: disable=too-many-return-statements,too-many-branches  # one answer per route
        self, request: Request, path: str, query: str, words: ui.Words, now: float
    ) -> Response:
        """The answer of this mode's route for the path."""
        method, mode = request.method, self.config.mode
        if path in WRITER_PATHS and method != "POST":
            return see_other(WRITER_PATHS[path])
        posts: dict[tuple[str, str], Callable[[Request, ui.Words, float], Response]] = {
            ("view", "/join"): self.post_request,
            ("decide", "/join/decide"): self.post_decision,
            ("packs", "/packs/upload"): self.post_upload,
            ("packs", "/packs/delete"): self.post_delete,
        }
        if method == "POST" and (mode, path) in posts:
            return posts[(mode, path)](request, words, now)
        if mode != "view" or path in WRITER_PATHS:
            return self.page_error(words, 404, "not_found")
        if path in ("/icon", "/favicon.ico"):
            if method != "GET":
                return plain(405, "method not allowed\n", allow="GET")
            data, kind = branding.icon(self.config.branding_dir)
            return Response(200, {"content-type": kind, "cache-control": "private, max-age=86400"}, data)
        old = any(path == prefix or path.startswith(prefix + "/") for prefix in OLD_PREFIXES)
        if (path == "/join/admin" or old) and method != "GET":
            return plain(405, "method not allowed\n", allow="GET")
        if path == "/join/admin":
            return see_other("/join")
        if old:
            return Response(301, {"location": "/", "content-type": "text/plain; charset=utf-8"})
        if path not in ("/", "/join") and not path.startswith("/packs/"):
            return self.page_error(words, 404, "not_found")
        if method != "GET":
            return plain(405, "method not allowed\n", allow="GET, POST" if path == "/join" else "GET")
        if not self.member(request.headers):
            return self.page_error(words, 403, "forbidden")
        message = urllib.parse.parse_qs(query).get("m", [""])[0]
        if path == "/":
            return self.html(self.pack_page(request.headers, words, message, now))
        if path == "/join":
            return self.html(self.join_page(request.headers, words, message, now))
        try:
            name = urllib.parse.unquote(path[len("/packs/") :], errors="strict")
        except UnicodeDecodeError:
            return self.page_error(words, 404, "not_found")
        return self.download(name, words)

    # Who may do what.

    def member(self, headers: dict[str, str]) -> bool:
        """Whether the person may use the portal at all (family or maintainers)."""
        return in_group(headers, self.config.family_group) or self.maintainer(headers)

    def maintainer(self, headers: dict[str, str]) -> bool:
        """Whether the person is a maintainer."""
        return in_group(headers, self.config.maintainer_group)

    # Pages.

    def html(self, page: str) -> Response:
        """A page."""
        return Response(200, {"content-type": "text/html; charset=utf-8"}, page.encode())

    def page_error(self, words: ui.Words, status: int, key: str) -> Response:
        """An error page with a fixed text."""
        page = ui.error_page(words, key, self.config.title)
        return Response(status, {"content-type": "text/html; charset=utf-8"}, page.encode())

    def pack_page(self, headers: dict[str, str], words: ui.Words, message: str, now: float) -> str:
        """The pack page for this person."""
        token = make_token(self.config.secret, PURPOSE_PACKS, headers["remote-user"], now)
        return ui.pack_page(
            words,
            packs=packs.list_packs(self.config.packs_dir),
            current=packs.current_pack(self.config.packs_dir),
            failed=packs.failed_pack(self.config.applied_dir),
            maintainer=token if self.maintainer(headers) else "",
            max_upload=self.config.max_upload,
            message=message,
            site=self.config.title,
        )

    def join_page(self, headers: dict[str, str], words: ui.Words, message: str, now: float) -> str:
        """The join page for this person."""
        user = headers["remote-user"]
        secret = self.config.secret
        family = in_group(headers, self.config.family_group)
        maintainer = self.maintainer(headers)
        return ui.join_page(
            words,
            user=user,
            states=self.states(),
            request_token=make_token(secret, PURPOSE_REQUEST, user, now) if family else "",
            decide_token=make_token(secret, PURPOSE_DECIDE, user, now) if maintainer else "",
            accounts=self.accounts() if maintainer else {},
            now=now,
            message=message,
            site=self.config.title,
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
        if not isinstance(data, dict):
            return {}
        found: Any = cast(dict[str, Any], data).get("accounts")
        if not isinstance(found, dict):
            return {}
        items = cast(dict[Any, Any], found).items()
        return {str(key): str(value) for key, value in items if ACCOUNT.fullmatch(str(value))}

    def download(self, name: str, words: ui.Words) -> Response:
        """A pack, as a file to save."""
        opened = packs.open_pack(self.config.packs_dir, name)
        if opened is None:
            return self.page_error(words, 404, "not_found")
        file, length = opened
        fallback = re.sub(r"[^A-Za-z0-9 ._+-]", "_", name)
        disposition = f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{urllib.parse.quote(name, safe='')}"
        headers = {"content-type": "application/x-modrinth-modpack+zip", "content-disposition": disposition}
        return Response(200, headers, file=file, length=length)

    # Forms.

    def refused(self, request: Request, words: ui.Words, allowed: bool) -> Response | None:
        """The answer to a POST the person may not send, or that comes from another site; None
        when it may go on."""
        if not allowed:
            return dataclasses.replace(self.page_error(words, 403, "forbidden"), close=True)
        if not same_site(request.headers):
            return dataclasses.replace(plain(403, "refused\n"), close=True)
        return None

    def form(self, request: Request) -> dict[str, str] | Response:
        """A form's fields (the first of each name), or the answer to a body that is none."""
        kind = request.headers.get("content-type", "").split(";")[0].strip().lower()
        if kind != "application/x-www-form-urlencoded":
            return dataclasses.replace(plain(415, "unsupported media type\n"), close=True)
        if request.body.length > BODY_MAX:
            return dataclasses.replace(plain(413, "too large\n"), close=True)
        try:
            data = read_all(request.body, BODY_MAX)
        except BodyError:
            return dataclasses.replace(plain(400, "bad request\n"), close=True)
        try:
            fields = urllib.parse.parse_qs(data.decode("utf-8"), max_num_fields=16, keep_blank_values=True)
        except UnicodeDecodeError, ValueError:
            return plain(400, "bad request\n")
        return {key: values[0] for key, values in fields.items()}

    def post_request(self, request: Request, words: ui.Words, now: float) -> Response:
        """A family member's request (view)."""
        headers = request.headers
        refusal = self.refused(request, words, in_group(headers, self.config.family_group))
        if refusal is not None:
            return refusal
        form = self.form(request)
        if isinstance(form, Response):
            return form
        user = headers["remote-user"]
        if not token_valid(self.config.secret, PURPOSE_REQUEST, user, form.get("token", ""), now):
            return see_other("/join?m=token")
        try:
            with self.requests.changing() as own:
                signup.add_request(
                    own,
                    signup.request_states(own, signup.read_decisions(self.config.decisions_file)),
                    user=user,
                    email=headers.get("remote-email", ""),
                    kind=form.get("kind", "self"),
                    name=form.get("name", "").strip(),
                    note=form.get("note", ""),
                    reserved=self.config.reserved,
                    max_friends=self.config.max_friends,
                    max_per_day=self.config.max_per_day,
                    now=now,
                )
        except signup.Refused as refusal_key:
            return see_other(f"/join?m={refusal_key}")
        return see_other("/join?m=requested")

    def post_decision(self, request: Request, words: ui.Words, now: float) -> Response:
        """A maintainer's decision (decide)."""
        refusal = self.refused(request, words, self.maintainer(request.headers))
        if refusal is not None:
            return refusal
        form = self.form(request)
        if isinstance(form, Response):
            return form
        user = request.headers["remote-user"]
        if not token_valid(self.config.secret, PURPOSE_DECIDE, user, form.get("token", ""), now):
            return see_other("/join?m=token")
        try:
            with self.decisions.changing() as own:
                states = signup.request_states(signup.read_requests(self.config.requests_file), own)
                signup.decide(own, states, form.get("id", ""), form.get("name", ""), form.get("action", ""), user, now)
        except signup.Refused as refusal_key:
            return see_other(f"/join?m={refusal_key}")
        return see_other("/join?m=decided")

    def post_delete(self, request: Request, words: ui.Words, now: float) -> Response:
        """A maintainer's deletion of a pack (packs)."""
        refusal = self.refused(request, words, self.maintainer(request.headers))
        if refusal is not None:
            return refusal
        form = self.form(request)
        if isinstance(form, Response):
            return form
        user = request.headers["remote-user"]
        if not token_valid(self.config.secret, PURPOSE_PACKS, user, form.get("token", ""), now):
            return see_other("/?m=token")
        try:
            packs.delete_pack(self.config.packs_dir, form.get("name", ""))
        except packs.PackRefused as refusal_key:
            return see_other(f"/?m={refusal_key}")
        return see_other("/?m=deleted")

    def post_upload(  # pylint: disable=too-many-return-statements  # one answer per refusal
        self, request: Request, words: ui.Words, now: float
    ) -> Response:
        """A maintainer's upload of a pack (packs), read as it arrives: the token must come
        before the file, which is written beside its place and checked whole."""
        refusal = self.refused(request, words, self.maintainer(request.headers))
        if refusal is not None:
            return refusal
        boundary = boundary_of(request.headers.get("content-type", ""))
        if boundary is None:
            return dataclasses.replace(plain(415, "unsupported media type\n"), close=True)
        if request.body.length > self.config.max_upload + UPLOAD_OVERHEAD:
            return dataclasses.replace(self.page_error(words, 413, "m_large"), close=True)
        # One upload at a time: the free space is checked for it alone.
        if not self.uploading.acquire(blocking=False):  # pylint: disable=consider-using-with  # released below
            return see_other("/?m=busy", close=not drain(request.body))
        try:
            return self.upload(request, boundary, now)
        finally:
            self.uploading.release()

    def upload(self, request: Request, boundary: str, now: float) -> Response:
        """post_upload's work, one at a time."""
        packs.remove_stale(self.config.packs_dir, now)
        if packs.free_bytes(self.config.packs_dir) - request.body.length < self.config.min_free:
            return see_other("/?m=space", close=not drain(request.body))
        holder: list[packs.Incoming] = []
        try:
            name = self.receive(request, boundary, now, holder)
            holder[0].place(name)
        except packs.PackRefused as refusal_key:
            for incoming in holder:
                incoming.discard()
            return see_other(f"/?m={refusal_key}", close=not drain(request.body))
        except MultipartError, BodyError:
            for incoming in holder:
                incoming.discard()
            return dataclasses.replace(plain(400, "bad request\n"), close=True)
        except BaseException:
            for incoming in holder:
                incoming.discard()
            raise
        return see_other("/?m=uploaded")

    def receive(self, request: Request, boundary: str, now: float, holder: list[packs.Incoming]) -> str:
        """Reads an upload's parts: the token, then the file, written to an Incoming put into
        holder; the file's name. PackRefused for a missing or wrong token, no file, a name not
        allowed or a file too large."""
        user = request.headers["remote-user"]
        token_ok = False
        name = ""
        for part in MultipartReader(request.body.read, boundary).parts():
            if part.name == "token" and not holder:
                token = part.read(256).decode("utf-8", "replace")
                token_ok = token_valid(self.config.secret, PURPOSE_PACKS, user, token, now)
            elif part.name == "file" and not holder:
                if not token_ok:
                    raise packs.PackRefused("token")
                name = part.filename or ""
                if not name:
                    raise packs.PackRefused("nofile")
                if not packs.UPLOAD_NAME.fullmatch(name):
                    raise packs.PackRefused("filename")
                incoming = packs.Incoming(self.config.packs_dir, self.config.max_upload)
                holder.append(incoming)
                for chunk in part.chunks():
                    incoming.write(chunk)
            else:
                part.read(BODY_MAX)
        if not holder:
            raise packs.PackRefused("nofile" if token_ok else "token")
        return name
