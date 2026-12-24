"""The portal as a Flask application in one mode (Config.mode); server.py serves it.

Every mode checks the person's groups itself on every request (the proxy's headers), refuses a
POST from another site and one without its form's token, and answers only its own routes:

    view    GET  /                  the pack page                          (family or maintainers)
            GET  /packs/<name>      a pack's download                      (family or maintainers)
            GET  /join              the join page                          (family or maintainers)
            POST /join              a request                              (family)
            GET  /import            the world import page                  (maintainers)
            GET  /server            the server page: its state, who is online, the controls
                                                                           (family or maintainers)
            GET  /backups           the world backups page                 (maintainers)
            GET  /backups/<name>    a world backup's download              (maintainers)
            GET  /icon, /favicon.ico  the icon
            GET  /static/portal.css   the pages' style
            GET  /join/admin        303 to /join (the maintainers' page of before)
            GET  /files[/...], /download[/...]  301 to / (File Browser's pages of before)
    decide  POST /join/decide       a decision, then 303 to /join          (maintainers)
    packs   POST /packs/upload      an upload, then 303 to /              (maintainers)
            POST /packs/delete      a deletion, then 303 to /             (maintainers)
    imports POST /import/upload     a world's archive, then 303 to /import  (maintainers)
            POST /import/cancel     a waiting import cancelled, then 303 to /import  (maintainers)
    control POST /server/start      a start of the sleeping or stopped server, then 303 to /server
                                                                           (family or maintainers)
            POST /server/stop, /server/restart, /server/settings, /server/players
                                    the maintainers' controls, then 303 to /server  (maintainers)
            POST /backups/create, /backups/restore
                                    a backup now, a restore, then 303 to /backups   (maintainers)
    all     GET  /healthz           the health check

A GET of a writer's path (in whichever mode it reaches) is sent to its page (303). A Remote-User
the portal cannot use (security.remote_user) is refused in every mode, with a description of it
(never the value) on stderr.
"""

from __future__ import annotations

import dataclasses
import functools
import json
import pathlib
import re
import sys
import threading
import time
import urllib.parse
from collections.abc import Callable, Iterator
from typing import Any, BinaryIO, Protocol, cast

from flask import Flask, Response, current_app, g, redirect, render_template, request
from werkzeug.exceptions import HTTPException, MethodNotAllowed, RequestEntityTooLarge
from werkzeug.http import parse_options_header
from werkzeug.sansio.multipart import Data, Epilogue, Field, File, MultipartDecoder, NeedData

from . import __version__, branding, control, imports, packs, signup, ui
from .config import Config
from .security import (
    Unreadable,
    describe,
    display_name,
    in_group,
    make_token,
    read_capped,
    remote_user,
    same_site,
    token_valid,
)

# A form's body at most (the requests', the decisions', a deletion's).
BODY_MAX = 4096
# What an upload's body may hold besides the file: the token and the parts' headers.
UPLOAD_OVERHEAD = 65536
# An upload's parts at most (the token, the file, and a few a browser may add), a part's
# headers at most, a token at most.
MAX_PARTS = 8
HEADERS_MAX = 8192
TOKEN_MAX = 256
# A small field of an upload's form (an import's parts) at most.
FIELD_MAX = 64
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
WRITER_PATHS = {
    "/join/decide": "/join",
    "/packs/upload": "/",
    "/packs/delete": "/",
    "/import/upload": "/import",
    "/import/cancel": "/import",
    "/server/start": "/server",
    "/server/stop": "/server",
    "/server/restart": "/server",
    "/server/settings": "/server",
    "/server/players": "/server",
    "/backups/create": "/backups",
    "/backups/restore": "/backups",
}
PURPOSE_REQUEST, PURPOSE_DECIDE, PURPOSE_PACKS = "request", "decide", "packs"
PURPOSE_IMPORT, PURPOSE_CANCEL = "import", "import-cancel"
# The control forms: a start (the family's too), the maintainers' stop and restart, the
# settings, the players, the backups.
PURPOSE_START, PURPOSE_SERVER, PURPOSE_SETTINGS = "start", "server", "settings"
PURPOSE_PLAYERS, PURPOSE_BACKUPS = "players", "backups"
# Deadlines: a request's form within REQUEST_SECONDS, an upload within Config.upload_seconds (a
# world's archive within Config.import_seconds), a download within DOWNLOAD_SECONDS (a slow
# reader gives its connection back); each read and
# write of the socket within SOCKET_SECONDS (server.py serves; the proxy sends whole headers).
REQUEST_SECONDS = 10
DOWNLOAD_SECONDS = 3600
SOCKET_SECONDS = 30
CHUNK = 1 << 16
# What answers with no person: the health check, the style and the icon (the refusal's page shows
# them).
OPEN_PATHS = frozenset({"/healthz", "/static/portal.css", "/icon", "/favicon.ico"})


class BodyError(Exception):
    """A body that did not arrive whole and in time, or is no well-formed form."""


class Sink(Protocol):
    """Where an upload's file is written as it arrives (packs.Incoming, imports.Incoming)."""

    def write(self, chunk: bytes) -> None:
        """Appends a chunk; PackRefused when the file may not grow so or is not what it should be."""
        raise NotImplementedError  # pragma: no cover

    def discard(self) -> None:
        """Removes what was written."""
        raise NotImplementedError  # pragma: no cover


@dataclasses.dataclass
class Upload:
    """An upload's form as it is read: the token's purpose, how its file is opened (by its name:
    the sink, or PackRefused for a name not allowed), the small fields kept (each at most
    FIELD_MAX bytes) and the message key for a form without a file; then what it brought."""

    purpose: str
    open_file: Callable[[str], Sink]
    nofile: str
    fields: frozenset[str] = frozenset()
    name: str = ""
    sinks: list[Sink] = dataclasses.field(default_factory=list[Sink])
    values: dict[str, list[str]] = dataclasses.field(default_factory=dict[str, list[str]])


def plain(status: int, text: str, **headers: str) -> Response:
    """A short text answer."""
    return Response(text, status, headers, content_type="text/plain; charset=utf-8")


def see_other(location: str) -> Response:
    """303 See Other, the answer to a form (no input is reflected: location is fixed)."""
    return cast(Response, redirect(location, 303))


# The texts, as the templates and ui's rows take them.
WORDS = ui.Words()


@dataclasses.dataclass(frozen=True)
class Who:
    """The person the proxy names: user "" when it names none, None when its Remote-User cannot
    be used; name, what the pages show (Remote-Name, else user)."""

    user: str | None
    name: str


def who() -> Who:
    """The request's person (security.remote_user, with the configured USER_DOMAIN), read once a
    request; a Remote-User that cannot be used is described on stderr, never shown."""
    found = g.get("who")
    if isinstance(found, Who):
        return found
    values = request.headers.getlist("Remote-User")
    user = remote_user(values, cast(Portal, current_app.extensions["portal"]).config.user_domain)
    if user is None:
        print(f"refused: a Remote-User the portal cannot use: {describe(values)}", file=sys.stderr, flush=True)
    name = display_name(request.headers.getlist("Remote-Name"), user) if user else ""
    g.who = found = Who(user, name)
    return found


def person() -> dict[str, str]:
    """The request's headers, names in lower case (the proxy's Remote-* among them), with
    remote-user the person's name (who()), or without it when there is none to use."""
    headers = {key.lower(): value for key, value in request.headers.items()}
    headers.pop("remote-user", None)
    user = who().user
    if user:
        headers["remote-user"] = user
    return headers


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
        """A page with the header (the import and backups pages for a maintainer; who is signed
        in, the sign-out link) and the footer (the version, who is signed in)."""
        show_import = self.maintainer(person())
        name = who().name
        html = render_template(
            template,
            t=WORDS,
            site=self.config.title,
            show_import=show_import,
            person_name=name,
            person_user=who().user or "",
            initial=name[:1].upper(),
            sign_out_url=self.config.sign_out_url,
            version=__version__,
            **context,
        )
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
            WORDS,
            packs.list_packs(self.config.packs_dir),
            packs.current_pack(self.config.packs_dir),
            packs.failed_pack(self.config.applied_dir),
            maintainer,
        )
        max_upload = ui.size(self.config.max_upload)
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
            cards=ui.decision_cards(WORDS, states, self.accounts(), now) if maintainer else [],
            note_max=signup.NOTE_MAX,
            when=ui.when,
            state_class=ui.state_class,
            state_text=ui.state_text,
            message=self.message(),
        )

    def import_page(self) -> Response:
        """The world import page, for the maintainers: the upload with what to bring, and every
        import with its state (the host's status file)."""
        headers = person()
        if not self.member(headers):
            return self.page_error(403, "forbidden")
        if not self.maintainer(headers):
            return self.page_error(403, "maintainers_only")
        found = imports.list_imports(self.config.imports_dir, self.config.import_status_file)
        return self.page(
            "import.html",
            imports=found,
            token=make_token(self.config.secret, PURPOSE_IMPORT, headers["remote-user"], self.clock()),
            cancel_token=make_token(self.config.secret, PURPOSE_CANCEL, headers["remote-user"], self.clock()),
            max_import=ui.size(self.config.max_import),
            parts=imports.PARTS,
            size=ui.size,
            when=ui.when,
            state_class=ui.import_state_class,
            message=self.message(),
        )

    def server_page(self) -> Response:
        """The server page: its state, who is online, its version and modpack for everyone, the
        start while it sleeps or is stopped; for the maintainers also the stop and restart, the
        recent requests, the players (operators, kick, ban, pardon) and the settings."""
        headers = person()
        if not self.member(headers):
            return self.page_error(403, "forbidden")
        server_id = request.args.get("server", control.MAIN)
        if server_id not in self.config.servers:
            return self.page_error(404, "not_found")
        user, secret, now = headers["remote-user"], self.config.secret, self.clock()
        maintainer = self.maintainer(headers)
        status = control.read_status(self.config.control_status_file, now, server_id)

        def token(purpose: str) -> str:
            return make_token(secret, purpose, user, now) if maintainer else ""

        return self.page(
            "server.html",
            server=status,
            maintainer=maintainer,
            start_token=make_token(secret, PURPOSE_START, user, now),
            server_token=token(PURPOSE_SERVER),
            settings_token=token(PURPOSE_SETTINGS),
            players_token=token(PURPOSE_PLAYERS),
            settings=control.SETTINGS,
            live_settings=control.LIVE_SETTINGS,
            shown=status.requests[: control.SHOWN_MAX],
            when=ui.when,
            state_class=ui.server_state_class,
            request_class=ui.import_state_class,
            message=self.message(),
        )

    def backups_page(self) -> Response:
        """The world backups page, for the maintainers: every backup with its time, why it was
        made and its size, its download and its restore; a backup now."""
        headers = person()
        if not self.member(headers):
            return self.page_error(403, "forbidden")
        if not self.maintainer(headers):
            return self.page_error(403, "maintainers_only")
        now = self.clock()
        return self.page(
            "backups.html",
            backups=control.list_backups(self.config.backups_dir),
            token=make_token(self.config.secret, PURPOSE_BACKUPS, headers["remote-user"], now),
            size=ui.size,
            when=ui.when,
            href=ui.backup_href,
            message=self.message(),
        )

    def backup_download(self, name: str) -> Response:
        """A world backup, as a file to save (maintainers alone), streamed until DOWNLOAD_SECONDS
        are up."""
        headers = person()
        if not self.member(headers):
            return self.page_error(403, "forbidden")
        if not self.maintainer(headers):
            return self.page_error(403, "maintainers_only")
        opened = control.open_backup(self.config.backups_dir, name)
        if opened is None:
            return self.page_error(404, "not_found")
        return attachment(opened, name, "application/gzip")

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
        return attachment(opened, name, "application/x-modrinth-modpack+zip")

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
            ("imports", "/import/upload"): self.post_import,
            ("imports", "/import/cancel"): self.post_cancel,
            ("control", "/server/start"): self.post_start,
            ("control", "/server/stop"): functools.partial(self.post_server, "stop"),
            ("control", "/server/restart"): functools.partial(self.post_server, "restart"),
            ("control", "/server/settings"): self.post_settings,
            ("control", "/server/players"): self.post_players,
            ("control", "/backups/create"): self.post_backup,
            ("control", "/backups/restore"): self.post_restore,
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

    def post_cancel(self) -> Response:
        """A maintainer's cancellation of a waiting import (imports)."""
        form = self.checked_form(self.maintainer(person()), PURPOSE_CANCEL, "/import")
        if isinstance(form, Response):
            return form
        try:
            imports.cancel(self.config.imports_dir, self.config.import_status_file, form.get("id", ""))
        except imports.ImportRefused as refusal_key:
            return see_other(f"/import?m={refusal_key}")
        return see_other("/import?m=import_cancelled")

    def control_request(  # pylint: disable=too-many-arguments,too-many-positional-arguments  # a request's parts
        self,
        page: str,
        form: dict[str, str],
        fields: dict[str, Any],
        done: str,
        check: Callable[[control.Status], None] | None = None,
    ) -> Response:
        """Leaves a control request (with who asked, for the server the form names: one of
        SERVERS, "main" when it names none) for the host, then 303 to the page; the checks (check,
        the requests not finished) and the write under the folder's lock, so two at once cannot
        both pass them."""
        server_id = form.get("server", control.MAIN)
        if server_id not in self.config.servers:
            return see_other(f"{page}?m=server_unknown")
        # A name of security.USER (who()): the files' "by" takes it.
        user, now = person()["remote-user"], self.clock()
        try:
            with packs.locked(self.config.control_dir):
                status = control.read_status(self.config.control_status_file, now, server_id)
                if check is not None:
                    check(status)
                control.write_request(self.config.control_dir, {**fields, "by": user}, status, now)
        except control.ControlRefused as refusal_key:
            return see_other(back(page, server_id, str(refusal_key)))
        return see_other(back(page, server_id, done))

    def post_start(self) -> Response:
        """A start of the sleeping or stopped server (control): anyone of the family or the
        maintainers, while it neither runs nor is being changed, once at a time and at most
        STARTS_PER_HOUR times an hour each."""
        form = self.checked_form(self.member(person()), PURPOSE_START, "/server")
        if isinstance(form, Response):
            return form
        user, now = person()["remote-user"], self.clock()

        def check(status: control.Status) -> None:
            requests = control.list_requests(self.config.control_dir)
            control.check_start(requests, status, user, now, self.config.starts_per_hour)

        return self.control_request("/server", form, {"action": "start"}, "start_asked", check)

    def post_server(self, action: str) -> Response:
        """A maintainer's stop or restart (control): announced in the game, saved first."""
        form = self.checked_form(self.maintainer(person()), PURPOSE_SERVER, "/server")
        if isinstance(form, Response):
            return form
        return self.control_request("/server", form, {"action": action}, f"{action}_asked")

    def post_settings(self) -> Response:
        """A maintainer's settings (control): the ones the form gives that the inventory does not
        set, each one of its values."""
        form = self.checked_form(self.maintainer(person()), PURPOSE_SETTINGS, "/server")
        if isinstance(form, Response):
            return form
        chosen: dict[str, str] = {}

        def check(status: control.Status) -> None:
            chosen.update(control.settings_request(form, status))

        # Checked against the status read under the lock: check fills chosen before the write.
        fields = {"action": "settings", "settings": chosen}
        return self.control_request("/server", form, fields, "settings_asked", check)

    def post_players(self) -> Response:
        """A maintainer's op, deop, kick, ban or pardon of a Minecraft name (control)."""
        form = self.checked_form(self.maintainer(person()), PURPOSE_PLAYERS, "/server")
        if isinstance(form, Response):
            return form
        action, player = form.get("action", ""), form.get("player", "").strip()
        if action not in control.PLAYER_ACTIONS:
            return see_other("/server?m=player_action")
        if not control.PLAYER.fullmatch(player):
            return see_other("/server?m=player_name")
        return self.control_request("/server", form, {"action": action, "player": player}, "player_asked")

    def post_backup(self) -> Response:
        """A maintainer's backup of the world now (control)."""
        form = self.checked_form(self.maintainer(person()), PURPOSE_BACKUPS, "/backups")
        if isinstance(form, Response):
            return form
        return self.control_request("/backups", form, {"action": "backup"}, "backup_asked")

    def post_restore(self) -> Response:
        """A maintainer's restore of a world backup (control), by its name: the host checks it is
        one of its backups."""
        form = self.checked_form(self.maintainer(person()), PURPOSE_BACKUPS, "/backups")
        if isinstance(form, Response):
            return form
        name = form.get("backup", "")
        if not control.BACKUP.fullmatch(name):
            return see_other("/backups?m=backup_missing")
        return self.control_request("/backups", form, {"action": "restore", "backup": name}, "restore_asked")

    def post_upload(self) -> Response:
        """A maintainer's upload of a pack (packs)."""
        return self.multipart("/", self.config.max_upload, self.upload)

    def post_import(self) -> Response:
        """A maintainer's upload of a world's archive (imports)."""
        return self.multipart("/import", self.config.max_import, self.import_upload)

    def multipart(self, page: str, limit: int, work: Callable[[bytes], Response]) -> Response:
        """An upload's checks before its body is read (who, from where, a form with a boundary,
        its size), then work on its boundary, one upload at a time: read as it arrives, the token
        before the file."""
        refusal = self.refused(self.maintainer(person()))
        if refusal is not None:
            return refusal
        kind, options = parse_options_header(request.headers.get("Content-Type", ""))
        boundary = options.get("boundary", "")
        if kind.lower() != "multipart/form-data" or not BOUNDARY.fullmatch(boundary):
            return plain(415, "unsupported media type\n")
        if (request.content_length or 0) > limit + UPLOAD_OVERHEAD:
            return self.page_error(413, "m_large")
        # One upload at a time: the free space is checked for it alone.
        if not self.uploading.acquire(blocking=False):  # pylint: disable=consider-using-with  # released below
            drain()
            return see_other(f"{page}?m=busy")
        try:
            return work(boundary.encode("ascii"))
        finally:
            self.uploading.release()

    def upload(self, boundary: bytes) -> Response:
        """post_upload's work, one at a time."""
        now = self.clock()
        packs.remove_stale(self.config.packs_dir, now)
        if packs.free_bytes(self.config.packs_dir) - (request.content_length or 0) < self.config.min_free:
            drain()
            return see_other("/?m=space")

        def open_pack(name: str) -> Sink:
            if not packs.UPLOAD_NAME.fullmatch(name):
                raise packs.PackRefused("filename")
            return packs.Incoming(self.config.packs_dir, self.config.max_upload)

        form = Upload(PURPOSE_PACKS, open_pack, "nofile")
        return self.received("/", boundary, now, form, lambda: cast(packs.Incoming, form.sinks[0]).place(form.name))

    def import_upload(self, boundary: bytes) -> Response:
        """post_import's work, one at a time: the archive and the parts chosen, then the request
        beside it. Refused while WAITING_MAX imports are not finished."""
        now = self.clock()
        folder, status_file = self.config.imports_dir, self.config.import_status_file
        imports.remove_stale(folder, now)
        if not imports.has_room(folder, request.content_length or 0, self.config.min_free):
            drain()
            return see_other("/import?m=space")
        if imports.waiting(folder, status_file) >= imports.WAITING_MAX:
            drain()
            return see_other("/import?m=import_waiting")

        def open_archive(name: str) -> Sink:
            if not imports.UPLOAD_NAME.fullmatch(name):
                raise imports.ImportRefused("import_filename")
            return imports.Incoming(folder, self.config.max_import, imports.kind_of(name))

        form = Upload(PURPOSE_IMPORT, open_archive, "import_nofile", frozenset({"part", "player"}))

        def place() -> None:
            archive = cast(imports.Incoming, form.sinks[0])
            import_id = imports.new_id(now)
            chosen = set(form.values.get("part", []))
            player = form.values.get("player", [""])[0].strip()
            if not imports.PLAYER.fullmatch(player):
                raise imports.ImportRefused("import_player")
            request_data = {
                "id": import_id,
                "archive": import_id + imports.SUFFIXES[archive.kind],
                "format": archive.kind,
                "name": form.name,
                "size": archive.size,
                "parts": ["map", *(part for part in imports.PARTS if part in chosen)],
                "player": player,
                "by": person()["remote-user"],
                "created": imports.stamp(now),
            }
            archive.place(import_id, request_data)

        return self.received("/import", boundary, now, form, place)

    def received(  # pylint: disable=too-many-arguments,too-many-positional-arguments  # an upload's parts
        self, page: str, boundary: bytes, now: float, form: Upload, place: Callable[[], None]
    ) -> Response:
        """Reads the form, then places its file; whatever goes wrong, nothing of it stays."""
        placed = False
        try:
            self.receive(boundary, now, form)
            place()
            placed = True
        except packs.PackRefused as refusal_key:
            drain()
            return see_other(f"{page}?m={refusal_key}")
        except BodyError:
            return plain(400, "bad request\n")
        finally:
            if not placed:
                for sink in form.sinks:
                    sink.discard()
        return see_other(f"{page}?m=uploaded" if page == "/" else f"{page}?m=import_uploaded")

    def receive(  # pylint: disable=too-many-branches,too-many-locals,too-many-statements  # one per kind of part
        self, boundary: bytes, now: float, form: Upload
    ) -> None:
        """Reads an upload's parts as they arrive (Werkzeug's multipart decoder) into form: the
        token, then the file, written to the sink form.open_file gives for its name; the fields
        form keeps, wherever they come. PackRefused for a missing or wrong token, no file, a
        name not allowed or a file refused by its sink; BodyError for a body that is no
        well-formed form or does not arrive."""
        # Its buffer: a chunk and what it keeps of the one before (a part's headers at most).
        decoder = MultipartDecoder(boundary, max_form_memory_size=CHUNK + HEADERS_MAX, max_parts=MAX_PARTS)
        token, token_ok, token_seen, part, ended, seen = b"", False, False, "", False, False
        value = b""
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
            elif isinstance(event, File) and event.name == "file" and not form.sinks:
                if not token_ok:
                    raise packs.PackRefused("token")
                form.name = event.filename or ""
                if not form.name:
                    raise packs.PackRefused(form.nofile)
                form.sinks.append(form.open_file(form.name))
                part = "file"
            elif isinstance(event, Field) and event.name == "token" and not form.sinks and not token_seen:
                part, token_seen = "token", True
            elif isinstance(event, Field) and event.name in form.fields:
                part, value = "field:" + event.name, b""
            elif isinstance(event, (Field, File)):
                part = ""
            elif isinstance(event, Data) and part == "file":
                form.sinks[0].write(event.data)
                part = "file" if event.more_data else ""
            elif isinstance(event, Data) and part == "token":
                # A token is far shorter: one longer is no token.
                token = (token + event.data)[: TOKEN_MAX + 1]
                if not event.more_data:
                    text = token.decode("utf-8", "replace")
                    token_ok = token_valid(self.config.secret, form.purpose, person()["remote-user"], text, now)
                    part = ""
            elif isinstance(event, Data) and part.startswith("field:"):
                value = (value + event.data)[: FIELD_MAX + 1]
                if not event.more_data:
                    if len(value) <= FIELD_MAX:
                        form.values.setdefault(part[6:], []).append(value.decode("utf-8", "replace"))
                    part = ""
        if not form.sinks:
            raise packs.PackRefused(form.nofile if token_ok else "token")


def back(page: str, server_id: str, key: str) -> str:
    """A control form's answer: its page with the message key, and the server when it is not the
    main one (both checked: fixed keys, a server id of SERVERS)."""
    return f"{page}?m={key}" + ("" if server_id == control.MAIN else f"&server={server_id}")


def attachment(opened: tuple[BinaryIO, int], name: str, kind: str) -> Response:
    """A file opened for its download (a pack, a backup): an attachment under its name (a
    fallback of safe characters, and the name itself encoded), streamed."""
    file, length = opened
    fallback = re.sub(r"[^A-Za-z0-9 ._+-]", "_", name)
    disposition = f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{urllib.parse.quote(name, safe='')}"
    headers = {"Content-Disposition": disposition, "Content-Length": str(length)}
    return Response(stream(file), 200, headers, content_type=kind, direct_passthrough=True)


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
        route("/import", "import_page", portal.import_page)
        route("/server", "server_page", portal.server_page)
        route("/backups", "backups_page", portal.backups_page)
        route("/backups/<name>", "backup_download", portal.backup_download)
        route("/packs/<name>", "download", portal.download)
        route("/icon", "icon", portal.icon)
        route("/favicon.ico", "favicon", portal.icon)
        route("/static/portal.css", "style", lambda: Response(style, 200, STYLE_HEADERS, content_type="text/css"))
        route("/join/admin", "admin", lambda: see_other("/join"))
        for old in ("/files", "/download"):
            route(old, old, moved)
            route(old + "/<path:_rest>", old + "/", moved)

    @app.before_request
    def identity() -> Response | None:
        # A Remote-User that cannot be used is no person: refused everywhere but the open paths.
        if request.path not in OPEN_PATHS and who().user is None:
            return portal.page_error(403, "m_user")
        return None

    @app.before_request
    def deadline() -> Response | None:
        # A body in chunks has no length to check before it is read: refused.
        if request.headers.get("Transfer-Encoding"):
            return plain(400, "bad request\n")
        g.sock = request.environ.get("gunicorn.socket")
        if g.sock is not None:
            g.sock.settimeout(SOCKET_SECONDS)
        seconds = REQUEST_SECONDS
        if request.method == "POST" and request.path == "/packs/upload":
            seconds = config.upload_seconds
        elif request.method == "POST" and request.path == "/import/upload":
            seconds = config.import_seconds
        g.deadline = time.monotonic() + seconds
        return None

    @app.after_request
    def headers(response: Response) -> Response:
        for key, value in SECURITY_HEADERS.items():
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
