"""The portal as a Flask application in one mode (Config.mode); server.py serves it.

Every mode checks the person's groups and their role on the server itself on every request (the
proxy's headers, the host's servers-status, people.json), refuses a POST from another site and
one without its form's token, and answers only its own routes:

    view    GET  /                       the public front page: the servers' titles, addresses,
                                         states and player counts, nothing about people (no
                                         person: the proxy's headers are not read)
            GET  /servers                the servers                       (family or maintainers)
            GET  /signin                 303 to /servers (behind the proxy's sign-in)
            GET  /s?id=<id>              303 to /s/<id>/ (the header's server switcher)
            GET  /s/<id>/                a server's page: its state, who is online, the controls
            GET  /s/<id>/packs           its modpacks                      (family or maintainers)
            GET  /s/<id>/packs/<name>    a pack's download                 (family or maintainers)
            GET  /s/<id>/join            its sign-up page                  (family or maintainers)
            GET  /s/<id>/import          its world import page             (maintainers)
            GET  /s/<id>/backups         its world backups page            (maintainers, managers)
            GET  /s/<id>/backups/<name>  a world backup's download         (maintainers, managers)
            GET  /s/<id>/mods            its extra mods from Modrinth (MODS_DIR and the host's mod
                                         target); the search for its managers and the maintainers
            GET  /s/<id>/mods/<project>  a mod's versions that fit it and what it needs
                                                                           (maintainers, managers)
            GET  /s/<id>/resourcepack[/<project>]   its resource pack: what it offers, the one
                                         chosen from Modrinth (the host's resource_packs), a
                                         pack's versions to choose      (maintainers, managers)
            GET  /s/<id>/modpacks[/<project>]   Modrinth's Fabric modpacks, a modpack's versions to
                                         fetch (the host's modpack_fetch)  (maintainers)
            GET  /s/<id>/usage           its usage card's content alone, for portal.js to refresh
                                         (SERVER_STATS_DIR; server.stats)
            GET  /s/<id>/log             its log: the host's redacted tail (SERVER_LOGS_DIR;
                                         server.log: admins, owners, managers); /log/part the
                                         lines alone for portal.js, /log.txt as a text file
            GET  /s/<id>/files[/<path>]  its allowlisted files as the host copies them, one shown
                                         and edited (SERVER_FILES_DIR; server.files: owners)
            GET  /s/<id>/options         its options: server.properties' settings beyond the
                                         server page's                     (maintainers, managers)
            GET  /s/<id>/access          its owner, managers, tier, title and deletion
                                         (maintainers; managers: the title alone)
            GET  /new                    the form for a new server         (maintainers)
            GET  /deleted                the deleted servers in their grace period (maintainers)
            GET  /profile                the person's profile: who they are, their Minecraft names
            POST /profile                their own Minecraft names (PROFILES_DIR), then 303 back
            GET  /auth/callback, /signout   the portal's own sign-in's answer, its sign-out
                                         (AUTH_MODE=oidc)
            POST /join                   a request, then 303 to /s/<id>/join  (family)
            GET  /p/<id>.mrpack          a server's current modpack, for anybody (no person)
            GET  /icon, /favicon.ico     the icon
            GET  /static/portal.css      the pages' style
            GET  /static/fonts/PixelifySans.woff2   the headings' font
            GET  /progress               the operations under way as JSON (progress.py), for
                                         portal.js's refresh                 (family or maintainers)
            GET  /static/portal.js       the pages' script: the progress's refresh, an upload's
                                         percent (an enhancement: every page works without it)
            GET  /server, /join, /join/admin, /import, /backups[/<name>], /packs/<name>,
                 /files[/...], /download[/...]   301 to main's page (the addresses of before)
    decide  POST /join/decide            a decision                        (maintainers, managers)
    packs   POST /packs/upload, /packs/delete   an upload, a deletion      (maintainers)
            POST /packs/software         a software chosen (vanilla on a version the host offers) or
                                         taken back                        (maintainers)
            POST /packs/modrinth         a modpack view offered (signed) left for the host to fetch
                                                                           (maintainers)
    imports POST /import/upload, /import/cancel a world's archive, a cancellation  (maintainers)
    control POST /server/start           a start (the server's whitelisted players, its managers,
                                         the maintainers); with replace_server and
                                         replace_instance, of the server that runs, a start that
                                         stops it first (its managers, the maintainers, anyone
                                         once it has been empty REPLACE_EMPTY_MINUTES)
            POST /server/stop, /server/restart, /server/settings, /server/players,
                 /backups/create, /backups/restore   the controls          (maintainers, managers)
            POST /server/mods            add, remove or pin an extra mod view offered (signed)
            POST /server/files           an edit of one allowlisted text file, left for the host
                                         (server.files)
            POST /server/console         a console command (server.console: admins and owners any,
                                         managers console_allowlist.txt's), audited, rate limited
                                                                           (maintainers, managers)
    servers POST /servers/create, /servers/undelete           a new server, an undeletion (maintainers)
            POST /servers/delete, /servers/grant, /servers/revoke, /servers/transfer,
                 /servers/tier                           a server's lifecycle (maintainers)
            POST /servers/title                          its title (maintainers, its managers)
    engine  (no page) the docker backend's engine: the lifecycle and control requests done
            through the Docker API, the status files written (engine.py)
    all     GET  /healthz                the health check

A form names its server and instance (hidden fields; an upload's in its address, so they are
checked before the file is read), and its answer is a 303 to the server's page. A GET of a
writer's path (in whichever mode it reaches) is sent to main's page (303), one of the servers
mode's to the servers. A Remote-User the portal cannot
use (security.remote_user) is refused in every mode, with a description of it (never the
value) on stderr.
"""

# pylint: disable=too-many-lines  # a method per route and check, and the upload's reader

from __future__ import annotations

import contextlib
import dataclasses
import functools
import hashlib
import hmac
import ipaddress
import json
import math
import os
import pathlib
import re
import secrets
import sqlite3
import sys
import threading
import time
import urllib.parse
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from typing import Any, BinaryIO, Protocol, cast

from flask import Flask, Response, current_app, g, redirect, render_template, request
from werkzeug.exceptions import HTTPException, MethodNotAllowed, RequestEntityTooLarge
from werkzeug.http import http_date, parse_options_header, parse_range_header
from werkzeug.sansio.multipart import Data, Epilogue, Field, File, MultipartDecoder, NeedData

from . import (
    __version__,
    branding,
    console,
    control,
    datafiles,
    engine,
    gamerules,
    icons,
    imports,
    lifecycle,
    live,
    logs,
    logshare,
    mailer,
    modpacks,
    mods,
    oauth2,
    oidc,
    packs,
    pages,
    passwords,
    policy,
    profiles,
    progress,
    resourcepacks,
    resumable,
    servers,
    signup,
    software,
    stats,
    store,
    totp,
    ui,
    webauthn,
    worlds,
)
from .config import Config
from .security import (
    Limit,
    Unreadable,
    describe,
    display_name,
    groups_of,
    make_token,
    read_capped,
    remote_user,
    same_site,
    token_valid,
)

# A form's body at most (the requests', the decisions', a deletion's), and its fields.
BODY_MAX = 4096
FIELDS_MAX = 16
# The settings' forms (the options page's: every setting with the value it showed, the free texts
# percent-encoded twice over; the game rules' form: each rule with the value it showed): their body
# and fields at most.
SETTINGS_BODY_MAX = 16384
SETTINGS_FIELDS_MAX = 64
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
# The script (portal.js) is the portal's own file alone: the progress's refresh (connect-src: its
# /progress, an upload's XMLHttpRequest), never inline.
CSP = (
    "default-src 'none'; script-src 'self'; connect-src 'self'; style-src 'self'; img-src 'self';"
    " font-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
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
# The icon holds nobody's data: other sites (a start page's card) may show it, unlike every other
# answer (Cross-Origin-Resource-Policy same-origin, SECURITY_HEADERS).
ICON_HEADERS = {"Cache-Control": "private, max-age=86400", "Cross-Origin-Resource-Policy": "cross-origin"}
# The font never changes under its name (a new one would get another).
FONT_PATH = "/static/fonts/PixelifySans.woff2"
FONT_HEADERS = {"Cache-Control": "public, max-age=31536000, immutable"}
# The pages' script: the progress's refresh and an upload's percent (pages work without it).
SCRIPT_PATH = "/static/portal.js"
# The public front page: made at most once every FRONT_SECONDS for everyone (the same page for
# all, so the browsers and the proxy may keep it that long too), at most FRONT_PER_MINUTE a
# minute for each client (the proxy's X-Real-Ip).
FRONT_SECONDS = 15
FRONT_PER_MINUTE = 60
# The writers' paths, each with its page of a server (Server.href).
WRITER_PATHS = {
    "/join/decide": "join",
    "/packs/upload": "packs",
    "/packs/delete": "packs",
    "/packs/software": "packs",
    "/packs/modrinth": "packs",
    # (the server's icon: its options page's card, there only when the host copies icons)
    "/packs/icon": "options",
    "/import/upload": "import",
    "/import/cancel": "import",
    "/server/start": "",
    "/server/stop": "",
    "/server/restart": "",
    "/server/settings": "",
    "/server/players": "",
    "/backups/create": "backups",
    "/backups/restore": "backups",
    # (its page, /s/<id>/mods, is there only for a server with a mod target: a GET goes to the server page)
    "/server/mods": "",
    # (the console is on /s/<id>/log, there only with SERVER_LOGS_DIR: a GET goes to the server page)
    "/server/console": "",
    # (a new world, a dimension reset: the import page's world card, there only when the host reports the world)
    "/server/world": "import",
    # (the files page, there only with SERVER_FILES_DIR: a GET goes to the server page)
    "/server/files": "",
}
# The servers mode's paths, each with its action (its form's token purpose: servers-<action>).
LIFECYCLE_PATHS = {f"/servers/{action}": action for action in servers.LIFECYCLE_ACTIONS}
# The addresses of the single server's pages (0.4), now main's (301, for good: old mails).
LEGACY = {"/server": "", "/join": "join", "/join/admin": "join", "/import": "import", "/backups": "backups"}
PURPOSE_REQUEST, PURPOSE_DECIDE, PURPOSE_PACKS = "request", "decide", "packs"
PURPOSE_IMPORT, PURPOSE_CANCEL = "import", "import-cancel"
# The control forms: a start (the family's too), the stop and restart, the settings, the
# players, the backups.
PURPOSE_START, PURPOSE_SERVER, PURPOSE_SETTINGS = "start", "server", "settings"
# How often the log page asks for its lines again, in seconds: while the server runs, and else.
LOG_RUNNING, LOG_IDLE = 5, 30
# The console commands the log page lists at most.
CONSOLE_SHOWN = 10
PURPOSE_PLAYERS, PURPOSE_BACKUPS = "players", "backups"
# A server's extra mods (mods.py): their form, and the searches at Modrinth a person may make a
# minute; the mods pages' images (the projects' icons) from Modrinth's CDN too.
PURPOSE_MODS = "mods"
PURPOSE_CONSOLE = "console"
PURPOSE_WORLD = "world"
PURPOSE_FILES = "files"
EDITS_PER_HOUR = 30
# The server's icon (icons.py), on its options page; a log shared at mclo.gs (logshare.py): the
# shares a person may make an hour, and how long the log page offers the link and its take-down;
# a person's crash mails (their profile).
PURPOSE_ICON = "icon"
PURPOSE_SHARE = "log-share"
SHARES_PER_HOUR = 5
SHARE_SHOWN = 86400
PURPOSE_NOTIFY = "notify"
# Live updates (MODE=live, live.py): each topic a stream may follow with the permission it needs
# ("" none beyond the server's view), the browser's wait before it opens a stream again, the
# heartbeat, how often a stream checks the person's rights again, and a burst's wait.
LIVE_TOPICS = {"progress": "", "usage": "server.stats", "console": "server.console", "log": "server.log"}
LIVE_RETRY_MS = 3000
LIVE_HEARTBEAT = 15.0
LIVE_RECHECK = 30.0
LIVE_DEBOUNCE = 0.1
# The topics each page follows besides progress (live.md).
PAGE_TOPICS = {"server.html": ("usage",), "log.html": ("log", "console")}
# How long the backups page offers the person's newest backup as ready to download, in seconds.
READY_SECONDS = 3600
SEARCHES_PER_MINUTE = 20
MODS_CSP = CSP.replace("img-src 'self';", f"img-src 'self' {mods.ICON_PREFIX.rstrip('/')};")
# A person's own Minecraft names (their profile), and how many new ones a person may have looked
# up at Mojang an hour.
PURPOSE_PROFILE = "profile"
# The portal's own sign-out (AUTH_MODE=oidc).
PURPOSE_SIGN_OUT = "sign-out"
# A role granted or revoked in the portal (view, PORTAL_DB).
PURPOSE_ROLES = "roles"
LOOKUPS_PER_HOUR = 10
# The deleted servers' and the access page's states a server is deleted from (a failed creation too).
DELETABLE = ("active", "failed")
# Deadlines: a request's form within REQUEST_SECONDS, an upload within Config.upload_seconds (a
# world's archive within Config.import_seconds), a download within download_seconds (a slow
# reader gives its connection back); each read and
# write of the socket within SOCKET_SECONDS (server.py serves; the proxy sends whole headers).
REQUEST_SECONDS = 10
DOWNLOAD_SECONDS = 3600
# The slowest pace a download's deadline allows for (bytes a second): a 4 GB backup gets ~12 h.
DOWNLOAD_RATE = 100_000
SOCKET_SECONDS = 30
# A control request just left is shown as sent (?c=) until the host lists it, for an hour at most
# (an old link shows nothing); after SENT_LATE with since when.
SENT_SHOWN = 3600
SENT_LATE = 300
CHUNK = 1 << 16
# What answers with no person, and never reads the proxy's headers: the public front page, the
# health check, the style, its font and the icon (the refusal's page shows them). The proxy may
# route these alone without its sign-in (README, Deployment).
OPEN_PATHS = frozenset({"/", "/healthz", "/static/portal.css", FONT_PATH, "/icon", "/favicon.ico"})
# A server's current modpack, for anybody (a public path too: /p/<id>.mrpack, the proxy's
# PathRegexp ^/p/[a-z0-9][a-z0-9-]{0,31}\.mrpack$), at most PACK_PER_MINUTE a minute for a client,
# kept by browsers and the proxy PACK_SECONDS.
PUBLIC_PACK = re.compile(r"^/p/([a-z0-9][a-z0-9-]{0,31})\.mrpack$")
PACK_PER_MINUTE = 20
PACK_SECONDS = 300


# The portal's own sign-in's paths (AUTH_MODE=oidc, view): never sent on to /signin.
PASSKEY_SCRIPT = "/static/passkey.js"
SIGN_IN_PATHS = frozenset(
    {
        "/signin",
        "/auth/callback",
        "/signout",
        "/signin/oidc",
        "/signin/passkey",
        "/signin/password",
        "/signin/totp",
        "/signin/email",
        "/signin/link",
        "/email/verify",
        "/invite",
        "/invite/password",
        PASSKEY_SCRIPT,
    }
)
# The local accounts' passwords and mailed links: failed password sign-ins that lock an account
# (from anywhere) or a client for LOCK_SECONDS; sign-in links asked for a client and an address an
# hour; a link's minutes; the profile's sign-in methods' form.
PASSWORD_ACCOUNT_FAILURES = 10
PASSWORD_CLIENT_FAILURES = 20
LINKS_PER_CLIENT_HOUR = 5
LINKS_PER_ADDRESS_HOUR = 3
LINK_SECONDS = 900
VERIFY_SECONDS = 86400
PURPOSE_METHODS = "methods"
# A first password is set only this long after the session signed in (a fresh sign-in).
FRESH_SECONDS = 600
# An OAuth2 provider's sign-in in progress (oauth2.py), for at most oidc.LOGIN_SECONDS.
OAUTH_COOKIE = "__Host-portal-oauth"
# A provider's sign-ins begun and answers a client may bring a minute.
OAUTH_PER_MINUTE = 30
# The local accounts' forms (LOCAL_ACCOUNTS=1): the admins' (one token purpose, the action a
# field), a passkey's (its credential's parts, base64url: an RSA key and a long credential id fit),
# the sign-in attempts and invite pages a client may make a minute, and the failed passkey sign-ins
# that lock an account for LOCK_SECONDS.
PURPOSE_ACCOUNTS = "accounts"
ACCOUNT_ACTIONS = (
    "create",
    "invite",
    "revoke_invite",
    "rename",
    "disable",
    "enable",
    "remove",
    "revoke_passkeys",
    "revoke_password",
    "revoke_totp",
    "remove_email",
    "unlink_provider",
)
PASSKEY_BODY_MAX = 16384
PASSKEY_PER_MINUTE = 10
INVITE_PER_MINUTE = 30
LOCK_FAILURES = 5
LOCK_SECONDS = 900
INVITE_TOKEN = re.compile(r"^[A-Za-z0-9_-]{43}$")


# A resumable upload's steps (resumable.py), and the refusals that leave its partial file (they
# may pass: another step under way, a chunk not as it should be, the portal read-only for a while,
# the disk or the imports full).
RESUME_STEPS = frozenset({"start", "status", "chunk", "finish", "abort"})
RESUME_KEEP = frozenset({"resume_busy", "resume_chunk", "read_only", "space", "import_waiting", "server_unavailable"})
# The permission an upload's page needs (its form's checks before the body is read).
UPLOAD_PERMISSIONS = {"packs": "server.packs.upload", "import": "server.import", "options": "server.settings"}
# The permissions that make the server page's "Managing the server" part.
MANAGING = frozenset({"server.stop", "server.restart", "server.settings", "server.players", "server.ops"})


def only_for(permission: str) -> str:
    """The refusal's text key for a server permission: who holds it (by its least role)."""
    least = policy.SERVER_PERMISSIONS.get(permission, policy.ADMIN)
    keys = {
        policy.VIEWER: "forbidden",
        policy.PLAYER: "forbidden",
        policy.MODERATOR: "moderators_only",
        policy.MANAGER: "managers_only",
    }
    return (keys | {policy.OWNER: "owners_only"}).get(least, "maintainers_only")


def is_open(path: str) -> bool:
    """Whether a path answers with no person (OPEN_PATHS, a server's public modpack)."""
    return path in OPEN_PATHS or PUBLIC_PACK.fullmatch(path) is not None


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


class Kept:
    """A small upload kept in memory (a server's icon), at most limit bytes."""

    def __init__(self, limit: int, refusal: str) -> None:
        self.limit, self.refusal = limit, refusal
        self.data = b""

    def write(self, chunk: bytes) -> None:
        """Appends a chunk; PackRefused(refusal) beyond the limit."""
        if len(self.data) + len(chunk) > self.limit:
            raise packs.PackRefused(self.refusal)
        self.data += chunk

    def discard(self) -> None:
        """Forgets what came."""
        self.data = b""


@dataclasses.dataclass(frozen=True)
class Paths:  # pylint: disable=too-many-instance-attributes  # a path each
    """A server's files and folders: its folder in each per-function folder."""

    requests: Path
    decisions: Path
    accounts: Path
    packs: Path
    applied: Path | None
    imports: Path
    import_status: Path
    backups: Path
    # The host's redacted log files (None: no SERVER_LOGS_DIR).
    logs: Path | None = None
    # The host's samples of its usage (None: no SERVER_STATS_DIR).
    stats: Path | None = None
    # The host's copy of its allowlisted files (None: no SERVER_FILES_DIR).
    files: Path | None = None


def paths_of(config: Config, server_id: str) -> Paths:
    """A server's paths (server_id: a listed server's, servers.ID: no path made of what a
    person sent)."""
    return Paths(
        requests=config.requests_dir / server_id / "requests.json",
        decisions=config.decisions_dir / server_id / "decisions.json",
        accounts=config.signup_status_dir / server_id / "status.json",
        packs=config.packs_dir / server_id,
        applied=None if config.applied_dir is None else config.applied_dir / server_id,
        imports=config.imports_dir / server_id,
        import_status=config.import_status_dir / server_id / "status.json",
        backups=config.backups_dir / server_id,
        logs=None if config.server_logs_dir is None else config.server_logs_dir / server_id,
        stats=None if config.server_stats_dir is None else config.server_stats_dir / server_id,
        files=None if config.server_files_dir is None else config.server_files_dir / server_id,
    )


def log_every(tail: logs.Tail | None) -> int:
    """How often the log page asks again, in seconds: LOG_RUNNING while the server runs, else
    LOG_IDLE (a start shows within that)."""
    return LOG_RUNNING if tail is not None and tail.running else LOG_IDLE


def log_part_href(here: Here, only: bool) -> str:
    """The address of the log page's lines alone."""
    return here.server.href("log/part") + ("?only=problems" if only else "")


@dataclasses.dataclass(frozen=True)
class UsageShown:
    """A server's usage card: the address its content is asked again at, whether the server runs,
    and the host's numbers (None: none that hold now)."""

    href: str
    running: bool
    usage: stats.Usage | None


@dataclasses.dataclass(frozen=True)
class Here:
    """A request's server: every server, the one asked for, the person (Remote-User) and their
    highest role on it (policy.ROLES, "" for none), people.json, whether the portal may write (not
    READ_ONLY, a fresh status), and the person's permissions there."""

    all: servers.Servers
    server: servers.Server
    user: str
    role: str
    people: dict[str, servers.Person] | None
    writable: bool
    # The person's permissions on the server (policy.SERVER_PERMISSIONS they hold).
    can: frozenset[str] = frozenset()

    @property
    def open(self) -> bool:
        """Whether requests for the server may be made now: writable, the server active."""
        return self.writable and self.server.active


def plain(status: int, text: str, **headers: str) -> Response:
    """A short text answer."""
    return Response(text, status, headers, content_type="text/plain; charset=utf-8")


def see_other(location: str) -> Response:
    """303 See Other, the answer to a form (no input is reflected: location is fixed)."""
    return cast(Response, redirect(location, 303))


@dataclasses.dataclass(frozen=True)
class Who:
    """The person the proxy names: user "" when it names none, None when its user header cannot
    be used; name, what the pages show (the name header, else user); their groups (none without a
    user) and mail address (the proxy's, "" without one)."""

    user: str | None
    name: str
    groups: frozenset[str] = frozenset()
    email: str = ""
    # A local account's session (its generation: the grants' subject is "<id>:<generation>").
    local: bool = False
    generation: int = -1
    # When that session signed in (the portal's clock; 0: not known): a first password needs a fresh one.
    signed_in: float = 0.0


def who() -> Who:
    """The request's person (security.remote_user on the configured user header, HEADER_USER,
    with USER_DOMAIN), read once a request; a user header that cannot be used is described on
    stderr, never shown. Only the configured headers are read (a proxy that passes others, such as
    a visitor's own Remote-Groups beside its X-Forwarded-Groups, changes nothing). Nobody on the
    open paths: what they answer never depends on the proxy's headers (or a visitor's, where the
    proxy lets them through without its sign-in)."""
    found = g.get("who")
    if isinstance(found, Who):
        return found
    if is_open(request.path):
        g.who = found = Who("", "")
        return found
    portal = cast(Portal, current_app.extensions["portal"])
    config = portal.config
    if portal.sessions is not None:
        # The portal's own sign-in: its session cookie alone (the headers are anybody's then).
        cookie = request.cookies.get(oidc.SESSION_COOKIE, "")
        local = portal.sessions.load_local(cookie) if config.local_accounts else None
        loaded = portal.sessions.load_session(cookie)
        if local is not None:
            g.who = found = portal.local_who(*local)
        elif loaded is None or (config.local_accounts and loaded[0].user.startswith(store.LOCAL_PREFIX)):
            g.who = found = Who("", "")
        else:
            signed_in = loaded[0]
            name = display_name([signed_in.name.encode().decode("latin-1")], signed_in.user)
            g.who = found = Who(signed_in.user, name, signed_in.groups, signed_in.email)
        return found
    values = request.headers.getlist(config.header_user)
    user = remote_user(values, config.user_domain)
    if user is None:
        print(f"refused: a {config.header_user} the portal cannot use: {describe(values)}", file=sys.stderr, flush=True)
    if not user:
        g.who = found = Who(user, "")
        return found
    name = display_name(request.headers.getlist(config.header_name), user)
    groups = groups_of(",".join(request.headers.getlist(config.header_groups)))
    g.who = found = Who(user, name, groups, request.headers.get(config.header_email, ""))
    return found


def browser() -> dict[str, str]:
    """The request's headers that say where a form comes from (security.same_site), names in
    lower case."""
    return {key: request.headers.get(key, "") for key in ("sec-fetch-site", "origin", "host")}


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


class Portal:  # pylint: disable=too-many-public-methods,too-many-instance-attributes  # a method per route and check; its state
    """The portal's routes in one mode, on the configured folders."""

    def __init__(self, config: Config, clock: Callable[[], float] = time.time) -> None:
        self.config = config
        self.clock = clock
        # The texts, as the templates and ui's rows take them.
        self.words = ui.Words(config.group_noun)
        self.maintainer_words = ui.Words(config.group_noun, maintainer=True)
        self.uploading = threading.Lock()
        # The front page as made last (until when it holds, its body), and its limit.
        self.front: tuple[float, bytes] = (0.0, b"")
        self.front_lock = threading.Lock()
        self.front_limit = Limit(FRONT_PER_MINUTE, 60.0)
        self.pack_limit = Limit(PACK_PER_MINUTE, 60.0)
        # A new Minecraft name on a profile is looked up at Mojang (MOJANG_CHECK), its answer kept.
        self.name_check = profiles.NameCheck()
        self.lookup_limit = Limit(LOOKUPS_PER_HOUR, 3600.0)
        # The files page's edits a person may leave an hour (each writes a text for the host).
        self.edit_limit = Limit(EDITS_PER_HOUR, 3600.0)
        # The logs shared at mclo.gs (view): a person's shares an hour, and each person's shares of
        # each server (their links and take-down tokens), kept in memory SHARE_SHOWN.
        self.share_limit = Limit(SHARES_PER_HOUR, 3600.0)
        self.shares: dict[tuple[str, str], list[logshare.Shared]] = {}
        self.shares_lock = threading.Lock()
        # The live mode: its folders' watcher and its streams' slots.
        self.watcher = live.Watcher()
        self.slots = live.Slots(config.live_connections, config.live_per_person)
        # The mods pages' search at Modrinth (view), its answers kept, and each person's searches.
        self.modrinth = mods.Modrinth(config.modrinth_api, config.modrinth_contact)
        # Who may do what (policy.py: Casbin's enforcer, the grants of the policy snapshot), and
        # the grants' database (PORTAL_DB, view alone: it writes the snapshot).
        self.policy = policy.Policy(config.policy_file)
        self.database: store.Store | None = None
        if config.portal_db is not None and config.policy_file is not None and config.mode == "view":
            self.database = store.Store(config.portal_db, config.policy_file)
        # The local accounts' passkeys (LOCAL_ACCOUNTS=1, view): the relying party (PUBLIC_URL, its
        # host the RP ID), the limits, the failed sign-ins per account, the challenges used.
        self.party: webauthn.Party | None = None
        if config.local_accounts and config.mode == "view" and self.database is not None:
            self.party = webauthn.Party(config.public_url, urllib.parse.urlsplit(config.public_url).hostname or "")
        self.passkey_limit = Limit(PASSKEY_PER_MINUTE, 60.0)
        self.invite_limit = Limit(INVITE_PER_MINUTE, 60.0)
        self.failures: dict[tuple[str, str], tuple[int, float]] = {}
        self.passkey_lock = threading.Lock()
        # Passwords and mailed links: the mail server (SMTP_HOST, view), the limits, the failed
        # password sign-ins by account and by client.
        self.mailer: mailer.Mailer | None = None
        # The last mail that could not be sent (when, and the error's kind: no address), for the
        # admins' accounts page.
        self.mail_failed: tuple[float, str] | None = None
        if config.smtp_host and self.party is not None:
            self.mailer = mailer.Mailer(
                config.smtp_host,
                config.smtp_port,
                config.smtp_from,
                config.smtp_security,
                config.smtp_user,
                config.smtp_password,
            )
        self.link_client_limit = Limit(LINKS_PER_CLIENT_HOUR, 3600.0)
        self.link_address_limit = Limit(LINKS_PER_ADDRESS_HOUR, 3600.0)
        self.password_failures: dict[str, tuple[int, float]] = {}
        # The OAuth2 providers a friend may sign in with (OAUTH2_*, view), and their paths that need
        # no session (their start and their answer).
        self.providers: dict[str, oauth2.Provider] = {}
        if self.party is not None:
            for name, client_id, secret, redirect_uri in config.oauth_providers:
                self.providers[name] = oauth2.Provider(oauth2.PRESETS[name], client_id, secret, redirect_uri)
        self.oauth_limit = Limit(OAUTH_PER_MINUTE, 60.0)
        self.open_sign_in = frozenset(
            path for name in self.providers for path in (f"/auth/{name}/start", f"/auth/{name}/callback")
        )
        self.search_limit = Limit(SEARCHES_PER_MINUTE, 60.0)
        # The portal's own sign-in (AUTH_MODE=oidc): the sessions in every mode, the client in view.
        self.sessions: oidc.Sessions | None = None
        self.client: oidc.Client | None = None
        if config.auth_mode == "oidc":
            self.sessions = oidc.Sessions(config.secret, config.session_hours)
            if config.mode == "view":
                settings = oidc.Settings(
                    issuer=config.oidc_issuer,
                    client_id=config.oidc_client_id,
                    client_secret=config.oidc_client_secret,
                    public_url=config.public_url,
                    scopes=config.oidc_scopes,
                    user_claim=config.oidc_user_claim,
                    groups_claim=config.oidc_groups_claim,
                    user_domain=config.user_domain,
                    algorithm=config.oidc_algorithm,
                )
                # The clock as it is at each call (the tests set their own).
                self.client = oidc.Client(settings, lambda: self.clock())  # pylint: disable=unnecessary-lambda

    # Who may do what, on which server.

    def person(self) -> policy.Person:
        """The request's person as the rules see them (read once a request): an admin by the
        sign-in's groups (ADMIN_GROUPS) and, while it is there, people.json (a former admin's session
        changes nothing); a player by the sign-in's (PLAYER_GROUPS), and by people.json too for the
        host's manager grants."""
        found = g.get("person")
        if isinstance(found, policy.Person):
            return found
        g.person = found = self.person_of(who())
        return found

    def person_of(self, signed_in: Who) -> policy.Person:
        """A sign-in's person as the rules see them now (person; people.json read again)."""
        user, groups = signed_in.user or "", signed_in.groups
        if signed_in.local:
            # A local account: its grants alone, under its session's generation (never an admin,
            # never a global role: policy.py).
            return policy.Person(user, local=True, subject=f"{user}:{signed_in.generation}")
        people = self.people()
        player = bool(groups & self.config.player_groups)
        return policy.Person(
            user=user,
            admin=bool(groups & self.config.admin_groups) and servers.in_people(people, user, self.config.admin_groups),
            player=player,
            host_player=player and servers.in_people(people, user, self.config.player_groups),
        )

    def local_who(self, account_id: str, generation: int, signed_in: float = 0.0) -> Who:
        """A local account's session's person: in view (the database's) while its account is there,
        enabled and of the session's generation, with its name; in the other modes the session's
        id and generation alone (the policy snapshot holds that account's grants under that
        generation while it holds: a stale session matches none). Nobody for anything else."""
        if not store.ACCOUNT_ID.fullmatch(account_id):
            return Who("", "")
        if self.database is None:
            return Who(account_id, account_id, local=True, generation=generation, signed_in=signed_in)
        found = self.database.account(account_id)
        if found is None or found.disabled or found.generation != generation:
            return Who("", "")
        return Who(found.id, found.name, local=True, generation=generation, signed_in=signed_in)

    def people(self) -> dict[str, servers.Person] | None:
        """The host's people.json (None while it is missing)."""
        return servers.read_people(self.config.people_file)

    def allowed(self, permission: str, server: servers.Server | None = None) -> bool:
        """Whether the request's person holds the permission (on the server): policy.Policy.allowed,
        the one check every page and writer makes."""
        return self.policy.allowed(self.person(), permission, server)

    def member(self) -> bool:
        """Whether the person may use the portal at all (a role somewhere: policy.Policy.member)."""
        return self.policy.member(self.person())

    def maintainer(self) -> bool:
        """Whether the person is an admin (the global permissions: servers.create among them)."""
        return self.allowed("servers.create")

    def names_of(self, user: str, people: dict[str, servers.Person] | None) -> tuple[tuple[str, ...], bool]:
        """The person's Minecraft names and whether they are the host's (profiles.own_names:
        people.json's, else their profile's); Unreadable for a profiles file that is not as it
        should be."""
        host = (people or {}).get(user, servers.Person()).minecraft
        if host:
            return host, True
        # A profile's name the host gave another person, or reserved, since it was saved: not theirs.
        others = {name.casefold() for found in (people or {}).values() for name in found.minecraft}
        others |= {name.casefold() for name in self.config.reserved}
        own = profiles.read_profiles(self.config.profiles_dir).get(user, ())
        return profiles.own_names((), tuple(name for name in own if name.casefold() not in others))

    def servers(self) -> servers.Servers:
        """The host's servers (SERVERS while its status is missing); Unreadable, UpdatePending."""
        return servers.read_servers(self.config.servers_status_file, self.clock(), self.config.servers)

    def here(self, server_id: str, every: servers.Servers | None = None) -> Here | None:
        """The request's server and the person's role on it; None when no such server is listed."""
        every = every if every is not None else self.servers()
        server = every.get(server_id)
        if server is None:
            return None
        people = self.people()
        person = self.person()
        can = frozenset(name for name in policy.SERVER_PERMISSIONS if self.policy.allowed(person, name, server))
        role = self.policy.top_role(person, server)
        # The host's owner (an admin while it counts) is shown as the owner, as before roles.
        if role == policy.ADMIN and server.owner == person.user:
            role = policy.OWNER
        return Here(every, server, person.user, role, people, not self.config.read_only and every.fresh, can)

    def paths(self, here: Here) -> Paths:
        """The server's paths."""
        return paths_of(self.config, here.server.id)

    def states(self, here: Here) -> list[signup.Json]:
        """Every sign-up request of the server with its state."""
        files = self.paths(here)
        return signup.request_states(signup.read_requests(files.requests), signup.read_decisions(files.decisions))

    def reserved(self, here: Here) -> frozenset[str]:
        """The always-admitted names (RESERVED), main's alone."""
        return self.config.reserved if here.server.id == servers.MAIN else frozenset()

    def may_start(self, here: Here) -> bool:
        """Whether the person may start the server: server.start, and server.stop too (its managers,
        owners, the admins) or its whitelist."""
        if "server.start" not in here.can:
            return False
        if "server.stop" in here.can:
            return True
        states = self.states(here)
        names, host = self.names_of(here.user, here.people)
        return servers.whitelisted(here.user, here.server, states, names, self.reserved(here), host)

    def conflict(self, here: Here) -> ui.Conflict | None:
        """The server that runs instead of this one (servers-status running), None when none
        does: how many play on it (servers-status, else its control status), and whether the
        person may stop it for this one: its managers and the maintainers always, anyone once it
        has been empty REPLACE_EMPTY_MINUTES (servers-status empty_since; not known: not)."""
        every = here.all
        other = every.get(every.running) if every.running and every.running != here.server.id else None
        if other is None:
            return None
        now = self.clock()
        status = control.read_status(self.config.control_status_file, now, other.id, other.instance)
        players = every.running_players
        if players is None and status.state:
            players = len(status.players) if status.running else 0
        # The time-based exception needs the host's own word: no player (servers-status, not the
        # control status's fallback) since a real time.
        empty = every.empty_since if every.running_players == 0 and control.parse_time(every.empty_since) > 0 else ""
        long_empty = bool(empty) and now - control.parse_time(empty) >= self.config.replace_empty_minutes * 60
        on_other = self.here(other.id, every)
        manages_other = on_other is not None and "server.stop" in on_other.can
        # A local account never stops a host-managed server, not even an empty one.
        long_empty = long_empty and not (self.person().local and other.host_managed)
        # The host's own sleeps_at (keep-awakes included) first, else the time it has been empty.
        at = control.parse_time(status.sleeps_at) if status.sleeps_at else 0.0
        if not at and empty and status.sleep_minutes:
            at = control.parse_time(empty) + status.sleep_minutes * 60
        sleeps_at = ui.time_tag(at) if at else ""
        return ui.Conflict(other, players, manages_other or long_empty, status.sleep_minutes, sleeps_at)

    def start_token(self, here: Here, status: control.Status) -> str:
        """The start's token for the person ("" when they may not start the server now: not on
        its whitelist nor running it, or it runs or is being changed)."""
        try:
            may_start = status.startable and self.may_start(here)
        except Unreadable:
            may_start = False
        return self.token(here, PURPOSE_START, may_start)

    # Pages.

    def page(self, template: str, status: int = 200, here: Here | None = None, **context: Any) -> Response:
        """A page with the header (the server's pages when it is one of a server's, here; who is
        signed in, the sign-out link) and the footer (the version, who is signed in)."""
        context.setdefault("read_only", here is not None and not here.writable)
        context.setdefault("public", False)
        name = who().name
        html = render_template(
            template,
            t=self.page_words(),
            site=self.config.title,
            here=here,
            owner=servers.owner_shown(here.server, here.people, self.config.admin_groups) if here else "",
            mods_on=here is not None and self.mods_target(here) is not None,
            logs_on=self.config.server_logs_dir is not None,
            files_on=self.config.server_files_dir is not None,
            person_name=name,
            person_user=who().user or "",
            initial=name[:1].upper(),
            sign_out_url=self.config.sign_out_url,
            accounts_link=self.config.local_accounts and self.allowed("accounts.manage"),
            sign_out_token=(
                make_token(self.config.secret, PURPOSE_SIGN_OUT, who().user or "", self.clock())
                if self.client is not None and who().user
                else ""
            ),
            running=self.running(status, bool(name) and not context["public"]),
            stream=self.stream_href(template, status, here, bool(name) and not context["public"]),
            version=__version__,
            **context,
        )
        return Response(html, status, content_type="text/html; charset=utf-8")

    def page_words(self) -> ui.Words:
        """The texts as the page's reader is told them: a maintainer's say where to look."""
        try:
            return self.maintainer_words if who().user and self.maintainer() else self.words
        except Unreadable, servers.UpdatePending:
            return self.words

    def stream_href(self, template: str, status: int, here: Here | None, person: bool) -> str:
        """The address of the live stream a page opens (LIVE=1, view's pages of the signed-in): its
        server and the topics it shows (progress, and PAGE_TOPICS'); "" for none."""
        if not self.config.live or self.config.mode != "view" or not person or status >= 400:
            return ""
        topics = ",".join(("progress", *PAGE_TOPICS.get(template, ())))
        query = urllib.parse.urlencode({"s": here.server.id, "on": topics} if here else {"on": topics}, safe=",")
        return f"/live?{query}"

    def running(self, status: int, person: bool) -> list[ui.Op] | None:
        """What is under way for the header's list on a page of the signed-in (view's pages, not
        an error's), None on the others (no list, no script)."""
        if self.config.mode != "view" or not person or status >= 400 or not self.member():
            return None
        try:
            return self.operations()[0]
        except Unreadable, servers.UpdatePending:
            return []

    def page_error(self, status: int, key: str, here: Here | None = None) -> Response:
        """An error page with a fixed text."""
        return self.page("error.html", status, here, key=key, read_only=False)

    def message(self) -> str:
        """The message a form's answer names (?m=), when it is one of ui.MESSAGES."""
        key = request.args.get("m", "")
        return key if key in ui.MESSAGES else ""

    def outcome(self, every: servers.Servers, server_id: str = "") -> ui.Outcome | None:
        """The host's answer to the lifecycle request a form's answer names (?r=, its id): its
        state and message key, "unseen" while the host does not report it yet (also for one on
        another server than server_id, when given: a page tells nothing of other servers'
        requests); None without one."""
        asked = request.args.get("r", "")
        if not servers.REQUEST_ID.fullmatch(asked):
            return None
        found = next((item for item in every.requests if item.id == asked), None)
        if found is None or (server_id and found.server != server_id):
            return ui.Outcome("unseen")
        return ui.Outcome(found.state, ui.lifecycle_message(found.action, found.message))

    def token(self, here: Here, purpose: str, allowed: bool = True) -> str:
        """A form's token for the person, "" when the form is not to be shown (not allowed, or
        no request may be made for the server now)."""
        return make_token(self.config.secret, purpose, here.user, self.clock()) if allowed and here.open else ""

    def visit(self, server_id: str, permission: str = "server.view") -> Here | Response:
        """A server's page's checks: a member, a listed server, and the permission there (else 403
        with who holds it: only_for)."""
        if not self.member():
            return self.page_error(403, "forbidden")
        here = self.here(server_id)
        if here is None:
            return self.page_error(404, "not_found")
        if permission not in here.can:
            return self.page_error(403, only_for(permission), here)
        return here

    def front_page(self) -> Response:
        """The public front page, the same for everyone (who(): nobody on it), made at most once
        every FRONT_SECONDS; 429 beyond FRONT_PER_MINUTE a minute for a client."""
        now = self.clock()
        if not self.front_limit.allow(client(), now):
            return plain(429, f"{self.words('too_many')}\n", **{"Retry-After": "60"})
        with self.front_lock:
            until, body = self.front
            if now >= until or now < until - FRONT_SECONDS:
                body = self.page(
                    "front.html", public=True, cards=self.public_cards(), state_class=ui.server_state_class
                ).get_data()
                self.front = (now + FRONT_SECONDS, body)
        headers = {"Cache-Control": f"public, max-age={FRONT_SECONDS}"}
        return Response(body, 200, headers, content_type="text/html; charset=utf-8")

    def public_cards(self) -> list[ui.PublicCard]:
        """The active servers as anybody may see them: title, address, state, how many play (a
        count: never a name, an owner or a manager)."""
        cards: list[ui.PublicCard] = []
        every = self.servers()
        for server in every.servers:
            if not server.active:
                continue
            status = control.read_status(self.config.control_status_file, self.clock(), server.id, server.instance)
            players = len(status.players) if status.running else 0
            pack = f"/p/{server.id}.mrpack" if every.fresh and self.public_pack(server) is not None else ""
            version = self.observed_software(server, status).minecraft
            cards.append(
                ui.PublicCard(server.title, server.address, status.state, players, status.max_players, pack, version)
            )
        return cards

    def public_pack(self, server: servers.Server) -> packs.Pack | None:
        """The modpack an active server runs (the pack job's CURRENT.txt), the upload of exactly
        that name its packs folder lists; None for a server not active, without a pack, or one
        not listed (never another upload). The callers want a fresh servers-status besides."""
        if not server.active:
            return None
        folder = paths_of(self.config, server.id).packs
        current = packs.current_pack(folder)
        if not current:
            return None
        try:
            return packs.find_pack(folder, current)
        except Unreadable:
            return None

    def observed_software(self, server: servers.Server, status: control.Status) -> software.Software:
        """What the server runs as the host observes it (software.py): the control status's, its
        packs folder's CURRENT.txt and that upload's index, the servers job's mod target."""
        folder = paths_of(self.config, server.id).packs
        target = software.Software(server.mods.loader, server.mods.minecraft) if server.mods else None
        reported = software.from_status(status.software, status.loader, status.loader_version, status.version)
        current = packs.current_pack(folder)
        return software.observed(reported, current, folder, target, modpack=status.software == "modpack")

    def usage_shown(self, here: Here, status: control.Status) -> UsageShown | None:
        """The server's usage card for this person: None without SERVER_STATS_DIR or the
        permission (no card); else the host's numbers while the server runs (stats.py)."""
        folder = paths_of(self.config, here.server.id).stats
        if folder is None or "server.stats" not in here.can:
            return None
        found = stats.read_usage(folder, here.server.instance, self.clock()) if status.running else None
        return UsageShown(here.server.href("usage"), status.running, found)

    def usage_part(self, server_id: str) -> Response:
        """The usage card's content alone (usage.html's), for portal.js to put in place; 404
        without SERVER_STATS_DIR."""
        here = self.visit(server_id, "server.stats")
        if isinstance(here, Response):
            return here
        server = here.server
        status = control.read_status(self.config.control_status_file, self.clock(), server.id, server.instance)
        shown = self.usage_shown(here, status)
        if shown is None:
            return self.page_error(404, "not_found", here)
        html = render_template("usage.html", t=self.words, usage=shown, part=True)
        every = shown.usage.refresh if shown.usage else 30
        headers = {"X-Portal-Fragment": "live", "X-Portal-Every": str(every), "Cache-Control": "no-store"}
        return Response(html, 200, headers, content_type="text/html; charset=utf-8")

    def log_visit(self, server_id: str) -> tuple[Here, logs.Tail | None, bool, str] | Response:
        """A log page's checks (server.log; 404 without SERVER_LOGS_DIR), the host's tail, whether
        the errors and warnings alone are asked for (?only=problems), and where the tail's lines end
        in the append-only tail ("" without one: log_tail)."""
        here = self.visit(server_id, "server.log")
        if isinstance(here, Response):
            return here
        folder = paths_of(self.config, here.server.id).logs
        if folder is None:
            return self.page_error(404, "not_found", here)
        tail, end = self.log_tail(folder, here.server.instance)
        return here, tail, request.args.get("only") == "problems", end

    @staticmethod
    def log_tail(folder: Path, instance: str) -> tuple[logs.Tail | None, str]:
        """The host's tail of a server's output (its state from latest.json), its lines from the
        append-only tail when the host keeps one (live.md), and where those end ("" otherwise)."""
        tail = logs.read_latest(folder, instance)
        found = logs.live_tail(folder, instance)
        if tail is None or found is None:
            return tail, ""
        return dataclasses.replace(tail, lines=found[0]), str(found[1])

    def log_page(self, server_id: str) -> Response:
        """A server's log page: the host's redacted tail, refreshed by portal.js while it runs."""
        visited = self.log_visit(server_id)
        if isinstance(visited, Response):
            return visited
        here, tail, only, end = visited
        return self.page(
            "log.html",
            here=here,
            tail=tail,
            only=only,
            log_from=end,
            every=log_every(tail),
            part_href=log_part_href(here, only),
            message=self.message(),
            request_class=ui.import_state_class,
            **self.console_shown(here),
            **self.share_shown(here),
        )

    def console_shown(self, here: Here) -> dict[str, Any]:
        """The console's part of the log page for this person ({} without server.console): the
        form's token (none while the portal may not write), whether any command may be sent, the
        managers' commands, and the commands sent lately with the host's answers."""
        if "server.console" not in here.can:
            return {}
        server, now = here.server, self.clock()
        status = control.read_status(self.config.control_status_file, now, server.id, server.instance)
        commands = [item for item in status.requests if item.action == "command"][:CONSOLE_SHOWN]
        return {
            "console_token": self.token(here, PURPOSE_CONSOLE, here.open),
            "console_full": here.role in console.FULL_ROLES,
            "manager_commands": sorted(console.manager_commands()),
            "console_running": status.running,
            "commands": commands,
            "sent": self.sent_op(server, status, now, False),
            "console_href": server.href("console") + (f"?c={request.args['c']}" if "c" in request.args else ""),
            "command_max": control.COMMAND_MAX,
        }

    def console_part(self, server_id: str) -> Response:
        """The console's commands sent lately alone, for portal.js (X-Portal-Fragment: live)."""
        here = self.visit(server_id, "server.console")
        if isinstance(here, Response):
            return here
        shown = self.console_shown(here)
        html = render_template("console.html", t=self.words, part=True, request_class=ui.import_state_class, **shown)
        headers = {"X-Portal-Fragment": "live", "X-Portal-Every": str(LOG_RUNNING), "Cache-Control": "no-store"}
        return Response(html, 200, headers, content_type="text/html; charset=utf-8")

    def log_part(self, server_id: str) -> Response:
        """The log page's lines alone, for portal.js (X-Portal-Fragment: live)."""
        visited = self.log_visit(server_id)
        if isinstance(visited, Response):
            return visited
        here, tail, only, end = visited
        download = here.server.href("log.txt")
        html = render_template("log_lines.html", t=self.words, tail=tail, only=only, part=True, download_href=download)
        headers = {"X-Portal-Fragment": "live", "X-Portal-Every": str(log_every(tail)), "Cache-Control": "no-store"}
        if end:
            # Where the lines end in the append-only tail: the live stream goes on from there.
            headers["X-Portal-Log-From"] = end
        return Response(html, 200, headers, content_type="text/html; charset=utf-8")

    def log_download(self, server_id: str) -> Response:
        """The host's redacted tail as a text file (the lines the page shows, every one)."""
        visited = self.log_visit(server_id)
        if isinstance(visited, Response):
            return visited
        here, tail, _, _ = visited
        if tail is None:
            return self.page_error(404, "not_found", here)
        headers = {
            "Content-Disposition": f'attachment; filename="{here.server.id}-log.txt"',
            "Cache-Control": "no-store",
        }
        return Response(tail.text(), 200, headers, content_type="text/plain; charset=utf-8")

    def share_shown(self, here: Here) -> dict[str, Any]:
        """The log page's sharing at mclo.gs for this person ({} without server.log.share or
        MCLOGS_API): the form's token ("" while the portal may not write: only a take-down then),
        and their shares of the server's log while they are kept (the newest first)."""
        if "server.log.share" not in here.can or not self.config.mclogs_api:
            return {}
        now = self.clock()
        with self.shares_lock:
            kept = [item for item in self.shares.get((here.user, here.server.id), []) if now - item.at < SHARE_SHOWN]
        return {
            "share_token": make_token(self.config.secret, PURPOSE_SHARE, here.user, now) if here.writable else "",
            "remove_token": make_token(self.config.secret, PURPOSE_SHARE, here.user, now),
            "shared": kept[::-1],
            "share_site": urllib.parse.urlsplit(logshare.site_of(self.config.mclogs_api)).hostname or "",
        }

    # pylint: disable-next=too-many-return-statements,too-many-branches  # one per check
    def post_share(self, server_id: str) -> Response:
        """A server's log shared at mclo.gs (view; server.log.share, MCLOGS_API, while the portal may
        write): every line of its log page (the host's redacted tail, redacted again), once the person
        ticked that it becomes public, at most SHARES_PER_HOUR an hour; action remove (also while
        read-only) takes one of their shares of it (share: its id) down again. Each share's link and
        take-down token are kept in memory SHARE_SHOWN."""
        if not self.member():
            return self.page_error(403, "forbidden")
        if not same_site(browser()):
            return plain(403, "refused\n")
        form = self.form()
        if isinstance(form, Response):
            return form
        here = self.here(server_id)
        if here is None:
            return self.page_error(404, "not_found")
        if "server.log.share" not in here.can:
            return self.page_error(403, only_for("server.log.share"), here)
        page, api, now = here.server.href("log"), self.config.mclogs_api, self.clock()
        folder = paths_of(self.config, here.server.id).logs
        if not api or folder is None:
            return see_other(f"{page}?m=share_off")
        if not token_valid(self.config.secret, PURPOSE_SHARE, here.user, form.get("token", ""), now):
            return see_other(f"{page}?m=token")
        key = (here.user, here.server.id)
        if form.get("action") == "remove":
            return see_other(f"{page}?m={self.take_down(key, form.get('share', ''))}")
        if not here.writable:
            return see_other(f"{page}?m=read_only")
        if form.get("confirm") != "1":
            return see_other(f"{page}?m=share_confirm")
        tail = self.log_tail(folder, here.server.instance)[0]
        if tail is None or not tail.lines:
            return see_other(f"{page}?m=share_empty")
        if not self.share_limit.allow(here.user, now):
            return see_other(f"{page}?m=share_rate")
        try:
            shared = logshare.share(api, tail.text(), now)
        except logshare.ShareFailed as error:
            print(f"log share: not shared: {error}", file=sys.stderr, flush=True)
            return see_other(f"{page}?m=share_failed")
        print(f"log share: {here.user} shared {here.server.id}'s log as {shared.id}", file=sys.stderr, flush=True)
        with self.shares_lock:
            # Every share kept until it is old (at most SHARES_PER_HOUR an hour each): none is lost.
            self.shares = {
                item: fresh
                for item, found in self.shares.items()
                if (fresh := [one for one in found if now - one.at < SHARE_SHOWN])
            }
            self.shares.setdefault(key, []).append(shared)
        return see_other(f"{page}?m=share_done")

    def take_down(self, key: tuple[str, str], share_id: str) -> str:
        """One of the person's shares of a server's log (key: the person, the server; share_id: its
        id) taken down at mclo.gs; the message key."""
        with self.shares_lock:
            shared = next((item for item in self.shares.get(key, []) if item.id == share_id), None)
        if shared is None:
            return "share_missing"
        try:
            logshare.take_down(self.config.mclogs_api, shared)
        except logshare.ShareFailed as error:
            print(f"log share: not taken down: {error}", file=sys.stderr, flush=True)
            return "share_failed"
        with self.shares_lock:
            left = [item for item in self.shares.get(key, []) if item != shared]
            if left:
                self.shares[key] = left
            else:
                self.shares.pop(key, None)
        return "share_removed"

    def server_icon(self, server_id: str) -> Response:
        """A server's icon (packs.ICON, while the host copies icons), for its pages."""
        here = self.visit(server_id)
        if isinstance(here, Response):
            return here
        found = packs.read_icon(self.paths(here).packs, icons.UPLOAD_MAX) if here.all.icon else None
        if found is None:
            return self.page_error(404, "not_found", here)
        return Response(found[0], 200, {"Cache-Control": "private, max-age=300"}, content_type="image/png")

    def icon_version(self, here: Here) -> str:
        """The address of the server's icon as it is now ("" without one, or while the host copies
        none): its time in the query, so a new one is fetched anew."""
        found = packs.read_icon(self.paths(here).packs, icons.UPLOAD_MAX) if here.all.icon else None
        return "" if found is None else f"{here.server.href('icon.png')}?v={int(found[1])}"

    # Live updates (MODE=live, live.py): /live's Server-Sent Events.

    def live_topics(self, here: Here | None) -> dict[str, list[Path]]:
        """The topics a stream may follow for this person (none for a server they may not see),
        each with the folders whose changes it reports: progress (the control and servers status,
        and the server's own progress files), usage (server.stats, SERVER_STATS_DIR), console
        (server.console) and log (server.log, SERVER_LOGS_DIR)."""
        config = self.config
        found: dict[str, list[Path]] = {
            "progress": [config.control_status_file.parent, config.servers_status_file.parent]
        }
        if here is None:
            return found
        files = self.paths(here)
        found["progress"] += [files.import_status.parent, files.accounts.parent, files.packs, files.backups]
        if files.applied is not None:
            found["progress"].append(files.applied)
        if files.stats is not None and "server.stats" in here.can:
            found["usage"] = [files.stats]
        if "server.console" in here.can:
            found["console"] = [config.control_status_file.parent]
        if files.logs is not None and "server.log" in here.can:
            found["log"] = [files.logs]
        return found

    def live_stream(self) -> Response:  # pylint: disable=too-many-return-statements  # one per check
        """GET /live (MODE=live): a stream of Server-Sent Events for a page (s: its server, on: the
        topics it shows, comma-separated), those of live_topics the person may follow (others left
        out; none: 404); from the log's position in Last-Event-ID, else ?last=. At most
        LIVE_CONNECTIONS at once, LIVE_PER_PERSON a person (429, 503: the page keeps polling)."""
        if not self.member():
            return plain(403, "forbidden\n")
        server_id = request.args.get("s", "")
        here = self.here(server_id) if server_id else None
        if server_id and (here is None or "server.view" not in here.can):
            return plain(404, "not found\n")
        allowed = self.live_topics(here)
        asked = [topic for topic in request.args.get("on", "progress").split(",") if topic in allowed]
        topics = {topic: allowed[topic] for topic in dict.fromkeys(asked)}
        if not topics:
            return plain(404, "not found\n")
        position = logs.parse_position(request.headers.get("Last-Event-ID", "") or request.args.get("last", ""))
        person = self.person()
        refused = self.slots.take(person.user)
        if refused:
            status = 429 if refused == "person" else 503
            return plain(status, f"{self.words('too_many')}\n", **{"Retry-After": "60"})
        events = self.live_events(topics, here, who(), position)
        headers = {"Cache-Control": "no-store", "X-Accel-Buffering": "no"}
        body = live.Stream(events, functools.partial(self.slots.give_back, person.user))
        return Response(body, 200, headers, content_type="text/event-stream; charset=utf-8", direct_passthrough=True)

    def live_still(self, signed_in: Who, here: Here | None, topics: Sequence[str]) -> bool:
        """Whether the person may still follow the stream's topics (people.json, the grants and the
        server read again: its server listed, of the same instance, their permissions there):
        checked again every LIVE_RECHECK seconds; not when a file cannot be read."""
        try:
            every = self.servers()
            person = self.person_of(signed_in)
        except Unreadable, servers.UpdatePending:
            return False
        if not self.policy.member(person):
            return False
        if here is None:
            return True
        server = every.get(here.server.id)
        needed = [LIVE_TOPICS[topic] for topic in topics if LIVE_TOPICS[topic]]
        return (
            server is not None
            and server.instance == here.server.instance
            and all(self.policy.allowed(person, permission, server) for permission in ["server.view", *needed])
        )

    def live_events(  # pylint: disable=too-many-locals,too-many-branches  # the stream's state
        self,
        topics: dict[str, list[Path]],
        here: Here | None,
        signed_in: Who,
        position: logs.Position | None,
    ) -> Iterator[bytes]:
        """The stream's events: hello (the topics; the retry), the log's lines after position (when
        given), then each topic's change as it comes (log: its new lines), a ping every
        LIVE_HEARTBEAT seconds, the person's rights checked again every LIVE_RECHECK; it ends after
        LIVE_SECONDS (the browser opens it again) or when they no longer hold."""
        watcher, clock = self.watcher, time.monotonic
        folders = {folder for found in topics.values() for folder in found}
        watcher.add(folders)
        seen = watcher.snapshot(folders)
        # Where the log is now (or the lines after the position given), before anything is sent.
        log_folder = topics["log"][0] if "log" in topics else None
        instance = here.server.instance if here is not None else ""
        chunk = b""
        if log_folder is not None:
            if position is None:
                found = logs.live_tail(log_folder, instance, 0)
                position = found[1] if found is not None else logs.Position(0, 0)
            else:
                position, chunk = self.live_log(log_folder, instance, position)
        yield live.event("hello", json.dumps({"topics": list(topics)}), retry=LIVE_RETRY_MS)
        if chunk:
            yield chunk
        started = checked = clock()
        while clock() - started < self.config.live_seconds:
            changed = watcher.wait(seen, min(LIVE_HEARTBEAT, max(0.0, self.config.live_seconds - (clock() - started))))
            if clock() - checked >= LIVE_RECHECK:
                checked = clock()
                if not self.live_still(signed_in, here, list(topics)):
                    break
            if not changed:
                yield live.PING
                continue
            # A burst of writes (a file written, then renamed) is one change.
            time.sleep(LIVE_DEBOUNCE)
            now = watcher.snapshot(folders)
            changed = {folder for folder in folders if now[folder] != seen[folder]}
            seen = now
            for topic, found in topics.items():
                if not changed & set(found):
                    continue
                if topic == "log" and log_folder is not None and position is not None:
                    position, chunk = self.live_log(log_folder, instance, position)
                    if chunk:
                        yield chunk
                else:
                    yield live.event(topic, "{}")
        yield live.event("end", "{}")

    def live_log(self, folder: Path, instance: str, position: logs.Position) -> tuple[logs.Position, bytes]:
        """The log's lines after position as an event (b"" when there are none) and the position after them."""
        found = logs.live_since(folder, instance, position)
        if found is None:
            return position, b""
        lines, after, reset = found
        if not lines and not reset:
            return after, b""
        data = {"lines": [{"t": line.text, "l": line.level} for line in lines], "reset": reset}
        return after, live.event("log", json.dumps(data), event_id=str(after))

    def pack_download(self, name: str) -> Response:
        """A server's current modpack for anybody (/p/<id>.mrpack; who(): nobody), under its own
        name; 404 for anything else, 429 beyond PACK_PER_MINUTE a minute for a client."""
        match = PUBLIC_PACK.fullmatch(f"/p/{name}")
        if match is None:
            return plain(404, "not found\n")
        if not self.pack_limit.allow(client(), self.clock()):
            return plain(429, f"{self.words('too_many')}\n", **{"Retry-After": "60"})
        every = self.servers()
        server = every.get(match.group(1)) if every.fresh else None
        pack = None if server is None else self.public_pack(server)
        opened = (
            None
            if server is None or pack is None
            else packs.open_listed(paths_of(self.config, server.id).packs / pack.name)
        )
        if pack is None or opened is None:
            return plain(404, "not found\n")
        response = attachment(opened, pack.name, "application/x-modrinth-modpack+zip")
        response.headers["Cache-Control"] = f"public, max-age={PACK_SECONDS}"
        return response

    def signin(self) -> Response:
        """Sign in: behind the proxy's sign-in, so a member arrives here signed in; 303 to the
        servers (refused like every page for anyone else). With the portal's own sign-in, a person
        not signed in yet goes to the issuer (a new sign-in's state, nonce and PKCE verifier in its
        cookie)."""
        if self.client is not None and self.sessions is not None and not who().user:
            if self.party is not None and request.path == "/signin":
                return self.passkey_page(
                    "signin.html",
                    "sign-in",
                    "",
                    issuer=self.config.oidc_name,
                    mail_on=self.mailer is not None,
                    providers=self.provider_titles(),
                )
            login = oidc.new_login()
            try:
                address = self.client.authorize_url(login["state"], login["nonce"], login["verifier"])
            except oidc.SignInFailed as error:
                print(f"sign-in: {error}", file=sys.stderr, flush=True)
                return self.page_error(502, "signin_failed")
            response = see_other(address)
            set_cookie(response, oidc.LOGIN_COOKIE, self.sessions.dump_login(login), oidc.LOGIN_SECONDS)
            return response
        if not self.member():
            return self.page_error(403, "forbidden")
        return see_other("/servers")

    def callback(self) -> Response:
        """The issuer's answer to a sign-in (/auth/callback): its state that of the sign-in's cookie,
        the code exchanged and the ID token checked (oidc.Client.sign_in), then the session's
        cookie and 303 to the servers; a fixed error page for anything else (the reason on stderr)."""
        issuer, sessions = self.client, self.sessions
        if issuer is None or sessions is None:
            return self.page_error(404, "not_found")
        login = sessions.load_login(request.cookies.get(oidc.LOGIN_COOKIE, ""))
        state, code = request.args.get("state", ""), request.args.get("code", "")
        if login is None or not hmac.compare_digest(state.encode(), login["state"].encode()):
            print("sign-in: the answer is no sign-in's of this browser (state, cookie)", file=sys.stderr, flush=True)
            response = self.page_error(400, "signin_failed")
        elif request.args.get("error") or not code or len(code) > 2048:
            error = request.args.get("error", "")
            reason = error if re.fullmatch(r"[a-z_]{1,64}", error) else "no code"
            print(f"sign-in: the issuer answered {reason}", file=sys.stderr, flush=True)
            response = self.page_error(403, "signin_failed")
        else:
            try:
                person, id_token = issuer.sign_in(code, login["verifier"], login["nonce"])
            except oidc.SignInFailed as error:
                print(f"sign-in: {error}", file=sys.stderr, flush=True)
                response = self.page_error(502, "signin_failed")
            else:
                if self.config.local_accounts and person.user.startswith(store.LOCAL_PREFIX):
                    # A local account's name is the portal's alone: the issuer never gives one.
                    print("sign-in: the issuer's name has the local accounts' prefix", file=sys.stderr, flush=True)
                    response = self.page_error(403, "signin_failed")
                else:
                    response = see_other("/servers")
                    session = sessions.dump_session(person, id_token)
                    set_cookie(response, oidc.SESSION_COOKIE, session, sessions.seconds)
        response.delete_cookie(oidc.LOGIN_COOKIE, path="/", secure=True, httponly=True, samesite="Lax")
        return response

    def signout(self) -> Response:
        """Sign out of the portal's own sign-in (a POST of the header's form, its token the person's):
        the session's cookie gone, then the issuer's logout
        (its end_session_endpoint, back to the front page) when it has one, else the front page."""
        issuer, sessions = self.client, self.sessions
        if issuer is None or sessions is None:
            return self.page_error(404, "not_found")
        form = self.form()
        if isinstance(form, Response):
            return form
        token = form.get("token", "")
        if not (
            same_site(browser())
            and token_valid(self.config.secret, PURPOSE_SIGN_OUT, who().user or "", token, self.clock())
        ):
            return plain(403, "refused\n")
        loaded = sessions.load_session(request.cookies.get(oidc.SESSION_COOKIE, ""))
        back_to = f"{self.config.public_url}/"
        # A local account's sign-out ends at the portal: the issuer never signed it in.
        response = see_other(back_to if who().local else issuer.logout_url(loaded[1] if loaded else "", back_to))
        response.delete_cookie(oidc.SESSION_COOKIE, path="/", secure=True, httponly=True, samesite="Lax")
        return response

    # The roles granted in the portal (policy.py; view keeps them in PORTAL_DB).

    def candidates(self) -> list[str]:
        """Whom a role may be given: people.json's people (none without it) and the local accounts
        not disabled."""
        return sorted(self.people() or {}) + sorted(self.account_labels())

    def account_labels(self) -> dict[str, str]:
        """The local accounts not disabled, their names by their ids (none without local accounts)."""
        if self.database is None or not self.config.local_accounts:
            return {}
        return {found.id: found.name for found in self.database.accounts() if not found.disabled}

    def roles_context(self, here: Here) -> dict[str, Any]:
        """The access page's roles: the grants on the server (of its instance) with who gave them,
        whether the person may take each back, the roles they may give there and to whom, and the
        form's token ("" while nothing may be given or taken back); roles_on false without the
        database."""
        database, person, server = self.database, self.person(), here.server
        if database is None:
            return {"roles_on": False}
        shown = [
            (found, by, ui.time_tag(at), self.policy.may_grant(person, found.role, server))
            for found, by, at in database.grants()
            if (found.server, found.instance) == (server.id, server.instance)
        ]
        offered = [role for role in policy.SERVER_ROLES if self.policy.may_grant(person, role, server)]
        status = control.read_status(self.config.control_status_file, self.clock(), server.id, server.instance)
        owners = self.name_owners(here)
        suggested = [
            (name, owners[name.casefold()])
            for name in status.ops
            if name.casefold() in owners and not self.may_manage(here, owners[name.casefold()])
        ]
        return {
            "roles_on": True,
            "op_suggestions": suggested,
            "labels": self.account_labels(),
            "role_grants": shown,
            "role_offered": offered,
            "role_people": self.candidates(),
            "roles_token": self.token(here, PURPOSE_ROLES, bool(offered) or any(item[3] for item in shown)),
        }

    def name_owners(self, here: Here) -> dict[str, str]:
        """Whose each Minecraft name is (casefolded): the candidates' names by names_of (people.json's,
        else their profile's)."""
        found: dict[str, str] = {}
        for person in self.candidates():
            for name in self.names_of(person, here.people)[0]:
                found.setdefault(name.casefold(), person)
        return found

    def may_manage(self, here: Here, person: str) -> str:
        """Why the person cannot be made the server's manager by the request's person here ("" when
        they can): host_managed (the admins alone run it), no_roles (nothing is granted in the
        portal), not_allowed (the request's person may not), already (they manage it)."""
        server = here.server
        if server.host_managed:
            return "host_managed"
        if self.database is None:
            return "no_roles"
        if not self.policy.may_grant(self.person(), policy.MANAGER, server, person.startswith(store.LOCAL_PREFIX)):
            return "not_allowed"
        held = {
            (found.person, found.role)
            for found, _, _ in self.database.grants()
            if found.domain == policy.domain_of(server)
        }
        if (person, policy.MANAGER) in held or person in server.managers:
            return "already"
        return ""

    def operator_hints(self, here: Here, status: control.Status) -> dict[str, Any]:
        """The server page's operators' hints: for each Minecraft name online or an operator, whose
        it is (op_people) and, where that person may be made manager by the request's person, the
        combined form "Make operator and manager" (op_managers; its token roles_token), else why
        not (op_reasons)."""
        if "server.ops" not in here.can:
            return {"op_people": {}, "op_managers": frozenset(), "op_reasons": {}, "roles_token": ""}
        owners = self.name_owners(here)
        people = {name: owners[name.casefold()] for name in (*status.players, *status.ops) if name.casefold() in owners}
        reasons = {
            name: self.may_manage(here, people[name]) if name in people else "unknown" for name in status.players
        }
        offered = frozenset(name for name, reason in reasons.items() if not reason)
        return {
            "op_people": people,
            "op_managers": offered,
            "op_reasons": reasons,
            "roles_token": self.token(here, PURPOSE_ROLES, bool(offered)),
        }

    def roles_page(self) -> Response:
        """The roles given in the portal (the admins': roles.manage): the global ones, with their
        form, and every server's."""
        every = self.maintainers_page("roles.manage")
        if isinstance(every, Response):
            return every
        database, now = self.database, self.clock()
        grants = database.grants() if database is not None else []
        titles = {server.id: server.title for server in every.servers}
        return self.page(
            "roles.html",
            roles_on=database is not None,
            global_grants=[(found, by, ui.time_tag(at)) for found, by, at in grants if not found.server],
            server_grants=[
                (found, by, ui.time_tag(at), titles.get(found.server, found.server))
                for found, by, at in grants
                if found.server
            ],
            role_people=self.candidates(),
            global_roles=policy.GLOBAL_ROLES,
            token=(
                make_token(self.config.secret, PURPOSE_ROLES, who().user or "", now)
                if database is not None and not self.config.read_only
                else ""
            ),
            message=self.message(),
        )

    # pylint: disable-next=too-many-return-statements,too-many-branches  # one per check
    def post_role(self, action: str) -> Response:
        """A role given or taken back (view, PORTAL_DB): on a listed server of the form's instance
        (server, instance) or globally (server ""), a role the person may give there
        (policy.Policy.may_grant), to one of the candidates; from the page, with the person's token,
        while the portal may write."""
        database, user = self.database, who().user or ""
        if not self.member():
            return self.page_error(403, "forbidden")
        if not same_site(browser()):
            return plain(403, "refused\n")
        form = self.form()
        if isinstance(form, Response):
            return form
        server_id, role, person = form.get("server", ""), form.get("role", ""), form.get("person", "").strip()
        here = self.here(server_id) if server_id else None
        if server_id and here is None:
            return see_other("/servers?m=server_unknown")
        back_to = here.server.href("access") if here is not None and form.get("back") != "roles" else "/roles"
        if database is None:
            return see_other(f"{back_to}?m=roles_off")
        if self.config.read_only or (here is not None and not here.writable):
            return see_other(f"{back_to}?m=read_only")
        if here is not None and form.get("instance", "") != here.server.instance:
            return see_other(f"{back_to}?m=stale_instance")
        if not token_valid(self.config.secret, PURPOSE_ROLES, user, form.get("token", ""), self.clock()):
            return see_other(f"{back_to}?m=token")
        server = here.server if here is not None else None
        if not self.policy.may_grant(self.person(), role, server, person.startswith(store.LOCAL_PREFIX)):
            return see_other(f"{back_to}?m=role_refused")
        found = policy.Grant(person, role, server.id if server else "", server.instance if server else "")
        authority = None
        if server is not None and policy.ADMIN not in self.policy.roles_on(self.person(), server):
            # An owner's right, read again inside the change's transaction: a revocation meanwhile counts.
            # The database names a local account by its id alone (the snapshot adds the generation,
            # which view checked against the database for this session already).
            owner = policy.Grant(self.person().user, policy.OWNER, server.id, server.instance)
            authority = functools.partial(store.Store.holds, found=owner)
        try:
            if action == "grant":
                if person not in self.candidates():
                    return see_other(f"{back_to}?m=person_unknown")
                database.grant(found, user, self.clock(), authority)
            else:
                database.revoke(found, authority)
        except store.StoreRefused as refusal_key:
            return see_other(f"{back_to}?m={refusal_key}")
        if action == "grant" and role == policy.MANAGER and form.get("then") == "op" and here is not None:
            # "Make operator and manager": the same form goes on to the control mode's players form
            # (a 307 keeps its method and body; there it is checked again by its own token).
            return Response("", 307, {"Location": "/server/players"})
        return see_other(f"{back_to}?m=" + ("role_granted" if action == "grant" else "role_revoked"))

    # The local accounts (LOCAL_ACCOUNTS=1): their passkeys' sign-in and registration, and the
    # admins' page (view, PORTAL_DB).

    def passkey_page(self, template: str, kind: str, invite: str, **context: Any) -> Response:
        """A page with a passkey ceremony (the sign-in page, an invite's): a new challenge in the
        ceremony's cookie (its kind, an invite's hash), the passkey script."""
        party, sessions = self.party, self.sessions
        assert party is not None and sessions is not None
        challenge = secrets.token_urlsafe(32)
        response = self.page(
            template, challenge=challenge, rp_id=party.rp_id, passkey=True, message=self.message(), **context
        )
        ceremony = {"challenge": challenge, "kind": kind, "invite": invite}
        set_cookie(response, oidc.PASSKEY_COOKIE, sessions.dump_passkey(ceremony), oidc.PASSKEY_SECONDS)
        return response

    def ceremony(self, kind: str) -> dict[str, str] | None:
        """The ceremony of the request's cookie when it is of kind, of the last PASSKEY_SECONDS and
        not used yet (each challenge once: the cookie may come again, its challenge counts once)."""
        sessions = self.sessions
        assert sessions is not None
        found = sessions.load_passkey(request.cookies.get(oidc.PASSKEY_COOKIE, ""))
        if found is None or found["kind"] != kind:
            return None
        now, database = self.clock(), self.database
        assert database is not None
        if not database.consume(found["challenge"], now + oidc.PASSKEY_SECONDS, now):
            return None
        return found

    def locked(self, account_id: str) -> bool:
        """Whether the account's passkey sign-ins from this client are locked: LOCK_FAILURES failed
        within LOCK_SECONDS (per client: nobody else's failures lock a friend out)."""
        with self.passkey_lock:
            count, since = self.failures.get((account_id, client()), (0, 0.0))
            return count >= LOCK_FAILURES and self.clock() - since < LOCK_SECONDS

    def failed(self, account_id: str, reason: str) -> Response:
        """A failed passkey sign-in counted against its account and client (its reason on stderr);
        303 back, with the same answer as every other failure."""
        now, key = self.clock(), (account_id, client())
        with self.passkey_lock:
            if len(self.failures) > 10_000:
                self.failures = {k: v for k, v in self.failures.items() if now - v[1] < LOCK_SECONDS}
            count, since = self.failures.get(key, (0, now))
            if now - since >= LOCK_SECONDS:
                count, since = 0, now
            self.failures[key] = (count + 1, since)
        print(f"passkey sign-in refused: {reason}", file=sys.stderr, flush=True)
        return see_other("/signin?m=passkey_failed")

    def passkey_form(self, fields: tuple[str, ...]) -> tuple[dict[str, str], dict[str, bytes]] | Response:
        """A passkey form's fields and those of fields decoded (base64url; none when one is no
        base64url or empty), when it comes from the page and the client is within its limit; else
        the answer."""
        if not same_site(browser()):
            return plain(403, "refused\n")
        if not self.passkey_limit.allow(client(), self.clock()):
            return plain(429, f"{self.words('too_many')}\n", **{"Retry-After": "60"})
        form = self.form(PASSKEY_BODY_MAX)
        if isinstance(form, Response):
            return form
        try:
            decoded = {key: oidc.b64decode(form.get(key, "")) for key in fields}
        except oidc.SignInFailed:
            return form, {}
        return form, decoded if all(decoded.values()) else {}

    def post_signin_passkey(self) -> Response:  # pylint: disable=too-many-return-statements  # one per check
        """A local account's sign-in with its passkey (the sign-in page's script posts the
        assertion): the ceremony's challenge, the credential of an account not disabled nor
        locked, the user handle, the assertion (webauthn.Party.authenticate) and its counter
        recorded; then the session (the account's id and generation) and 303 to the servers."""
        party, sessions, database = self.party, self.sessions, self.database
        if party is None or sessions is None or database is None:
            return self.page_error(404, "not_found")
        checked = self.passkey_form(("credential", "client_data", "authenticator_data", "signature", "user_handle"))
        if isinstance(checked, Response):
            return checked
        fields = checked[1]
        ceremony = self.ceremony("sign-in")
        if ceremony is None:
            return see_other("/signin?m=passkey_expired")
        if not fields:
            print("passkey sign-in refused: the form is not whole", file=sys.stderr, flush=True)
            return see_other("/signin?m=passkey_failed")
        credential_id = oidc.b64encode(fields["credential"])
        found = database.credential_of(credential_id)
        if found is None or found[0].disabled:
            print("passkey sign-in refused: no account (enabled) has the credential", file=sys.stderr, flush=True)
            return see_other("/signin?m=passkey_failed")
        account, key, stored = found
        if self.locked(account.id):
            print("passkey sign-in refused: the account is locked a while for this client", file=sys.stderr, flush=True)
            return see_other("/signin?m=passkey_failed")
        if not hmac.compare_digest(fields["user_handle"], oidc.b64decode(account.handle)):
            return self.failed(account.id, "the user handle is another account's")
        try:
            count = party.authenticate(
                key,
                stored_count=stored,
                client_data=fields["client_data"],
                auth_data=fields["authenticator_data"],
                signature=fields["signature"],
                challenge=ceremony["challenge"],
            )
            account = database.signed_in(
                account.id, credential_id, count, self.clock(), generation=account.generation, key=key
            )
        except webauthn.PasskeyRefused as error:
            return self.failed(account.id, str(error))
        except store.StoreRefused as error:
            return self.failed(account.id, f"the account says {error}")
        response = see_other("/servers")
        set_cookie(
            response,
            oidc.SESSION_COOKIE,
            sessions.dump_local(account.id, account.generation, self.clock()),
            sessions.seconds,
        )
        response.delete_cookie(oidc.PASSKEY_COOKIE, path="/", secure=True, httponly=True, samesite="Lax")
        return response

    def invite_page(self) -> Response:
        """An invite's page (/invite?t=<token>, no sign-in): for an invite that holds, the passkey's
        registration (its name, the ceremony's challenge bound to the invite); else a fixed
        refusal. At most INVITE_PER_MINUTE a minute for a client."""
        database = self.database
        if self.party is None or database is None:
            return self.page_error(404, "not_found")
        if not self.invite_limit.allow(client(), self.clock()):
            return plain(429, f"{self.words('too_many')}\n", **{"Retry-After": "60"})
        token = request.args.get("t", "")
        found = database.invite_of(token, self.clock()) if INVITE_TOKEN.fullmatch(token) else None
        if found is None:
            return self.page_error(404, "invite_invalid")
        return self.passkey_page(
            "invite.html",
            "register",
            store.token_hash(token),
            token=token,
            friend=found.name,
            handle=found.handle,
            login=found.login,
            providers=self.provider_titles(),
            password_min=self.config.password_min,
            again=found.passkeys > 0 or found.password,
        )

    def post_invite(self) -> Response:  # pylint: disable=too-many-return-statements  # one per check
        """A passkey registered through an invite (the invite page's script posts it): the
        ceremony's challenge and invite (the form's token the same), the registration
        (webauthn.Party.register), the credential kept in place of the account's (store.register:
        the invite used up, the account's other sessions ended); then the session and 303 to the
        profile."""
        party, sessions, database = self.party, self.sessions, self.database
        if party is None or sessions is None or database is None:
            return self.page_error(404, "not_found")
        checked = self.passkey_form(("credential", "client_data", "attestation"))
        if isinstance(checked, Response):
            return checked
        token, fields = checked[0].get("t", ""), checked[1]
        if not INVITE_TOKEN.fullmatch(token):
            return self.page_error(404, "invite_invalid")
        # The token is checked: of its alphabet, it may stand in the address back.
        back_to = f"/invite?t={token}"
        ceremony = self.ceremony("register")
        if ceremony is None or not hmac.compare_digest(ceremony["invite"], store.token_hash(token)):
            return see_other(f"{back_to}&m=passkey_expired")
        if not fields:
            return see_other(f"{back_to}&m=passkey_failed")
        try:
            credential = party.register(fields["client_data"], fields["attestation"], ceremony["challenge"])
            if not hmac.compare_digest(credential.id, fields["credential"]):
                raise webauthn.PasskeyRefused("the credential's id is not the authenticator data's")
            account = database.register(
                ceremony["invite"],
                credential_id=oidc.b64encode(credential.id),
                key=credential.key,
                sign_count=credential.sign_count,
                now=self.clock(),
            )
        except webauthn.PasskeyRefused as error:
            print(f"passkey registration refused: {error}", file=sys.stderr, flush=True)
            return see_other(f"{back_to}&m=passkey_failed")
        except store.StoreRefused as refusal_key:
            print(f"passkey registration refused: {refusal_key}", file=sys.stderr, flush=True)
            if str(refusal_key) == "invite_invalid":
                return self.page_error(404, "invite_invalid")
            return see_other(f"{back_to}&m={refusal_key}")
        response = see_other("/profile?m=passkey_ready")
        set_cookie(
            response,
            oidc.SESSION_COOKIE,
            sessions.dump_local(account.id, account.generation, self.clock()),
            sessions.seconds,
        )
        response.delete_cookie(oidc.PASSKEY_COOKIE, path="/", secure=True, httponly=True, samesite="Lax")
        return response

    # A local account's password (with its optional TOTP) and its mailed links.

    def local_form(self) -> dict[str, str] | Response:
        """A sign-in method's form (no person yet): from the page, the client within its limit."""
        if self.party is None or self.database is None:
            return self.page_error(404, "not_found")
        if not same_site(browser()):
            return plain(403, "refused\n")
        if not self.passkey_limit.allow(client(), self.clock()):
            return plain(429, f"{self.words('too_many')}\n", **{"Retry-After": "60"})
        return self.form()

    def password_locked(self, account_id: str) -> bool:
        """Whether password sign-ins are locked for the account (PASSWORD_ACCOUNT_FAILURES from
        anywhere) or the client (PASSWORD_CLIENT_FAILURES) within LOCK_SECONDS."""
        now = self.clock()
        with self.passkey_lock:
            for key, most in (
                (f"a:{account_id}", PASSWORD_ACCOUNT_FAILURES),
                (f"c:{client()}", PASSWORD_CLIENT_FAILURES),
            ):
                count, since = self.password_failures.get(key, (0, 0.0))
                if count >= most and now - since < LOCK_SECONDS:
                    return True
        return False

    def attempt(self, account_id: str) -> bool:
        """A password (or code) attempt counted at once against the account and the client, under the
        lock (forgive takes it back after a right one); False when either is locked already."""
        if self.password_locked(account_id):
            return False
        self.count_failure(account_id)
        return True

    def forgive(self, account_id: str) -> None:
        """A right password's or code's attempt taken back."""
        with self.passkey_lock:
            for key in (f"a:{account_id}", f"c:{client()}"):
                count, since = self.password_failures.get(key, (0, 0.0))
                if count:
                    self.password_failures[key] = (count - 1, since)

    def password_failed(
        self, account_id: str, reason: str, location: str = "/signin?m=password_failed", counted: bool = False
    ) -> Response:
        """A failed password (or code) counted against the account and the client (unless attempt
        counted it already); the same answer for every failure (no account told apart from a wrong
        password): 303 to location."""
        if not counted:
            self.count_failure(account_id)
        print(f"password refused: {reason}", file=sys.stderr, flush=True)
        return see_other(location)

    def count_failure(self, account_id: str) -> None:
        """One failure more for the account and the client."""
        now = self.clock()
        with self.passkey_lock:
            if len(self.password_failures) > 10_000:
                self.password_failures = {k: v for k, v in self.password_failures.items() if now - v[1] < LOCK_SECONDS}
            for key in (f"a:{account_id}", f"c:{client()}"):
                count, since = self.password_failures.get(key, (0, now))
                if now - since >= LOCK_SECONDS:
                    count, since = 0, now
                self.password_failures[key] = (count + 1, since)

    def local_session(self, account: store.Account, location: str, renewed: bool = False) -> Response:
        """The local account's session (its id and generation) and 303 to location: a sign-in's
        (signed in now), or one made again after a change of the signed-in session (renewed: the
        sign-in's time kept, so no change makes a session fresh again)."""
        sessions = self.sessions
        assert sessions is not None
        response = see_other(location)
        signed_in = who().signed_in if renewed else self.clock()
        set_cookie(
            response,
            oidc.SESSION_COOKIE,
            sessions.dump_local(account.id, account.generation, signed_in),
            sessions.seconds,
        )
        response.delete_cookie(oidc.PASSKEY_COOKIE, path="/", secure=True, httponly=True, samesite="Lax")
        return response

    def post_signin_password(self) -> Response:  # pylint: disable=too-many-return-statements  # one per check
        """A local account's sign-in with its login name and password (argon2id; a check against a
        dummy hash without such an account, so it takes as long), then its TOTP code when it has
        one (a page asks for it: a ceremony cookie of five minutes holds the account and
        generation); the hash made again when its parameters changed. Locked per account and per
        client; the same answer for every failure."""
        form = self.local_form()
        if isinstance(form, Response):
            return form
        database, sessions = self.database, self.sessions
        assert database is not None and sessions is not None
        login, password = form.get("login", "").strip().lower(), form.get("password", "")
        found = database.password_of(login) if store.LOGIN.fullmatch(login) else None
        account_id = found[0].id if found else f"?{login}"[:80]
        # Counted before the check (and forgiven after a right one): attempts at once cannot pass the
        # lock together.
        if not self.attempt(account_id):
            return self.password_failed(account_id, "locked a while", counted=True)
        if not passwords.check(found[1] if found else "", password) or found is None or found[0].disabled:
            return self.password_failed(
                account_id, "no such login, a wrong password, or a disabled account", counted=True
            )
        self.forgive(account_id)
        account, stored, secret, _ = found
        if passwords.needs_rehash(stored):
            database.rehash(account.id, account.generation, passwords.make(password))
        if secret:
            challenge = secrets.token_urlsafe(32)
            response = self.page("signin_totp.html", message="")
            ceremony = {"challenge": challenge, "kind": "totp", "invite": f"{account.id}:{account.generation}"}
            set_cookie(response, oidc.PASSKEY_COOKIE, sessions.dump_passkey(ceremony), oidc.PASSKEY_SECONDS)
            return response
        try:
            account = database.password_signed_in(account.id, self.clock(), generation=account.generation)
        except store.StoreRefused:
            return self.password_failed(account.id, "changed meanwhile")
        return self.local_session(account, "/servers")

    def post_signin_totp(self) -> Response:
        """The TOTP code after a password (the ceremony cookie's account and generation; each code
        once, each ceremony once)."""
        form = self.local_form()
        if isinstance(form, Response):
            return form
        database = self.database
        assert database is not None
        ceremony = self.ceremony("totp")
        if ceremony is None:
            return see_other("/signin?m=passkey_expired")
        account_id, _, generation = ceremony["invite"].rpartition(":")
        if not self.attempt(account_id):
            return self.password_failed(account_id, "locked a while", counted=True)
        _, secret, last = database.secrets_of(account_id)
        step = totp.verify(secret, form.get("code", ""), self.clock(), last) if secret else 0
        if not step:
            return self.password_failed(account_id, "a wrong code", counted=True)
        self.forgive(account_id)
        try:
            account = database.password_signed_in(account_id, self.clock(), generation=int(generation), totp_step=step)
        except store.StoreRefused, ValueError:
            return self.password_failed(account_id, "changed meanwhile")
        return self.local_session(account, "/servers")

    def post_invite_password(self) -> Response:  # pylint: disable=too-many-return-statements  # one per check
        """A password set through an invite (instead of a passkey): the policy (passwords.problem)
        and its repetition, then the invite used up (store.register_password) and the session."""
        form = self.local_form()
        if isinstance(form, Response):
            return form
        database = self.database
        assert database is not None
        token = form.get("t", "")
        found = database.invite_of(token, self.clock()) if INVITE_TOKEN.fullmatch(token) else None
        if found is None:
            return self.page_error(404, "invite_invalid")
        back_to = f"/invite?t={token}"
        password = form.get("password", "")
        refused = passwords.problem(password, self.config.password_min, (found.login, found.name, self.config.title))
        if refused:
            return see_other(f"{back_to}&m={refused}")
        if not hmac.compare_digest(password.encode(), form.get("confirm", "").encode()):
            return see_other(f"{back_to}&m=password_mismatch")
        try:
            account = database.register_password(store.token_hash(token), passwords.make(password), self.clock())
        except store.StoreRefused:
            return self.page_error(404, "invite_invalid")
        return self.local_session(account, "/profile?m=password_ready")

    def post_signin_email(self) -> Response:
        """A sign-in link asked for (SMTP set): mailed to the address when an enabled account has
        it verified, the same answer either way (no address told apart); at most
        LINKS_PER_CLIENT_HOUR a client and LINKS_PER_ADDRESS_HOUR an address an hour."""
        form = self.local_form()
        if isinstance(form, Response):
            return form
        database, mail = self.database, self.mailer
        assert database is not None
        if mail is None:
            return self.page_error(404, "not_found")
        address, now = form.get("address", "").strip(), self.clock()
        if not self.link_client_limit.allow(client(), now) or not self.link_address_limit.allow(
            address.casefold(), now
        ):
            return see_other("/signin?m=email_sent")
        account = database.account_by_email(address)
        if account is not None:
            found = account

            def path() -> str:
                return f"/signin/link?t={database.new_link(found.id, 'signin', found.email, now, LINK_SECONDS)}"

            self.mail(account.email, "mail_signin_subject", "mail_signin_body", path)
        return see_other("/signin?m=email_sent")

    def mail(self, to: str, subject: str, body: str, path: str | Callable[[], str]) -> None:
        """A mail with a link of the portal (its failure on stderr: the page answers the same); path,
        or what makes it (a link's token written to the database), in the mail's thread too."""
        if self.mailer is None:
            return
        sender, title = self.mailer, str(self.words(subject, site=self.config.title))

        def send() -> None:
            try:
                link = f"{self.config.public_url}{path() if callable(path) else path}"
                sender.send(to, title, str(self.words(body, link=link)))
            except (mailer.MailFailed, sqlite3.Error, OSError) as error:
                print(f"mail not sent: {type(error).__name__}: {error}", file=sys.stderr, flush=True)
                self.mail_failed = (
                    self.clock(),
                    str(error) if isinstance(error, mailer.MailFailed) else type(error).__name__,
                )

        # Made and sent apart from the answer: it takes as long whether a mail goes out or not.
        threading.Thread(target=send, name="mail", daemon=True).start()

    def link(self, purpose: str) -> Response:
        """A mailed link's address: its page (GET), its use (POST)."""
        return self.post_link(purpose) if request.method == "POST" else self.link_page(purpose)

    def link_page(self, purpose: str) -> Response:
        """A mailed link's page (GET: a mail program's preview never uses it): for a link that holds,
        a button that uses it (a POST of the same token); else a fixed refusal."""
        database = self.database
        if self.party is None or database is None:
            return self.page_error(404, "not_found")
        if not self.invite_limit.allow(client(), self.clock()):
            return plain(429, f"{self.words('too_many')}\n", **{"Retry-After": "60"})
        token = request.args.get("t", "")
        found = database.link_of(token, purpose, self.clock()) if INVITE_TOKEN.fullmatch(token) else None
        if found is None:
            return self.page_error(404, "link_invalid")
        return self.page("link.html", token=token, purpose=purpose, friend=found.name)

    def post_link(self, purpose: str) -> Response:
        """A mailed link used (single use, in a transaction): a sign-in link signs its account in; a
        verification link verifies the account's address."""
        form = self.local_form()
        if isinstance(form, Response):
            return form
        database = self.database
        assert database is not None
        token = form.get("t", "")
        try:
            account = database.use_link(token, purpose, self.clock()) if INVITE_TOKEN.fullmatch(token) else None
        except store.StoreRefused as refusal_key:
            if str(refusal_key) == "email_taken":
                return see_other("/signin?m=email_taken")
            account = None
        if account is None:
            return self.page_error(404, "link_invalid")
        if purpose == "signin":
            return self.local_session(account, "/servers")
        return see_other("/profile?m=email_verified" if who().user == account.id else "/signin?m=email_verified")

    def methods_context(self) -> dict[str, Any]:
        """The profile's sign-in methods of a local account (its password, TOTP, mail address,
        passkeys) and their form's token; none for anyone else."""
        database, person = self.database, who()
        if not person.local or database is None:
            return {"methods": None}
        account = database.account(person.user or "")
        return {
            "methods": account,
            "providers": self.provider_titles(),
            "mail_on": self.mailer is not None,
            "password_min": self.config.password_min,
            "methods_token": make_token(self.config.secret, PURPOSE_METHODS, person.user or "", self.clock()),
        }

    # pylint: disable-next=too-many-return-statements,too-many-branches,too-many-locals  # one per check
    def post_methods(self, action: str) -> Response:
        """A local account's own sign-in methods (view, its profile's forms): its password set or
        changed (the current one first when it has one; the policy; its other sessions end), its
        TOTP added (the secret of the setup's cookie, its first code) or removed (its password
        first), its mail address set (a verification link mailed)."""
        database, sessions, person = self.database, self.sessions, who()
        if database is None or sessions is None or not person.local:
            return self.page_error(404, "not_found")
        if not same_site(browser()):
            return plain(403, "refused\n")
        form = self.form()
        if isinstance(form, Response):
            return form
        user, now = person.user or "", self.clock()
        if not token_valid(self.config.secret, PURPOSE_METHODS, user, form.get("token", ""), now):
            return see_other("/profile?m=token")
        account = database.account(user)
        if account is None:
            return self.page_error(403, "forbidden")
        if action == "resend":
            # The verification link again, to the address the account has (no change: the session
            # is enough), within the same limit as a change's.
            if account.email and not account.email_verified and self.link_client_limit.allow(f"user:{user}", now):
                self.verify_mail(user)
            return see_other("/profile?m=email_resent")
        stored, _, _ = database.secrets_of(user)
        if stored and form.get("current") is not None and self.password_locked(user):
            return see_other("/profile?m=password_wrong")
        current_ok = not stored or passwords.check(stored, form.get("current", ""))
        if stored and not current_ok and form.get("current") is not None:
            return self.password_failed(user, "a wrong current password", "/profile?m=password_wrong")
        if action == "password":
            if not current_ok:
                return see_other("/profile?m=password_wrong")
            # A first password needs a fresh sign-in (a passkey, a link, a provider): a session alone
            # (a cookie taken from the browser) never adds a lasting way in, nor opens the changes
            # that need the password.
            if not stored and not 0 <= now - person.signed_in <= FRESH_SECONDS:
                return see_other("/profile?m=sign_in_again")
            password = form.get("password", "")
            refused = passwords.problem(
                password, self.config.password_min, (account.login, account.name, self.config.title)
            )
            if refused:
                return see_other(f"/profile?m={refused}")
            if not hmac.compare_digest(password.encode(), form.get("confirm", "").encode()):
                return see_other("/profile?m=password_mismatch")
            account = database.change_password(user, person.generation, passwords.make(password))
            return self.local_session(account, "/profile?m=password_changed", renewed=True)
        # Every change but a first password needs the password now (a session alone is not enough to
        # add a factor, remove one, or move the sign-in links to another mailbox).
        if not stored or not current_ok or form.get("current") is None:
            return see_other("/profile?m=password_wrong")
        try:
            if action == "totp" and form.get("remove"):
                return self.local_session(
                    database.remove_totp(user, person.generation), "/profile?m=totp_removed", renewed=True
                )
            if action == "totp":
                setup = sessions.load_passkey(request.cookies.get(oidc.PASSKEY_COOKIE, ""))
                secret, _, bound = (setup or {}).get("invite", "").partition(":")
                if setup is None or setup["kind"] != "totp-setup" or bound != f"{user}:{person.generation}":
                    return see_other("/profile?m=passkey_expired")
                step = totp.verify(secret, form.get("code", ""), now, 0)
                if not step or not database.consume(f"totp:{setup['challenge']}", now + oidc.PASSKEY_SECONDS, now):
                    return see_other("/profile?m=totp_wrong")
                return self.local_session(
                    database.set_totp(user, person.generation, secret, step), "/profile?m=totp_added", renewed=True
                )
            database.set_email(user, form.get("address", ""))
        except store.StoreRefused as refusal_key:
            return see_other(f"/profile?m={refusal_key}")
        if not self.link_client_limit.allow(f"user:{user}", now):
            return see_other("/profile?m=email_check")
        self.verify_mail(user)
        return see_other("/profile?m=email_check")

    def verify_mail(self, account_id: str) -> None:
        """A verification link mailed to the account's address (when mail is set up)."""
        database = self.database
        found = None if database is None else database.account(account_id)
        if database is None or found is None or not found.email or self.mailer is None:
            return
        token = database.new_link(found.id, "verify", found.email, self.clock(), VERIFY_SECONDS)
        self.mail(found.email, "mail_verify_subject", "mail_verify_body", f"/email/verify?t={token}")

    def totp_setup(self) -> Response:
        """The page to add an authenticator app (a local account with a password): a new secret, as
        a key and an otpauth URI, held in the setup's cookie until its first code confirms it."""
        database, sessions, person = self.database, self.sessions, who()
        # A sign-in that cannot add one (a link or a bookmark) goes to the profile, as one that has one.
        if database is None or sessions is None or not person.local:
            return see_other("/profile")
        account = database.account(person.user or "")
        if account is None or not account.password or account.totp:
            return see_other("/profile")
        secret = totp.new_secret()
        response = self.page(
            "totp.html",
            secret=" ".join(secret[i : i + 4] for i in range(0, len(secret), 4)),
            uri=totp.uri(secret, self.config.title, account.login),
            token=make_token(self.config.secret, PURPOSE_METHODS, account.id, self.clock()),
        )
        bound = f"{secret}:{account.id}:{person.generation}"
        ceremony = {"challenge": secrets.token_urlsafe(16), "kind": "totp-setup", "invite": bound}
        set_cookie(response, oidc.PASSKEY_COOKIE, sessions.dump_passkey(ceremony), oidc.PASSKEY_SECONDS)
        return response

    # The OAuth2 providers (oauth2.py): a friend's linked account there, for invited friends alone.

    def provider_titles(self) -> list[tuple[str, str]]:
        """The configured providers' names and titles (the pages' buttons)."""
        return [(name, provider.preset.title) for name, provider in self.providers.items()]

    def oauth_start(self, name: str, purpose: str, target: str) -> Response:
        """To the provider's consent page: a new state and PKCE verifier, with the flow's purpose
        (signin, invite, link) and target (an invite's hash; an account's id and generation) in a
        signed cookie of ten minutes."""
        provider, sessions = self.providers[name], self.sessions
        assert sessions is not None
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        response = see_other(provider.authorize_url(state, verifier))
        flow = {"provider": name, "state": state, "verifier": verifier, "purpose": purpose, "target": target}
        set_cookie(response, OAUTH_COOKIE, sessions.dump_oauth(flow), oidc.LOGIN_SECONDS)
        return response

    def oauth_signin(self, name: str) -> Response:  # pylint: disable=too-many-return-statements  # one per check
        """A provider's sign-in begun: GET /auth/<name>/start for a friend whose account is linked
        there; POST with t=<invite token> (the invite page's form, same site alone: no other site
        links a visitor's provider account to an invite it holds) the link made while accepting the
        invite. At most OAUTH_PER_MINUTE a minute for a client."""
        database = self.database
        if name not in self.providers or database is None:
            return self.page_error(404, "not_found")
        if not self.oauth_limit.allow(client(), self.clock()):
            return plain(429, f"{self.words('too_many')}\n", **{"Retry-After": "60"})
        if request.method != "POST":
            return self.oauth_start(name, "signin", "")
        if not same_site(browser()):
            return plain(403, "refused\n")
        form = self.form()
        if isinstance(form, Response):
            return form
        token = form.get("t", "")
        found = database.invite_of(token, self.clock()) if INVITE_TOKEN.fullmatch(token) else None
        if found is None:
            return self.page_error(404, "invite_invalid")
        return self.oauth_start(name, "invite", store.token_hash(token))

    def oauth_link(self, name: str) -> Response:  # pylint: disable=too-many-return-statements  # one per check
        """A signed-in friend links their account at a provider (POST /auth/<name>/link, their
        profile's form and token): their password first, as for every change of the sign-in
        methods (a session alone links no stranger's account for good; an account without a
        password links through an invite); the flow bound to the session's account and
        generation."""
        database, person = self.database, who()
        if database is None or name not in self.providers or not person.local:
            return self.page_error(404, "not_found")
        if not same_site(browser()):
            return plain(403, "refused\n")
        form = self.form()
        if isinstance(form, Response):
            return form
        user = person.user or ""
        if not token_valid(self.config.secret, PURPOSE_METHODS, user, form.get("token", ""), self.clock()):
            return see_other("/profile?m=token")
        stored, _, _ = database.secrets_of(user)
        if not stored or self.password_locked(user):
            return see_other("/profile?m=password_wrong")
        if not passwords.check(stored, form.get("current", "")):
            return self.password_failed(user, "a wrong current password", "/profile?m=password_wrong")
        return self.oauth_start(name, "link", f"{user}:{person.generation}")

    def oauth_callback(self, name: str) -> Response:  # pylint: disable=too-many-return-statements  # one per check
        """The provider's answer (GET /auth/<name>/callback): the state that of this browser's flow
        (each state once), the code exchanged and the user id read (oauth2.Provider.identity, the
        token then forgotten); then by the flow's purpose a sign-in (an id linked to an account
        alone: no account is made), the invite's link (as a registration) or the signed-in
        friend's link. A fixed answer for anything else (the reason on stderr)."""
        provider, sessions, database = self.providers.get(name), self.sessions, self.database
        if provider is None or sessions is None or database is None:
            return self.page_error(404, "not_found")
        if not self.oauth_limit.allow(client(), self.clock()):
            return plain(429, f"{self.words('too_many')}\n", **{"Retry-After": "60"})
        flow = sessions.load_oauth(request.cookies.get(OAUTH_COOKIE, ""))
        state, code, now = request.args.get("state", ""), request.args.get("code", ""), self.clock()
        response = self.oauth_answer(name, provider, database, flow, state, code, now)
        response.delete_cookie(OAUTH_COOKIE, path="/", secure=True, httponly=True, samesite="Lax")
        return response

    # pylint: disable-next=too-many-arguments,too-many-positional-arguments,too-many-return-statements  # its parts
    def oauth_answer(
        self,
        name: str,
        provider: oauth2.Provider,
        database: store.Store,
        flow: dict[str, str] | None,
        state: str,
        code: str,
        now: float,
    ) -> Response:
        """oauth_callback's work, its answer (the caller removes the flow's cookie)."""
        if flow is None or flow["provider"] != name or not hmac.compare_digest(state.encode(), flow["state"].encode()):
            print(f"{name} sign-in: the answer is no flow of this browser (state, cookie)", file=sys.stderr, flush=True)
            return self.page_error(400, "signin_failed")
        if not database.consume(f"oauth:{state}", now + oidc.LOGIN_SECONDS, now):
            print(f"{name} sign-in: the state was used before", file=sys.stderr, flush=True)
            return self.page_error(400, "signin_failed")
        if request.args.get("error") or not code or len(code) > 2048:
            return see_other("/signin?m=provider_cancelled")
        try:
            subject = provider.identity(code, flow["verifier"])
        except oidc.SignInFailed as error:
            print(f"{name} sign-in: {error}", file=sys.stderr, flush=True)
            return self.page_error(502, "signin_failed")
        try:
            if flow["purpose"] == "invite":
                account = database.link_identity(name, subject, now, invite_hash=flow["target"])
                return self.local_session(account, "/profile?m=provider_linked")
            if flow["purpose"] == "link":
                account_id, _, generation = flow["target"].rpartition(":")
                if who().user != account_id or str(who().generation) != generation:
                    return see_other("/profile?m=passkey_expired")
                account = database.link_identity(name, subject, now, account=(account_id, int(generation)))
                return self.local_session(account, "/profile?m=provider_linked", renewed=True)
        except store.StoreRefused as refusal_key:
            if str(refusal_key) == "invite_invalid":
                return self.page_error(404, "invite_invalid")
            return see_other(f"/profile?m={refusal_key}" if flow["purpose"] == "link" else f"/signin?m={refusal_key}")
        account = database.identity_signed_in(name, subject, now)
        if account is None:
            print(f"{name} sign-in refused: the id is linked to no account", file=sys.stderr, flush=True)
            return see_other("/signin?m=provider_unknown")
        return self.local_session(account, "/servers")

    def oauth_unlink(self) -> Response:
        """A friend's link to a provider removed by themselves (their profile's form; their sessions
        end, this one is made again)."""
        database, person = self.database, who()
        if database is None or not person.local:
            return self.page_error(404, "not_found")
        if not same_site(browser()):
            return plain(403, "refused\n")
        form = self.form()
        if isinstance(form, Response):
            return form
        user = person.user or ""
        if not token_valid(self.config.secret, PURPOSE_METHODS, user, form.get("token", ""), self.clock()):
            return see_other("/profile?m=token")
        try:
            account = database.unlink_identity(user, provider_of(form), person.generation)
        except store.StoreRefused:
            return self.page_error(403, "forbidden")
        return self.local_session(account, "/profile?m=provider_unlinked", renewed=True)

    def accounts_page(self, link: str = "", made: str = "") -> Response:
        """The local accounts (the admins': accounts.manage): each with its name, id, who made it and
        when, its state, passkeys, invite and last sign-in, and the forms; link: an invite's link
        just made (shown once, for the account made)."""
        every = self.maintainers_page("accounts.manage")
        if isinstance(every, Response):
            return every
        database, now = self.database, self.clock()
        assert database is not None
        return self.page(
            "accounts.html",
            read_only=self.config.read_only,
            entries=database.accounts(),
            providers=dict(self.provider_titles()),
            now=now,
            link=link,
            made=made,
            invite_days=store.INVITE_DAYS,
            mail_failed=self.mail_failed,
            servers=[server for server in every.servers if server.active],
            token=(
                "" if self.config.read_only else make_token(self.config.secret, PURPOSE_ACCOUNTS, who().user or "", now)
            ),
            message=self.message(),
        )

    def post_accounts(self) -> Response:  # pylint: disable=too-many-return-statements  # one per check
        """An admin's change of the local accounts (view): a new account with its invite and the
        player's role on the servers chosen, a new invite (both shown once on the page that
        answers), the invite revoked, a new name, disabled, enabled, removed, its passkeys revoked;
        checked as the global forms (accounts.invite, accounts.manage; from the page, their token,
        the portal not read-only)."""
        every = self.maintainers_page("accounts.invite")
        if isinstance(every, Response):
            return every
        database, user = self.database, who().user or ""
        assert database is not None
        if not same_site(browser()):
            return plain(403, "refused\n")
        form = self.form()
        if isinstance(form, Response):
            return form
        if self.config.read_only:
            return see_other("/accounts?m=read_only")
        if not token_valid(self.config.secret, PURPOSE_ACCOUNTS, user, form.get("token", ""), self.clock()):
            return see_other("/accounts?m=token")
        action, account_id, now = form.get("action", ""), form.get("account", ""), self.clock()
        if action not in ACCOUNT_ACTIONS or (action != "create" and not store.ACCOUNT_ID.fullmatch(account_id)):
            return see_other("/accounts?m=account_unknown")
        if action not in ("create", "invite") and not self.allowed("accounts.manage"):
            return self.page_error(403, "maintainers_only")
        try:
            if action == "create":
                chosen = set(form_list("server"))
                players = [
                    (server.id, server.instance) for server in every.servers if server.active and server.id in chosen
                ]
                account_id, token = database.create_account(
                    form.get("name", ""), user, now, players, form.get("email", "").strip()
                )
                self.verify_mail(account_id)
            elif action == "invite":
                token = database.reinvite(account_id, user, now)
            else:
                {
                    "revoke_invite": lambda: database.revoke_invite(account_id),
                    "rename": lambda: database.rename(account_id, form.get("name", "")),
                    "disable": lambda: database.set_disabled(account_id, True),
                    "enable": lambda: database.set_disabled(account_id, False),
                    "remove": lambda: database.remove(account_id),
                    "revoke_passkeys": lambda: database.revoke_credentials(account_id),
                    "revoke_password": lambda: database.revoke_method(account_id, "password"),
                    "unlink_provider": lambda: database.unlink_identity(account_id, provider_of(form)),
                    "revoke_totp": lambda: database.revoke_method(account_id, "totp"),
                    "remove_email": lambda: database.revoke_method(account_id, "email"),
                }[action]()
                return see_other(f"/accounts?m=account_{action}")
        except store.StoreRefused as refusal_key:
            return see_other(f"/accounts?m={refusal_key}")
        return self.accounts_page(f"{self.config.public_url}/invite?t={token}", account_id)

    def servers_page(self) -> Response:
        """The servers: each with its title, address, state, owner and the person's role."""
        if not self.member():
            return self.page_error(403, "forbidden")
        every = self.servers()
        cards: list[ui.ServerCard] = []
        for server in every.servers:
            here = cast(Here, self.here(server.id, every))
            if "server.view" not in here.can:
                continue
            status = control.read_status(self.config.control_status_file, self.clock(), server.id, server.instance)
            cards.append(
                ui.ServerCard(
                    server,
                    status.state,
                    ui.role_key(here.role),
                    servers.owner_shown(server, here.people, self.config.admin_groups),
                    len(status.players),
                    status.max_players,
                    self.start_token(here, status),
                    self.conflict(here),
                    self.observed_software(server, status),
                )
            )
        read_only = self.config.read_only or not every.fresh
        maintainer = self.maintainer()
        now = self.clock()
        changes = every.requests[: control.SHOWN_MAX] if maintainer else ()
        ops = {card.server.id: self.server_op(every, card.server, now) for card in cards}
        request_ops = {item.id: self.request_op(item, now) for item in changes}
        watch = {f"server-{card.server.id}": f"{card.server.state}/{card.state}" for card in cards}
        watch |= {f"players-{card.server.id}": str(card.players) for card in cards}
        watch |= {f"request-{item.id}": item.state for item in changes}
        asked = request.args.get("r", "")
        if maintainer and servers.REQUEST_ID.fullmatch(asked) and f"request-{asked}" not in watch:
            # Not listed (not reported yet, or older than the list): its state alone, no bar.
            watch[f"lifecycle-{asked}"] = every.request_states().get(asked, "")
        outcome = self.outcome(every) if maintainer else None
        return self.page(
            "servers.html",
            cards=cards,
            ops=ops,
            request_ops=request_ops,
            **self.polling(watch, [*ops.values(), *request_ops.values()], waiting(outcome)),
            read_only=read_only,
            maintainer=maintainer,
            roles_link=self.allowed("roles.manage"),
            deleted=len(every.deleted),
            changes=changes,
            outcome=outcome,
            state_class=ui.server_state_class,
            request_class=ui.import_state_class,
            message=self.message(),
        )

    def switch(self) -> Response:
        """The header's server switcher (a GET form): 303 to the server's page."""
        server_id = request.args.get("id", "")
        return see_other(f"/s/{server_id}/" if servers.ID.fullmatch(server_id) else "/servers")

    def pack_page(self, server_id: str) -> Response:
        """A server's pack page for this person."""
        here = self.visit(server_id, "server.packs")
        if isinstance(here, Response):
            return here
        files = self.paths(here)
        server, now = here.server, self.clock()
        status = control.read_status(self.config.control_status_file, now, server.id, server.instance)
        current = packs.current_pack(files.packs)
        # The control status says an upload runs: CURRENT.txt's vanilla line is an old one, and
        # which upload runs is not known yet (no deletions meanwhile).
        if status.software == "modpack" and software.current_software(current).known:
            current = None
        content = ui.pack_page(
            self.words,
            here.server,
            packs.list_packs(files.packs),
            current,
            packs.failed_pack(files.applied),
            "server.packs.upload" in here.can and here.open,
            packs.vanilla_chosen(files.packs),
            packs.chosen_software(files.packs),
        )
        max_upload = ui.size(self.config.max_upload)
        unfinished = self.uploads_under_way(server, now, "packs")
        token = self.token(here, PURPOSE_PACKS, "server.packs.upload" in here.can)
        content = dataclasses.replace(content, software=self.observed_software(server, status))
        ended = self.ended_badly(server, status, now, packs_only=True)
        groups = (
            ui.software_groups(software_offers(self.servers()), status.world_version, content.software.loader)
            if token
            else []
        )
        return self.page(
            "pack.html",
            here=here,
            software_groups=groups,
            any_allowed=ui.any_allowed(groups),
            vanilla_set=packs.choice_in_force(files.packs),
            world_version=status.world_version,
            failures=ended,
            uploads=bool(token),
            unfinished=unfinished,
            **self.polling({op.key: "" for op in unfinished}, [op for op in unfinished if not op.paused]),
            page=content,
            token=token,
            upload_query=upload_query(here.server),
            max_upload=max_upload,
            modpack_fetch=self.servers().modpack_fetch,
            fetch=modpacks.pending(files.packs, server),
            fetched=modpacks.result(files.packs),
            message=self.message(),
        )

    def modpacks_page(self, server_id: str) -> Response:
        """Modrinth's Fabric modpacks for a server's maintainers (q, offset; the most downloaded
        without q), each with its page of versions to fetch; only while the host fetches them
        (servers-status modpack_fetch)."""
        here = self.visit(server_id, "server.packs.upload")
        if isinstance(here, Response):
            return here
        if not self.servers().modpack_fetch:
            return self.page_error(404, "not_found", here)
        now = self.clock()
        query = " ".join(request.args.get("q", "").split())[: mods.QUERY_MAX]
        offset_text = request.args.get("offset", "0")
        offset = int(offset_text) if re.fullmatch(r"[0-9]{1,4}", offset_text) else 0
        offset -= offset % mods.PAGE  # a page's start, as the pager counts them
        found, search_error = mods.SearchPage(), ""
        try:
            found = modpacks.Catalogue(self.modrinth).search_page(
                query, offset, lambda: self.search_limit.allow(here.user, now)
            )
        except mods.ModrinthLimited:
            search_error = "mods_search_limit"
        except mods.ModrinthFailed:
            search_error = "mods_search_failed"
        response = self.page(
            "modpacks.html",
            here=here,
            query=query,
            found=found,
            page_size=mods.PAGE,
            offset_max=mods.OFFSET_MAX,
            search_error=search_error,
            message=self.message(),
        )
        response.headers["Content-Security-Policy"] = MODS_CSP
        return response

    def modpack_page(self, server_id: str, project: str) -> Response:
        """A Fabric modpack's versions with a file the host may fetch (at most MAX_UPLOAD_MB), each
        offered signed to the server's maintainers."""
        here = self.visit(server_id, "server.packs.upload")
        if isinstance(here, Response):
            return here
        if not self.servers().modpack_fetch or not mods.PROJECT.fullmatch(project):
            return self.page_error(404, "not_found", here)
        catalogue = modpacks.Catalogue(self.modrinth)
        hit: mods.Hit | None = None
        versions: tuple[modpacks.PackVersion, ...] = ()
        failed = ""

        def allow() -> bool:
            return self.search_limit.allow(here.user, self.clock())

        try:
            hit = catalogue.project(project, allow)
            versions = catalogue.versions(project, self.config.max_upload, allow) if hit is not None else ()
        except mods.ModrinthLimited:
            failed = "mods_search_limit"
        except mods.ModrinthFailed:
            failed = "mods_search_failed"
        if hit is None and not failed:
            return self.page_error(404, "not_found", here)
        now = self.clock()
        offers = {}
        if hit is not None and here.open:
            for version in versions:
                offer = modpacks.offer_of_version(hit, version)
                offers[version.id] = offer | {"offer": modpacks.sign(self.config.secret, here.server, offer, now)}
        response = self.page(
            "modpack.html",
            here=here,
            hit=hit,
            versions=versions,
            offers=offers,
            size=ui.size,
            token=self.token(here, PURPOSE_PACKS, here.open),
            failed=failed,
            message=self.message(),
        )
        response.headers["Content-Security-Policy"] = MODS_CSP
        return response

    def join_page(self, server_id: str) -> Response:
        """A server's join page for this person: their requests, and the decisions for its
        managers and the maintainers."""
        here = self.visit(server_id, "server.join")
        if isinstance(here, Response):
            return here
        now = self.clock()
        states = self.states(here)
        manages = "server.signups" in here.can
        # The person's own requests watched (portal.js looks every minute): a decision shows.
        watch = {f"join-{here.server.id}": join_state(states, here.user)}
        return self.page(
            "join.html",
            here=here,
            **self.polling(watch, []),
            family=True,
            request_token=self.token(here, PURPOSE_REQUEST),
            decide_token=self.token(here, PURPOSE_DECIDE, manages),
            direct_id=secrets.token_hex(8),
            whitelist=self.whitelist_shown(here, states) if manages else None,
            mine=[s for s in ui.newest_first(states, "created") if s["requested_by"] == here.user],
            own_name=next(iter(self.names_of(here.user, here.people)[0]), ""),
            player_mods=self.player_mods(here),
            cards=ui.decision_cards(self.words, states, self.accounts(here), now) if manages else [],
            note_max=signup.NOTE_MAX,
            state_class=ui.state_class,
            state_text=ui.state_text,
            message=self.message(),
        )

    def whitelist_shown(self, here: Here, states: list[signup.Json]) -> list[tuple[str, bool]] | None:
        """The server's own whitelist as the host read it (None: not reported), each name with
        whether it came from elsewhere (no sign-up let it in, nor the deployment: the console, a
        file edited by hand)."""
        server = here.server
        status = control.read_status(self.config.control_status_file, self.clock(), server.id, server.instance)
        if status.whitelist is None:
            return None
        known = {name.casefold() for name in self.reserved(here)}
        known |= {str(state["name"]).casefold() for state in states if state["status"] == "approved"}
        return [(name, name.casefold() not in known) for name in status.whitelist]

    def import_page(self, server_id: str) -> Response:
        """A server's world import page, for the maintainers: the upload with what to bring, and
        every import with its state (the host's status file)."""
        here = self.visit(server_id, "server.import")
        if isinstance(here, Response):
            return here
        files = self.paths(here)
        listed = imports.list_imports(files.imports, files.import_status)
        ops = {item.id: self.import_op(item, self.clock(), here.server) for item in listed}
        unfinished = self.uploads_under_way(here.server, self.clock(), "import")
        token = self.token(here, PURPOSE_IMPORT)
        status = control.read_status(
            self.config.control_status_file, self.clock(), here.server.id, here.server.instance
        )
        return self.page(
            "import.html",
            world=status.world,
            world_token=self.token(here, PURPOSE_WORLD, status.world is not None and "server.worlds" in here.can),
            level_types=control.LEVEL_TYPES,
            reset_dimensions=control.RESET_DIMENSIONS,
            here=here,
            imports=listed,
            ops=ops,
            unfinished=unfinished,
            uploads=bool(token),
            # An unfinished upload's bar follows /progress while it uploads; once it ends the page loads again.
            **self.polling(
                {f"import-{item.id}": item.state for item in listed} | {op.key: "" for op in unfinished},
                [*ops.values(), *(op for op in unfinished if not op.paused)],
            ),
            token=token,
            cancel_token=self.token(here, PURPOSE_CANCEL),
            upload_query=upload_query(here.server),
            max_import=ui.size(self.config.max_import),
            parts=imports.PARTS,
            size=ui.size,
            state_class=ui.import_state_class,
            message=self.message(),
        )

    def server_page(self, server_id: str) -> Response:
        """A server's page: its state, who is online, its version and modpack, owner and
        managers for everyone, the start while it sleeps or is stopped for those who may; for its
        managers and the maintainers also the stop and restart, the recent requests, the players
        (operators, kick, ban, pardon) and the settings."""
        here = self.visit(server_id)
        if isinstance(here, Response):
            return here
        server = here.server
        status = control.read_status(self.config.control_status_file, self.clock(), server.id, server.instance)
        try:
            may_start = self.may_start(here)
        except Unreadable:
            may_start = False
        manages = bool(here.can & MANAGING)
        controls = manages and here.open
        op = self.server_op(here.all, server, self.clock(), status)
        sent = self.sent_op(server, status, self.clock(), op is not None)
        failures = self.ended_badly(server, status, self.clock())
        return self.page(
            "server.html",
            here=here,
            server=status,
            software=self.observed_software(server, status),
            resource_pack=self.resource_pack_offered(here, status),
            usage=self.usage_shown(here, status),
            op=op,
            sent=sent,
            failures=failures,
            **self.polling(server_watch(server, status, failures, here.all, self.clock()), [op, sent]),
            manages=manages,
            controls=controls,
            may_start=may_start,
            conflict=self.conflict(here),
            start_token=self.token(here, PURPOSE_START, may_start and status.startable),
            sleep=sleep_shown(here.all, server.id, status, self.clock()),
            awake_minutes=control.AWAKE_MINUTES,
            awake_token=self.token(
                here,
                PURPOSE_START,
                may_start and status.state == "online" and bool(status.sleeps_at) and not status.stale,
            ),
            woken=control.woken(status),
            server_token=self.token(here, PURPOSE_SERVER, "server.stop" in here.can),
            settings_token=self.token(here, PURPOSE_SETTINGS, "server.settings" in here.can),
            players_token=self.token(here, PURPOSE_PLAYERS, "server.players" in here.can),
            owner_powers=here.role in console.FULL_ROLES,
            **self.operator_hints(here, status),
            settings=control.SETTINGS,
            live_settings=control.LIVE_SETTINGS,
            shown=status.requests[: control.SHOWN_MAX],
            state_class=ui.server_state_class,
            request_class=ui.import_state_class,
            message=self.message(),
        )

    def options_page(self, server_id: str) -> Response:
        """A server's options page (server.settings): the settings of its server.properties
        beyond the server page's, as the server has them, and those asked for that apply at its
        next start."""
        here = self.visit(server_id, "server.settings")
        if isinstance(here, Response):
            return here
        server = here.server
        status = control.read_status(self.config.control_status_file, self.clock(), server.id, server.instance)
        command_blocks = here.role in console.FULL_ROLES
        return self.page(
            "options.html",
            here=here,
            server=status,
            # (the resource pack's address fields: on the resource pack's page)
            groups=[group for group in control.options_of(status, command_blocks) if group[0] != "resource_pack"],
            settings=control.SETTINGS,
            live_settings=control.LIVE_SETTINGS,
            rules=gamerules.rules_of(status.gamerules),
            command_blocks=command_blocks,
            motd_parts=control.motd_parts,
            motd_lines=control.motd_lines,
            motd_line=control.MOTD_LINE,
            motd_max=control.MOTD_MAX,
            settings_token=self.token(here, PURPOSE_SETTINGS),
            server_token=self.token(here, PURPOSE_SERVER, "server.restart" in here.can),
            sent=self.sent_op(server, status, self.clock(), False),
            icon_on=here.all.icon,
            icon_href=self.icon_version(here),
            icon_token=self.token(here, PURPOSE_ICON),
            icon_query=upload_query(server),
            icon_size=icons.ICON_SIZE,
            message=self.message(),
        )

    # Long operations under way (progress.py): what the pages show and /progress reports.

    def server_op(
        self, every: servers.Servers, server: servers.Server, now: float, status: control.Status | None = None
    ) -> ui.Op | None:
        """A server's operation under way, None when there is none: being made or deleted (the
        lifecycle request's progress), starting or being changed (the control status's progress),
        or a control request the host has not finished."""
        key = f"server-{server.id}"
        if server.state in ("creating", "deleting"):
            running = next(
                (item for item in every.requests if item.server == server.id and item.state == "running"), None
            )
            reported = running.progress if running else None
            return ui.make_op(self.words, key, reported, server.state, now, server.title, server.href())
        if status is None:
            status = control.read_status(self.config.control_status_file, now, server.id, server.instance)
        if status.state in ("starting", "busy"):
            return ui.make_op(self.words, key, status.progress, status.state, now, server.title, server.href())
        states = {item.state for item in status.requests}
        if states & {"queued", "running"}:
            fallback = "running" if "running" in states else "waiting"
            return ui.make_op(self.words, key, None, fallback, now, server.title, server.href())
        return None

    def sent_op(self, server: servers.Server, status: control.Status, now: float, behind: bool) -> ui.Op | None:
        """The control request the page's form just left (?c=, its id) while the host does not
        list it yet: sent, waiting for the host's job to take it (after the job under way when
        behind), with since when once that is longer ago than SENT_LATE (the job may be busy
        elsewhere); None once the host lists it, without one, or for one older than SENT_SHOWN
        (an old link). Its key (sent-<id>) is no watched one: /progress never reports it, the
        request's state in the host's list (requests-<id>) ends it."""
        asked = request.args.get("c", "")
        made = control.request_time(asked)
        if not made or not 0 <= now - made <= SENT_SHOWN or any(item.id == asked for item in status.requests):
            return None
        stage = self.words.plain("op_sent_behind" if behind else "op_sent")
        late = now - made > SENT_LATE
        detail = self.words.plain("op_sent_late", time=ui.when(made)) if late else ""
        # Made again when it becomes late, and once it is too old to show (portal.js).
        refresh = int((made + (SENT_SHOWN if late else SENT_LATE)) - now) + 1
        return ui.Op(
            f"sent-{asked}", stage, detail=detail, label=server.title, href=server.href(), stale=late, refresh=refresh
        )

    def ended_badly(  # pylint: disable=too-many-locals  # a result and a marker, each with its parts
        self,
        server: servers.Server,
        status: control.Status,
        now: float,
        packs_only: bool = False,
        excerpts: bool = True,
    ) -> list[ui.Op]:
        """What ended badly on a server, for those who see it, until dismissed (portal.js) or a
        day after it ended: the host's result of its last job when it failed (server.view), and the
        pack job's marker of a modpack the server did not become ready with (server.packs; shown
        while the host keeps it, also from a host that writes no result). packs_only: the modpack
        page's, a modpack switch's result and the marker alone. excerpts: the host's log lines
        around a failure for those who may read the log (a page's; /progress shows none)."""
        found: list[ui.Op] = []
        result = status.result
        shown = result is not None and result.state == "failed" and (result.kind == "pack" or not packs_only)
        if (
            result is not None
            and shown
            and self.allowed("server.view", server)
            and now - progress.stamp_time(result.finished_at) < progress.RESULT_SHOWN
        ):
            key = f"failed-{server.id}-{result.finished_at.translate(str.maketrans('', '', '-:'))}"
            text = ui.failure_text(self.words, result)
            reads_log = excerpts and self.allowed("server.log", server)
            excerpt = (
                logs.read_failure(paths_of(self.config, server.id).logs, result.finished_at) if reads_log else None
            )
            found.append(
                ui.Op(
                    key,
                    text,
                    detail=ui.when(result.finished_at),
                    label=server.title,
                    href=server.href(),
                    failed=True,
                    advice=ui.failure_advice(self.words, result),
                    excerpt=excerpt,
                )
            )
        applied = paths_of(self.config, server.id).applied
        marker = packs.failed_pack(applied) if self.allowed("server.packs", server) else ""
        # The marker says the same as a result of a failed modpack switch: one of them is enough.
        if marker and not (found and result is not None and result.kind == "pack"):
            digest = hashlib.sha256(marker.encode()).hexdigest()[:12]
            text = self.words.plain("pack_failed_marker", name=marker)
            found.append(
                ui.Op(
                    f"failed-{server.id}-pack-{digest}",
                    text,
                    label=server.title,
                    href=server.href("packs"),
                    failed=True,
                    advice=self.words.plain("result_what_now"),
                )
            )
        return found

    def uploads_under_way(self, server: servers.Server, now: float, only: str = "") -> list[ui.Op]:
        """The resumable uploads not finished in the server's packs and imports folders (only: one
        page's, packs or import), for whoever may upload there (resumable.py: their partial files,
        nobody's name): uploading while one was written within resumable.ACTIVE_SECONDS, else
        paused until the file is chosen again."""
        files = paths_of(self.config, server.id)
        found: list[ui.Op] = []
        for page, folder in (("packs", files.packs), ("import", files.imports)):
            if only not in ("", page) or not self.allowed(UPLOAD_PERMISSIONS[page], server):
                continue
            for item in resumable.list_partials(folder):
                paused = now - item.mtime > resumable.ACTIVE_SECONDS
                found.append(
                    ui.Op(
                        f"upload-{item.id}",
                        self.words.plain("running_paused" if paused else "running_uploading"),
                        item.percent,
                        label=self.words.plain(f"running_upload_{page}", server=server.title),
                        href=server.href(page),
                        paused=paused,
                    )
                )
        return found

    def import_op(self, item: imports.Import, now: float, server: servers.Server) -> ui.Op | None:
        """An import's operation under way (waiting or running), None for a finished one."""
        if item.state not in ("queued", "running"):
            return None
        fallback = "running" if item.state == "running" else "waiting"
        label = self.words.plain("running_import", server=server.title)
        return ui.make_op(self.words, f"import-{item.id}", item.progress, fallback, now, label, server.href("import"))

    def request_op(self, item: servers.Lifecycle, now: float) -> ui.Op | None:
        """A lifecycle request's operation under way (waiting or running), None for a finished one."""
        if item.state not in ("queued", "running"):
            return None
        fallback = "running" if item.state == "running" else "waiting"
        label = self.words.plain("running_request", server=item.server)
        return ui.make_op(self.words, f"request-{item.id}", item.progress, fallback, now, label, "/servers")

    def polling(self, watch: dict[str, str], shown: list[ui.Op | None], unanswered: bool = False) -> dict[str, Any]:
        """A page's refresh (base.html, portal.js): the keys of what it shows with their states as
        shown (watch; /progress's states), polled while it shows an operation under way or a
        request the host has not answered (unanswered) (busy: also refreshed without script) or, for
        a short while (portal.js), after a form's answer says something was just asked for (a
        done message, or ?r= a lifecycle request's id), so an operation that ends before the
        first poll still shows its outcome. portal.js then asks less often, and a page that
        watches something but does not poll looks again every minute."""
        busy = unanswered or any(op is not None for op in shown)
        asked = self.message() in ui.DONE or bool(request.args.get("r"))
        return {"poll": bool(watch) and (busy or asked), "busy": busy, "watch": watch}

    def operations(self) -> tuple[list[ui.Op], dict[str, str]]:
        """Every operation under way the person may see: the servers' (being made, deleted,
        started, changed, a control request such as a backup or a restore not finished), the
        imports of the servers whose import page they may see, for the maintainers also every
        lifecycle request not finished; and the state of each of them (a server's registry and
        game state, an import's and a request's state). Nobody's name. The control status is read
        once for all servers."""
        now = self.clock()
        every = self.servers()
        control_file = self.config.control_status_file
        sections = control.read_servers_section(control_file)
        found: list[ui.Op | None] = []
        states: dict[str, str] = {}
        for server in every.servers:
            if not self.allowed("server.view", server):
                continue
            status = control.read_status(control_file, now, server.id, server.instance, sections)
            found.append(self.server_op(every, server, now, status))
            failures = self.ended_badly(server, status, now, excerpts=False)
            found.extend(failures)
            states |= server_watch(server, status, failures, every, now)
            states |= self.backups_state(server)
            found.extend(self.uploads_under_way(server, now))
            states |= self.join_watch(server)
            if self.allowed("server.import", server):
                files = paths_of(self.config, server.id)
                try:
                    listed = imports.list_imports(files.imports, files.import_status)
                except Unreadable:
                    listed = []
                for item in listed:
                    found.append(self.import_op(item, now, server))
                    states[f"import-{item.id}"] = item.state
        maintainer = self.maintainer()
        if maintainer:
            found.extend(self.request_op(item, now) for item in every.requests)
            states |= {f"request-{item.id}": item.state for item in every.requests}
        # The lifecycle requests' states alone (no bar): the access pages of whoever sees them and
        # the deleted servers' page watch them.
        access = {server.id for server in every.servers if self.allowed("server.access", server)}
        states |= {f"lifecycle-{item.id}": item.state for item in every.requests if maintainer or item.server in access}
        return [op for op in found if op is not None], states

    def join_watch(self, server: servers.Server) -> dict[str, str]:
        """The person's own sign-up requests of a server as a watched state (join-<id>), for
        whoever may ask to join it; {} for others, or while the files cannot be read."""
        if not self.allowed("server.join", server):
            return {}
        files = paths_of(self.config, server.id)
        try:
            listed = signup.request_states(signup.read_requests(files.requests), signup.read_decisions(files.decisions))
        except Unreadable:
            return {}
        return {f"join-{server.id}": join_state(listed, who().user or "")}

    def backups_state(self, server: servers.Server) -> dict[str, str]:
        """How many backups of a server the person sees, as a watched state (backups-<id>), for
        whoever may see them; {} for others, or while the folder cannot be read (a page compares
        only the states reported)."""
        if not self.allowed("server.backups", server):
            return {}
        try:
            listed = control.list_backups(paths_of(self.config, server.id).backups)
        except Unreadable:
            return {}
        final = self.allowed("server.backups.final", server)
        return {f"backups-{server.id}": str(sum(final or item.reason != "final" for item in listed))}

    def progress(self) -> Response:
        """Every operation under way the person may see (operations), as JSON for portal.js: the
        texts already made, whose each is and the page that shows it (ops); and the state of each
        of them (states), so a page reloads when one changes; nobody's name."""
        if not self.member():
            return plain(403, "forbidden\n")
        found, states = self.operations()
        ops = {op.key: op.as_json() for op in found}
        body = json.dumps({"ops": ops, "states": states}, separators=(",", ":"))
        return Response(body, 200, content_type="application/json")

    def script(self, body: bytes) -> Response:
        """The pages' script (portal.js), for the signed-in alone like every page that loads it."""
        if not self.member():
            return plain(403, "forbidden\n")
        return Response(body, 200, STYLE_HEADERS, content_type="text/javascript")

    # A server's extra mods (mods.py).

    def mods_target(self, here: Here) -> servers.ModTarget | None:
        """What the server's extra mods must fit, None while it has no mod browser (no MODS_DIR,
        or the host reports no target for it)."""
        return here.server.mods if self.config.mods_dir is not None else None

    def player_mods(self, here: Here) -> list[mods.Mod]:
        """The server's extra mods the players need too (or may add), [] without a mod browser."""
        if self.mods_target(here) is None:
            return []
        listed = mods.read_mods(self.config.mods_dir, here.server).mods
        return [mod for mod in listed if mod.client in ("required", "optional")]

    def offer_fields(self, here: Here, target: servers.ModTarget, offer: dict[str, str]) -> dict[str, str]:
        """An offer's hidden fields with its signature (mods.sign_offer)."""
        return offer | {"offer": mods.sign_offer(self.config.secret, here.server, target, offer, self.clock())}

    def mod_kind(self, target: servers.ModTarget, listed: mods.Mod | None = None) -> str:
        """The kind of content a mods page is about: a listed entry's own, else the one asked for
        (kind=) when the target takes it, else the target's first."""
        if listed is not None:
            return listed.kind
        asked = request.args.get("kind", "")
        return asked if asked in target.kinds else target.kinds[0]

    def mod_updates(self, here: Here, listed: mods.ModList, target: servers.ModTarget) -> dict[str, mods.Version]:
        """The newer versions of the pinned entries of a kind the target takes (a release when
        there is one, else the newest of any type, listed before the pin), by project: those
        Modrinth's kept answers know, and at most mods.UPDATES_MAX asked a page, each counted
        against the person's searches (none after Modrinth or that limit says no)."""
        found: dict[str, mods.Version] = {}
        asked = [0]

        def allow() -> bool:
            # Counted only for a call Modrinth is asked (a kept answer costs nothing).
            asked[0] += 1
            return asked[0] <= mods.UPDATES_MAX and self.search_limit.allow(here.user, self.clock())

        for mod in listed.mods:
            if not mod.version or mod.outdated(target) or mod.kind not in target.kinds:
                continue
            try:
                versions = self.modrinth.versions(mod.project, target, allow, mod.kind)
            except mods.ModrinthFailed:
                break
            ids = [version.id for version in versions]
            newest = mods.newest(versions)
            if newest is not None and mod.version in ids and ids.index(newest.id) < ids.index(mod.version):
                found[mod.project] = newest
        return found

    def mods_page(self, server_id: str) -> Response:  # pylint: disable=too-many-locals  # the page's parts
        """A server's extra mods: the list for those who see its modpacks (server.packs); for its
        managers and the maintainers also a newer version of each pinned one, and the search at
        Modrinth (kind: mods, data packs or plugins as the host takes them; q, offset; the most
        downloaded without q), each found one's page (its dependencies, then add or pin)."""
        here = self.visit(server_id, "server.packs")
        if isinstance(here, Response):
            return here
        target = self.mods_target(here)
        if target is None:
            return self.page_error(404, "not_found", here)
        now = self.clock()
        listed = mods.read_mods(self.config.mods_dir, here.server)
        status = control.read_status(self.config.control_status_file, now, here.server.id, here.server.instance)
        may_change = "server.mods" in here.can and here.open
        query = " ".join(request.args.get("q", "").split())[: mods.QUERY_MAX]
        offset_text = request.args.get("offset", "0")
        offset = int(offset_text) if re.fullmatch(r"[0-9]{1,4}", offset_text) else 0
        offset -= offset % mods.PAGE  # a page's start, as the pager counts them
        kind = self.mod_kind(target)
        found, search_error = mods.SearchPage(), ""
        # The most downloaded (no q) not kept yet: the page at once, its results after it
        # (portal.js asks for them, results=1; without script a link, wait=1). A search asked for
        # (q) answers with its results: the form said it was searching.
        fragment = request.args.get("results") == "1"
        later = may_change and not (query or fragment or request.args.get("wait") == "1")
        later = later and not self.modrinth.search_kept(query, target, offset, kind)
        if may_change and not later:
            try:
                found = self.modrinth.search(
                    query, target, offset, lambda: self.search_limit.allow(here.user, now), kind
                )
            except mods.ModrinthLimited:
                search_error = "mods_search_limit"
            except mods.ModrinthFailed:
                search_error = "mods_search_failed"
        results: dict[str, Any] = {
            "here": here,
            "listed": listed,
            "token": self.token(here, PURPOSE_MODS, may_change),
            "query": query,
            "kind": kind,
            "found": found,
            "page_size": mods.PAGE,
            "offset_max": mods.OFFSET_MAX,
            "search_error": search_error,
        }
        if fragment:
            if not may_change:
                return self.page_error(403, only_for("server.mods"), here)
            # The results alone, for portal.js to put in place (no page around them).
            html = render_template("mods_results.html", t=self.words, **results)
            response = Response(html, 200, {"X-Portal-Fragment": "mods"}, content_type="text/html; charset=utf-8")
            response.headers["Content-Security-Policy"] = MODS_CSP
            return response
        address = f"{here.server.href('mods')}?{urllib.parse.urlencode({'offset': offset, 'kind': kind})}"
        response = self.page(
            "mods.html",
            later=later,
            results_href=f"{address}&results=1",
            wait_href=f"{address}&wait=1",
            target=target,
            may_change=may_change,
            waiting=bool(listed.updated) and status.mods_applied != listed.updated,
            state=status.state,
            restart_token=self.token(here, PURPOSE_SERVER, "server.restart" in here.can),
            reported=bool(status.mods_applied),
            failed=[mod for mod in listed.mods if mod.project in status.mods_failed],
            updates=self.mod_updates(here, listed, target) if may_change else {},
            **results,
            message=self.message(),
        )
        response.headers["Content-Security-Policy"] = MODS_CSP
        return response

    def mod_page(self, server_id: str, project: str) -> Response:  # pylint: disable=too-many-locals  # its parts
        """A mod's versions that fit the server (its managers and the maintainers) and what the
        newest of them depends on (required ones come with it, optional ones may be added,
        incompatible ones marked when listed): pin one, or the newest that fits, when it is on
        the list; else add it with one of them (a data pack or plugin by kind=)."""
        here = self.visit(server_id, "server.mods")
        if isinstance(here, Response):
            return here
        target = self.mods_target(here)
        if target is None or not mods.PROJECT.fullmatch(project):
            return self.page_error(404, "not_found", here)
        listed = mods.read_mods(self.config.mods_dir, here.server)
        kind = self.mod_kind(target, listed.get(project))
        hit: mods.Hit | None = None
        versions: tuple[mods.Version, ...] = ()
        dependencies: list[mods.Dependency] = []
        limited = failed = False

        def allow() -> bool:
            # Counted only for a call Modrinth is asked (a kept answer costs nothing).
            return self.search_limit.allow(here.user, self.clock())

        try:
            hit = self.modrinth.project(project, allow)
            versions = self.modrinth.versions(project, target, allow, kind) if hit is not None else ()
        except mods.ModrinthLimited:
            limited = failed = True
        except mods.ModrinthFailed:
            failed = True
        if hit is None and not failed:
            return self.page_error(404, "not_found", here)
        # The Modrinth projects of the modpack the server runs (its upload's index).
        pack_dir = paths_of(self.config, here.server.id).packs
        in_pack = software.upload_index(pack_dir, packs.current_pack(pack_dir)).projects
        if versions:
            dependencies = self.mod_dependencies(versions[0], listed, allow, in_pack)
        # A kind the host no longer takes: removal alone (on the mods page).
        may_change = here.open and kind in target.kinds
        offers: dict[str, dict[str, str]] = {}
        # Only a mod with a version that fits: the newest of those, or one of them.
        if hit is not None and may_change and versions:
            offers[""] = self.offer_fields(here, target, hit.offer(kind=kind))
            for version in versions:
                offers[version.id] = self.offer_fields(here, target, hit.offer(version.id, version.number, kind))
        response = self.page(
            "mod.html",
            here=here,
            target=target,
            hit=hit,
            mod=listed.get(project),
            in_pack=project in in_pack,
            kind=kind,
            versions=versions,
            dependencies=dependencies,
            offers=offers,
            token=self.token(here, PURPOSE_MODS, may_change),
            failed="mods_search_limit" if limited else ("mods_search_failed" if failed else ""),
            message=self.message(),
        )
        response.headers["Content-Security-Policy"] = MODS_CSP
        return response

    def mod_dependencies(
        self, version: mods.Version, listed: mods.ModList, allow: Callable[[], bool], in_pack: frozenset[str]
    ) -> list[mods.Dependency]:
        """What a version depends on (embedded ones left out: they come inside it), with the
        titles Modrinth gives (one call), whether each is on the list and whether it comes with
        the modpack (in_pack: the modpack's projects)."""
        wanted = [(project, how) for project, how in version.dependencies if how != "embedded"]
        try:
            names = self.modrinth.names(tuple(project for project, _ in wanted), allow) if wanted else {}
        except mods.ModrinthFailed:
            # Without their titles: the ids alone (the versions still shown, added, pinned).
            names = {}
        found: list[mods.Dependency] = []
        for project, how in wanted:
            slug, title = names.get(project, ("", ""))
            found.append(
                mods.Dependency(project, how, title, slug, listed.get(project) is not None, project in in_pack)
            )
        return found

    def post_mods(self) -> Response:
        """A change of a server's extra mods by its manager or a maintainer (control): add a mod
        view offered, remove one, or pin one to an offered version; the offer's signature
        checked (view saw it fit the server), the list changed under its lock."""
        if request.args.get("page") == "resourcepack":
            return self.post_resource_pack()
        checked = self.checked_form(PURPOSE_MODS, "mods", "server.mods")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        target = self.mods_target(here)
        if target is None:
            return back(here, "", "mods_off")
        action, now = form.get("action", ""), self.clock()
        try:
            if action == "remove":
                project = form.get("project", "")
                if not mods.PROJECT.fullmatch(project):
                    raise mods.ModsRefused("mod_invalid")
                offer = {"project": project}
            else:
                offer = mods.offer_of(form)
                if not mods.offer_valid(self.config.secret, here.server, target, offer, form.get("offer", ""), now):
                    raise mods.ModsRefused("mod_stale")
            assert self.config.mods_dir is not None  # mods_target: set
            key = mods.change(
                self.config.mods_dir, here.server, target, user=here.user, action=action, offer=offer, now=now
            )
        except mods.ModsRefused as refusal_key:
            return back(here, "mods", str(refusal_key))
        return back(here, "mods", key)

    # A server's resource pack from Modrinth (resourcepacks.py), on its own page beside the
    # address fields of server.properties (control.OPTION_GROUPS' resource_pack).

    def pack_minecraft(self, here: Here, status: control.Status) -> str:
        """The Minecraft version the server's resource pack must be for: its mod target's, else
        the one it runs ("" not known: nothing can be chosen)."""
        return here.server.mods.minecraft if here.server.mods is not None else status.version

    def resource_packs_on(self, here: Here) -> bool:
        """Whether a resource pack may be chosen from Modrinth for the server: the host applies
        one (servers-status resource_packs) and the deployment keeps the choice (MODS_DIR)."""
        return self.config.mods_dir is not None and here.all.resource_packs

    def resource_pack_offered(self, here: Here, status: control.Status) -> resourcepacks.Offered | None:
        """What the server offers players as its resource pack (the server page tells everyone),
        None for none or not known."""
        choice = resourcepacks.read_choice(self.config.mods_dir, here.server) if self.resource_packs_on(here) else None
        return resourcepacks.offered(choice or resourcepacks.Choice(), status)

    def resourcepack_page(self, server_id: str) -> Response:  # pylint: disable=too-many-locals  # its parts
        """A server's resource pack (server.settings: its managers and the maintainers): what the
        server offers players now (its server.properties), the pack chosen from Modrinth with the
        host's word on it, whether players must accept it and their prompt; the search at Modrinth
        (server.mods; q, offset); the address fields of server.properties."""
        here = self.visit(server_id, "server.settings")
        if isinstance(here, Response):
            return here
        now, server = self.clock(), here.server
        status = control.read_status(self.config.control_status_file, now, server.id, server.instance)
        minecraft = self.pack_minecraft(here, status)
        on = self.resource_packs_on(here)
        choice = resourcepacks.read_choice(self.config.mods_dir, server) if on else resourcepacks.Choice()
        may_choose = on and bool(minecraft) and "server.mods" in here.can and here.open
        query = " ".join(request.args.get("q", "").split())[: mods.QUERY_MAX]
        offset_text = request.args.get("offset", "0")
        offset = int(offset_text) if re.fullmatch(r"[0-9]{1,4}", offset_text) else 0
        offset -= offset % mods.PAGE
        found, search_error = resourcepacks.SearchPage(), ""
        if may_choose:
            try:
                found = resourcepacks.search(
                    self.modrinth, query, minecraft, offset, lambda: self.search_limit.allow(here.user, now)
                )
            except mods.ModrinthLimited:
                search_error = "mods_search_limit"
            except mods.ModrinthFailed:
                search_error = "mods_search_failed"
        groups = control.options_of(status, here.role in console.FULL_ROLES)
        response = self.page(
            "resourcepack.html",
            here=here,
            server=status,
            on=on,
            minecraft=minecraft,
            choice=choice,
            state=resourcepacks.state_of(choice, status.resource_pack),
            report=status.resource_pack,
            offered=resourcepacks.offered(choice, status),
            may_choose=may_choose,
            token=self.token(here, PURPOSE_MODS, may_choose),
            restart_token=self.token(here, PURPOSE_SERVER, "server.restart" in here.can),
            query=query,
            found=found,
            page_size=mods.PAGE,
            offset_max=mods.OFFSET_MAX,
            search_error=search_error,
            prompt_max=resourcepacks.PROMPT_MAX,
            address=dict(groups).get("resource_pack", []),
            settings_token=self.token(here, PURPOSE_SETTINGS),
            size=ui.size,
            message=self.message(),
        )
        response.headers["Content-Security-Policy"] = MODS_CSP
        return response

    def resourcepack_project_page(self, server_id: str, project: str) -> Response:
        """A resource pack's versions for the server's Minecraft version (its managers and the
        maintainers, server.mods), each chosen with its file at Modrinth's CDN (signed offers);
        a file larger than Minecraft takes is shown, not offered."""
        here = self.visit(server_id, "server.mods")
        if isinstance(here, Response):
            return here
        status = control.read_status(
            self.config.control_status_file, self.clock(), here.server.id, here.server.instance
        )
        minecraft = self.pack_minecraft(here, status)
        if not self.resource_packs_on(here) or not minecraft or not mods.PROJECT.fullmatch(project):
            return self.page_error(404, "not_found", here)
        choice = resourcepacks.read_choice(self.config.mods_dir, here.server)
        hit: resourcepacks.Hit | None = None
        versions: tuple[resourcepacks.Version, ...] = ()
        limited = failed = False

        def allow() -> bool:
            # Counted only for a call Modrinth is asked (a kept answer costs nothing).
            return self.search_limit.allow(here.user, self.clock())

        try:
            hit = resourcepacks.find_project(self.modrinth, project, allow)
            versions = resourcepacks.versions(self.modrinth, project, minecraft, allow) if hit is not None else ()
        except mods.ModrinthLimited:
            limited = failed = True
        except mods.ModrinthFailed:
            failed = True
        if hit is None and not failed:
            return self.page_error(404, "not_found", here)
        offers: dict[str, dict[str, str]] = {}
        if hit is not None and here.open:
            for version in (version for version in versions if not version.too_big):
                offers[version.id] = version.offer(hit) | {
                    "offer": resourcepacks.sign_offer(
                        self.config.secret, here.server, minecraft, version.offer(hit), self.clock()
                    )
                }
        response = self.page(
            "resourcepack_project.html",
            here=here,
            hit=hit,
            minecraft=minecraft,
            chosen=choice.pack if choice.pack is not None and choice.pack.project == project else None,
            versions=versions,
            offers=offers,
            token=self.token(here, PURPOSE_MODS, here.open),
            size=ui.size,
            failed="mods_search_limit" if limited else ("mods_search_failed" if failed else ""),
            message=self.message(),
        )
        response.headers["Content-Security-Policy"] = MODS_CSP
        return response

    def post_resource_pack(self) -> Response:
        """A change of a server's resource pack by its manager or a maintainer (control, on
        /server/mods?page=resourcepack): choose a version view offered (its signature checked:
        view found its file at Modrinth's CDN), change whether players must accept it and their
        prompt, or remove it; the file written under the mods folder's lock."""
        checked = self.checked_form(PURPOSE_MODS, "resourcepack", "server.mods")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        now, server = self.clock(), here.server
        status = control.read_status(self.config.control_status_file, now, server.id, server.instance)
        minecraft = self.pack_minecraft(here, status)
        if not self.resource_packs_on(here) or not minecraft:
            return back(here, "resourcepack", "pack_off")
        assert self.config.mods_dir is not None  # resource_packs_on: set
        action, prompt = form.get("action", ""), " ".join(form.get("prompt", "").split())
        try:
            offer = None
            if action == "pack_choose":
                offer = resourcepacks.offer_of(form)
                if not resourcepacks.offer_valid(
                    self.config.secret, server, minecraft, offer, form.get("offer", ""), now
                ):
                    raise mods.ModsRefused("pack_stale")
            key = resourcepacks.change(
                self.config.mods_dir,
                server,
                minecraft,
                user=here.user,
                action=action,
                offer=offer,
                required=form.get("required") == "true",
                prompt=prompt if action == "pack_options" else "",
                now=now,
            )
        except mods.ModsRefused as refusal_key:
            return back(here, "resourcepack", str(refusal_key))
        return back(here, "resourcepack", key)

    def backups(self, here: Here) -> list[control.Backup]:
        """The server's world backups the person may see: a final one (before a deletion) for
        the maintainers alone."""
        found = control.list_backups(self.paths(here).backups)
        return [item for item in found if "server.backups.final" in here.can or item.reason != "final"]

    def backups_page(self, server_id: str) -> Response:
        """A server's world backups page, for its managers and the maintainers: every backup
        with its time, why it was made and its size, its download and its restore; a backup now."""
        here = self.visit(server_id, "server.backups")
        if isinstance(here, Response):
            return here
        server, now = here.server, self.clock()
        status = control.read_status(self.config.control_status_file, now, server.id, server.instance)
        # A backup or a restore asked for is the server's control request: its bar, as on the server page.
        op = self.server_op(here.all, server, now, status)
        sent = self.sent_op(server, status, now, op is not None)
        listed = self.backups(here)
        ready = self.download_ready(here, status, listed)
        # A backup being made: a row in its place until its file is there (backups-<id> changes).
        making = (sent is not None and self.message() in ("backup_asked", "download_asked")) or any(
            item.action == "backup" and item.state in ("queued", "running") for item in status.requests
        )
        watch = {
            f"server-{server.id}": f"{server.state}/{status.state}",
            f"requests-{server.id}": requests_state(status),
            f"backups-{server.id}": str(len(listed)),
        }
        return self.page(
            "backups.html",
            here=here,
            op=op,
            sent=sent,
            making=making,
            **self.polling(watch, [op, sent]),
            backups=listed,
            ready=ready,
            token=self.token(here, PURPOSE_BACKUPS),
            restore=self.token(here, PURPOSE_BACKUPS, "server.backups.restore" in here.can),
            size=ui.size,
            href=functools.partial(ui.backup_href, here.server),
            message=self.message(),
        )

    def download_ready(self, here: Here, status: control.Status, listed: list[control.Backup]) -> control.Backup | None:
        """The backup the person's newest backup request of the last READY_SECONDS made ("Back
        up now", "Back up and download"), once the host lists it done (worlds.made_backup), for
        the page's "ready to download"; None without one."""
        now = self.clock()
        for entry in status.requests:
            if entry.action == "backup" and entry.by == here.user:
                if now - control.parse_time(entry.created) > READY_SECONDS:
                    return None
                return worlds.made_backup(entry, listed)
        return None

    def backup_download(self, server_id: str, name: str) -> Response:
        """A world backup, as a file to save (the server's managers and the maintainers; a final
        one the maintainers alone), streamed (attachment: a range of it to resume)."""
        here = self.visit(server_id, "server.backups")
        if isinstance(here, Response):
            return here
        backup = next((item for item in self.backups(here) if item.name == name), None)
        opened = None if backup is None else packs.open_listed(self.paths(here).backups / backup.name)
        if opened is None:
            return self.page_error(404, "not_found", here)
        return attachment(opened, name, "application/gzip")

    def accounts(self, here: Here) -> signup.Json:
        """The names' Minecraft accounts, from the whitelist job's status (a hint only)."""
        try:
            data: Any = json.loads(read_capped(self.paths(here).accounts, STATUS_MAX) or b"{}")
        except Unreadable, ValueError:
            return {}
        found: Any = cast(dict[str, Any], data).get("accounts") if isinstance(data, dict) else None
        if not isinstance(found, dict):
            return {}
        items = cast(dict[Any, Any], found).items()
        return {str(key): str(value) for key, value in items if ACCOUNT.fullmatch(str(value))}

    def download(self, server_id: str, name: str) -> Response:
        """A server's pack, as a file to save (server.packs, as its page), streamed and
        resumable (attachment)."""
        here = self.visit(server_id, "server.packs")
        if isinstance(here, Response):
            return here
        opened = packs.open_pack(self.paths(here).packs, name)
        if opened is None:
            return self.page_error(404, "not_found", here)
        return attachment(opened, name, "application/x-modrinth-modpack+zip")

    # The servers' lifecycle pages (the forms post to the servers mode).

    def maintainers_page(self, permission: str = "servers.create") -> servers.Servers | Response:
        """A global page's checks (a member holding the global permission: an admin): the servers,
        else the answer."""
        if not self.member():
            return self.page_error(403, "forbidden")
        if not self.allowed(permission):
            return self.page_error(403, "maintainers_only")
        return self.servers()

    def lifecycle_token(self, action: str, allowed: bool = True) -> str:
        """A lifecycle form's token for the person ("" when not allowed)."""
        return make_token(self.config.secret, f"servers-{action}", who().user or "", self.clock()) if allowed else ""

    def new_page(self) -> Response:
        """The form for a new server (maintainers): its name (the rules shown), title, tier and the
        server whose modpack it starts with; closed with the reason at the limit or when the host
        says the disk is too full, and while the portal is read-only."""
        every = self.maintainers_page()
        if isinstance(every, Response):
            return every
        writable = not self.config.read_only and every.fresh
        reason = ""
        if every.existing >= every.limits.max_existing:
            reason = "limit_existing"
        elif every.limits.low_space:
            reason = "no_space"
        return self.page(
            "new.html",
            read_only=not writable,
            token=self.lifecycle_token("create", writable and not reason),
            reason=reason,
            limits=every.limits,
            existing=every.existing,
            sources=[server for server in every.servers if server.active],
            software_groups=ui.software_groups(software_offers(every), ""),
            reserved=sorted(lifecycle.RESERVED | self.config.reserved_servers),
            size=ui.size,
            message=self.message(),
        )

    def deleted_page(self) -> Response:
        """The deleted servers in their grace period (maintainers): when each was deleted and is
        purged, and its undeletion while no server has its name."""
        every = self.maintainers_page("servers.undelete")
        if isinstance(every, Response):
            return every
        writable = not self.config.read_only and every.fresh
        taken = {server.id for server in every.servers}
        # The servers an undeletion the host lists as not finished brings back: no second one.
        coming_back = {
            item.server for item in every.requests if item.action == "undelete" and item.state in ("queued", "running")
        }
        outcome = self.outcome(every)
        changes = every.requests[: control.SHOWN_MAX]
        return self.page(
            "deleted.html",
            read_only=not writable,
            deleted=every.deleted,
            taken=taken,
            coming_back=coming_back,
            **self.polling(lifecycle_watch(changes, every), [], waiting(outcome, changes)),
            token=self.lifecycle_token("undelete", writable),
            grace_days=every.limits.grace_days,
            outcome=outcome,
            message=self.message(),
        )

    def access_page(self, server_id: str) -> Response:
        """A server's access page, for its managers and the maintainers: its owner, managers
        (granted, revoked and the ownership transferred by the maintainers), tier (maintainers),
        title (its managers too), its deletion (maintainers, the name typed), and its lifecycle
        requests with the host's states."""
        here = self.visit(server_id, "server.access")
        if isinstance(here, Response):
            return here
        server, can = here.server, here.can
        deletable = "server.delete" in can and here.writable and server.state in DELETABLE and server.allows("delete")
        host_grants = self.policy.may_grant(self.person(), policy.MANAGER, server)
        changes = [item for item in here.all.requests if item.server == server.id][: control.SHOWN_MAX]
        # A request under way with its bar, as on the servers page: for the maintainers, whom
        # /progress tells how it goes on.
        request_ops = {item.id: self.request_op(item, self.clock()) for item in changes} if self.maintainer() else {}
        outcome = self.outcome(here.all, server.id)
        duplicate_closed = ""
        if "server.duplicate" in can and here.all.duplicate:
            if here.all.existing >= here.all.limits.max_existing:
                duplicate_closed = "limit_existing"
            elif here.all.limits.low_space:
                duplicate_closed = "no_space"
        return self.page(
            "access.html",
            here=here,
            **self.polling(
                lifecycle_watch(changes, here.all, server.id), list(request_ops.values()), waiting(outcome, changes)
            ),
            request_ops=request_ops,
            maintainer="server.transfer" in can,
            grantable=self.people_for(here, "grant"),
            revocable=self.people_for(here, "revoke"),
            transferable=self.people_for(here, "transfer"),
            tiers=here.all.limits.tiers,
            grant_token=self.token(here, "servers-grant", host_grants and self.database is None),
            revoke_token=self.token(here, "servers-revoke", host_grants),
            transfer_token=self.token(here, "servers-transfer", "server.transfer" in can),
            tier_token=self.token(here, "servers-tier", "server.tier" in can and server.allows("tier")),
            title_token=self.token(here, "servers-title", "server.title" in can),
            # Not offered at the servers' limit or with the disk too full: the copy could only fail.
            duplicate_closed=duplicate_closed,
            duplicate_token=self.token(
                here, "servers-duplicate", "server.duplicate" in can and here.all.duplicate and not duplicate_closed
            ),
            delete_token=self.lifecycle_token("delete", deletable),
            **self.roles_context(here),
            grace_days=here.all.limits.grace_days,
            grace_full=len(here.all.deleted) >= 2,
            changes=changes,
            outcome=outcome,
            request_class=ui.import_state_class,
            message=self.message(),
        )

    def people_for(self, here: Here, action: str) -> list[str]:
        """The people a grant (people.json's family not managing the server yet), a revocation
        (its managers, also those whose grant the host flags) or a transfer (people.json's
        maintainers but its owner) may name; none for a grant or transfer without people.json."""
        server, people = here.server, here.people or {}
        if action == "revoke":
            return sorted({*server.managers, *server.stale_grants})
        groups = self.config.player_groups if action == "grant" else self.config.admin_groups
        unwanted = set(server.managers) if action == "grant" else {server.owner}
        return sorted(name for name, found in people.items() if groups & found.groups and name not in unwanted)

    def profile_page(self) -> Response:
        """The person's profile: who the sign-in says they are, and their Minecraft names (the
        host's, shown; else their own, with the form to change them while PROFILES_DIR is set)."""
        if not self.member():
            return self.page_error(403, "forbidden")
        person = who()
        user = person.user or ""
        names, host = self.names_of(user, self.people())
        kept = self.config.profiles_dir is not None
        allowed = kept and not host and not self.config.read_only
        return self.page(
            "profile.html",
            read_only=self.config.read_only,
            email=person.email if len(person.email) <= 254 and person.email.isprintable() else "",
            admin=self.maintainer(),
            names=names,
            host=host,
            kept=kept,
            names_max=profiles.NAMES_MAX,
            checked=self.config.mojang_check,
            token=make_token(self.config.secret, PURPOSE_PROFILE, user, self.clock()) if allowed else "",
            message=self.message(),
            **self.methods_context(),
            **self.notify_shown(),
        )

    def post_profile(self) -> Response:  # pylint: disable=too-many-return-statements  # one per check
        """The person's own Minecraft names (view, PROFILES_DIR): each a Minecraft name, at most
        profiles.NAMES_MAX, none another person holds (their profile, people.json) nor a reserved
        one, each new one known to Mojang (MOJANG_CHECK); not while people.json names any for
        them (the host's file wins)."""
        if not self.member():
            return self.page_error(403, "forbidden")
        if not same_site(browser()):
            return plain(403, "refused\n")
        form = self.form()
        if isinstance(form, Response):
            return form
        folder, user = self.config.profiles_dir, who().user or ""
        if folder is None:
            return see_other("/profile?m=profile_off")
        if self.config.read_only:
            return see_other("/profile?m=read_only")
        if not token_valid(self.config.secret, PURPOSE_PROFILE, user, form.get("token", ""), self.clock()):
            return see_other("/profile?m=token")
        if self.names_of(user, self.people())[1]:
            return see_other("/profile?m=profile_host")

        def taken() -> dict[str, tuple[str, ...]]:
            people = self.people() or {}
            return {name: found.minecraft for name, found in people.items()} | {"": tuple(self.config.reserved)}

        try:
            names = profiles.parse_names(form.get("minecraft", ""))
            held = {name.casefold() for name in profiles.read_profiles(folder).get(user, ())}
            self.look_up(user, [name for name in names if name.casefold() not in held])
            profiles.save(folder, user, names, taken=taken, now=self.clock())
        except profiles.CheckFailed as error:
            print(f"profile: a Minecraft name was not looked up: {error}", file=sys.stderr, flush=True)
            return see_other("/profile?m=profile_check_failed")
        except profiles.ProfileRefused as refusal_key:
            return see_other(f"/profile?m={refusal_key}")
        return see_other("/profile?m=profile_saved")

    def mail_address(self) -> str:
        """The person's mail address for their crash mails ("" without one): the sign-in's, a local
        account's once verified."""
        person = who()
        address = self.verified_address() if person.local else person.email
        return address if profiles.EMAIL.fullmatch(address) else ""

    def verified_address(self) -> str:
        """A local account's mail address once verified by its link ("" without one, or for anybody
        else): as the database keeps it (store.clean_email's form)."""
        person = who()
        account = None if self.database is None or not person.local else self.database.account(person.user or "")
        return account.email if account is not None and account.email_verified else ""

    def notify_shown(self) -> dict[str, Any]:
        """The profile's crash mails ({} unless the host mails crashes and PROFILES_DIR is set):
        the person's choice, the address they go to now, the form's token."""
        folder, user, every = self.config.profiles_dir, who().user or "", self.servers()
        if folder is None or not every.crash_mails:
            return {}
        writable = not self.config.read_only and every.fresh
        return {
            "notice": profiles.read_notices(folder).get(user),
            "notify_email": self.mail_address(),
            "notify_token": make_token(self.config.secret, PURPOSE_NOTIFY, user, self.clock()) if writable else "",
        }

    def post_notify(self) -> Response:  # pylint: disable=too-many-return-statements  # one per check
        """The person's crash mails (view, PROFILES_DIR, while the host mails crashes): none, or
        those of the servers they own (owned), or also of those they manage (managed), to their
        address now (mail_address); the host checks who owns and manages what itself."""
        if not self.member():
            return self.page_error(403, "forbidden")
        if not same_site(browser()):
            return plain(403, "refused\n")
        form = self.form()
        if isinstance(form, Response):
            return form
        folder, user, every = self.config.profiles_dir, who().user or "", self.servers()
        if folder is None or not every.crash_mails:
            return see_other("/profile?m=notify_off")
        if self.config.read_only or not every.fresh:
            return see_other("/profile?m=read_only")
        if not token_valid(self.config.secret, PURPOSE_NOTIFY, user, form.get("token", ""), self.clock()):
            return see_other("/profile?m=token")
        choice = form.get("crash_mails", "")
        if choice not in ("", *profiles.CRASH_MAILS):
            return see_other("/profile?m=notify_bad")
        address = self.mail_address()
        if choice and not address:
            return see_other("/profile?m=notify_no_email")
        try:
            profiles.save_notice(folder, user, choice, address, self.clock())
        except profiles.ProfileRefused as refusal_key:
            return see_other(f"/profile?m={refusal_key}")
        return see_other("/profile?m=" + ("notify_saved" if choice else "notify_stopped"))

    def look_up(self, user: str, new: list[str]) -> None:
        """A profile's new names looked up at Mojang (MOJANG_CHECK): ProfileRefused for one it does
        not know, or beyond LOOKUPS_PER_HOUR the person's lookups (each name counts: nobody keeps
        the threads waiting on Mojang); CheckFailed without an answer."""
        if not (self.config.mojang_check and new):
            return
        if not all(self.lookup_limit.allow(user, self.clock()) for _ in new):
            raise profiles.ProfileRefused("profile_rate")
        for name in new:
            if not self.name_check.exists(name):
                raise profiles.ProfileRefused("profile_unknown")

    def icon(self) -> Response:
        """The icon (the deployment's, else the neutral one), for other sites to show too."""
        data, kind = branding.icon(self.config.branding_dir)
        return Response(data, 200, ICON_HEADERS, content_type=kind)

    # Forms.

    def form(self, limit: int = BODY_MAX, most: int = FIELDS_MAX) -> dict[str, str] | Response:
        """A form's fields (the first of each name), or the answer to a body that is none (larger
        than limit, or more than most fields, among them)."""
        if request.mimetype != "application/x-www-form-urlencoded":
            return plain(415, "unsupported media type\n")
        length = request.content_length or 0
        if length > limit:
            return plain(413, "too large\n")
        data = b""
        try:
            while len(data) < length:
                chunk = read(length - len(data))
                if not chunk:
                    raise BodyError("short")
                data += chunk
            fields = urllib.parse.parse_qs(data.decode("utf-8"), max_num_fields=most, keep_blank_values=True)
        except BodyError, UnicodeDecodeError, ValueError:
            return plain(400, "bad request\n")
        g.form_lists = fields
        return {key: values[0] for key, values in fields.items()}

    def writer(self, path: str) -> Response:
        """A writer's path: its form in its own mode, 404 in the others, a GET sent to main's page."""
        if request.method != "POST":
            if path in LIFECYCLE_PATHS:
                return see_other("/servers")
            return see_other(servers.Server(servers.MAIN).href(WRITER_PATHS[path]))
        posts: dict[tuple[str, str], Callable[[], Response]] = {
            ("decide", "/join/decide"): self.post_decision,
            ("packs", "/packs/upload"): self.post_upload,
            ("packs", "/packs/delete"): self.post_delete,
            ("packs", "/packs/software"): self.post_software,
            ("packs", "/packs/modrinth"): self.post_modpack,
            ("packs", "/packs/icon"): self.post_icon,
            ("imports", "/import/upload"): self.post_import,
            ("imports", "/import/cancel"): self.post_cancel,
            ("control", "/server/start"): self.post_start,
            ("control", "/server/stop"): functools.partial(self.post_server, "stop"),
            ("control", "/server/restart"): functools.partial(self.post_server, "restart"),
            ("control", "/server/settings"): self.post_settings,
            ("control", "/server/players"): self.post_players,
            ("control", "/backups/create"): self.post_backup,
            ("control", "/backups/restore"): self.post_restore,
            ("control", "/server/mods"): self.post_mods,
            ("control", "/server/console"): self.post_console,
            ("control", "/server/files"): self.post_files,
            ("control", "/server/world"): self.post_world,
            ("servers", "/servers/create"): self.post_create,
            ("servers", "/servers/delete"): self.post_server_delete,
            ("servers", "/servers/undelete"): self.post_undelete,
            ("servers", "/servers/grant"): functools.partial(self.post_person, "grant"),
            ("servers", "/servers/revoke"): functools.partial(self.post_person, "revoke"),
            ("servers", "/servers/transfer"): functools.partial(self.post_person, "transfer"),
            ("servers", "/servers/tier"): self.post_tier,
            ("servers", "/servers/title"): self.post_title,
            ("servers", "/servers/duplicate"): self.post_duplicate,
        }
        handler = posts.get((self.config.mode, path))
        return handler() if handler else self.page_error(404, "not_found")

    def target(  # pylint: disable=too-many-return-statements  # one per check
        self,
        fields: dict[str, str],
        page: str,
        permission: str,
        usable: tuple[str, ...] = ("active",),
    ) -> Here | Response:
        """The server a form names (server, instance) when the person may send it there, and a
        request may be made for it now (its state one of usable); else the answer (403 for a
        person not allowed, else 303 to the page with the message: server_unknown, read_only,
        stale_instance, server_unavailable)."""
        here = self.here(fields.get("server", ""))
        if here is None:
            return see_other("/servers?m=server_unknown")
        if permission not in here.can:
            return self.page_error(403, "forbidden", here)
        # here.user is a name of security.USER (who(): any other Remote-User is refused before),
        # so the files the host reads may hold it.
        back_to = here.server.href(page)
        if not here.writable:
            return see_other(f"{back_to}?m=read_only")
        if fields.get("instance", "") != here.server.instance:
            return see_other(f"{back_to}?m=stale_instance")
        if here.server.state not in usable:
            return see_other(f"{back_to}?m=server_unavailable")
        return here

    def checked_form(
        self,
        purpose: str,
        page: str,
        permission: str,
        usable: tuple[str, ...] = ("active",),
        limits: tuple[int, int] = (BODY_MAX, FIELDS_MAX),
    ) -> tuple[dict[str, str], Here] | Response:
        """A writer's form and its server when the person may send it (a member, allowed on the
        server it names), it comes from the page, its token is theirs, and a request may be made
        for the server now (target's usable); else the answer. limits: its body and fields at
        most."""
        if not self.member():
            return self.page_error(403, "forbidden")
        if not same_site(browser()):
            return plain(403, "refused\n")
        form = self.form(*limits)
        if isinstance(form, Response):
            return form
        here = self.target(form, page, permission, usable)
        if isinstance(here, Response):
            return here
        # A form another mode passed on (a 307: "Make operator and manager") names this one's token
        # by its purpose; any other form names it "token".
        token = form.get(f"{purpose}_token", form.get("token", ""))
        if not token_valid(self.config.secret, purpose, here.user, token, self.clock()):
            return see_other(f"{here.server.href(page)}?m=token")
        return form, here

    def post_request(self) -> Response:
        """A family member's sign-up request for a server (view); with direct=1, a name its
        managers or a maintainer let in at once: the request (with the page's new id, none of a
        pending one's limits), then 307 to the decide mode's /join/decide, whose approval of it
        the same form asks for (its decide_token, action approve)."""
        checked = self.checked_form(PURPOSE_REQUEST, "join", "server.join")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        files = self.paths(here)
        if form.get("direct") == "1":
            return self.direct_request(form, here)
        person = who()
        # A local account's address once verified alone (the host mails it); the proxy's as it comes.
        address = self.verified_address() if person.local else person.email
        try:
            with signup.Store(files.requests, signup.read_requests).changing() as own:
                signup.add_request(
                    own,
                    signup.request_states(own, signup.read_decisions(files.decisions)),
                    user=here.user,
                    email=address,
                    email_verified=person.local and bool(address),
                    kind=form.get("kind", "self"),
                    name=form.get("name", "").strip(),
                    note=form.get("note", ""),
                    reserved=self.reserved(here),
                    max_friends=self.config.max_friends,
                    max_per_day=self.config.max_per_day,
                    now=self.clock(),
                    instance=here.server.instance,
                )
        except signup.Refused as refusal_key:
            return back(here, "join", str(refusal_key))
        return back(here, "join", "requested")

    def direct_request(self, form: dict[str, str], here: Here) -> Response:
        """A name a server's managers or a maintainer let in at once (post_request's direct=1):
        the request, then 307 to the decide mode's approval."""
        files = self.paths(here)
        if "server.signups" not in here.can:
            return self.page_error(403, only_for("server.signups"), here)
        # The approval's token checked here too (and again there): no request left pending
        # for a form the decide mode would refuse.
        if not token_valid(self.config.secret, PURPOSE_DECIDE, here.user, form.get("decide_token", ""), self.clock()):
            return back(here, "join", "token")
        try:
            with signup.Store(files.requests, signup.read_requests).changing() as own:
                signup.add_direct(
                    own,
                    signup.request_states(own, signup.read_decisions(files.decisions)),
                    request_id=form.get("id", ""),
                    user=here.user,
                    # As sent (the decide mode compares it so): a name with spaces is no name.
                    name=form.get("name", ""),
                    reserved=self.reserved(here),
                    now=self.clock(),
                    instance=here.server.instance,
                )
        except signup.Refused as refusal_key:
            return back(here, "join", str(refusal_key))
        # (a 307 keeps its method and body; there it is checked again by its own token).
        return Response("", 307, {"Location": "/join/decide"})

    def post_decision(self) -> Response:
        """A decision on a server's sign-up request by its manager or a maintainer (decide)."""
        checked = self.checked_form(PURPOSE_DECIDE, "join", "server.signups")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        files = self.paths(here)
        try:
            with signup.Store(files.decisions, signup.read_decisions).changing() as own:
                states = signup.request_states(signup.read_requests(files.requests), own)
                signup.decide(
                    own,
                    states,
                    form.get("id", ""),
                    form.get("name", ""),
                    form.get("action", ""),
                    here.user,
                    self.clock(),
                    here.server.instance,
                )
        except signup.Refused as refusal_key:
            return back(here, "join", str(refusal_key))
        return back(here, "join", "decided")

    def post_delete(self) -> Response:
        """A maintainer's deletion of a server's pack (packs)."""
        checked = self.checked_form(PURPOSE_PACKS, "packs", "server.packs.upload")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        try:
            packs.delete_pack(self.paths(here).packs, form.get("name", ""))
        except packs.PackRefused as refusal_key:
            return back(here, "packs", str(refusal_key))
        return back(here, "packs", "deleted")

    def post_software(self) -> Response:  # pylint: disable=too-many-return-statements  # one per check
        """A maintainer's choice of the software a server runs instead of its modpack (packs):
        action "choose" with a software and version the host offers (software_choice), the
        server's id typed as the confirmation (a switch is one way), never older than the world
        (the control status's world_version, when this mode can read it), written as the choice
        file (packs.choose_software); "clear" takes it back."""
        checked = self.checked_form(PURPOSE_PACKS, "packs", "server.packs.upload")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        server, folder = here.server, self.paths(here).packs
        action = form.get("action", "")
        try:
            if action == "clear":
                packs.clear_vanilla(folder)
                return back(here, "packs", "vanilla_cleared")
            if action != "choose":
                return back(here, "packs", "vanilla_bad")
            chosen = software_choice(form, self.servers())
            if isinstance(chosen, str):
                return back(here, "packs", chosen)
            if form.get("confirm", "").strip() != server.id:
                return back(here, "packs", "switch_confirm_mismatch")
            status = control.read_status(self.config.control_status_file, self.clock(), server.id, server.instance)
            if software.refused_for_world(chosen[1], status.world_version):
                return back(here, "packs", "version_downgrade")
            packs.choose_software(folder, *chosen)
        except packs.PackRefused as refusal_key:
            return back(here, "packs", str(refusal_key))
        return back(here, "packs", "vanilla_chosen")

    def post_modpack(self) -> Response:
        """A maintainer's choice of a modpack from Modrinth's catalogue (packs): the offer view
        signed, left as the fetch request for the host (modpacks.request), which places the file as
        an upload; only while the host fetches them."""
        checked = self.checked_form(PURPOSE_PACKS, "packs", "server.packs.upload")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        if not self.servers().modpack_fetch:
            return back(here, "packs", "fetch_off")
        now = self.clock()
        offer = modpacks.offer_valid(self.config.secret, here.server, form, now, self.config.max_upload)
        if offer is None:
            return back(here, "packs", "mod_stale")
        try:
            modpacks.request(self.paths(here).packs, here.server, offer, here.user, now)
        except packs.PackRefused as refusal_key:
            return back(here, "packs", str(refusal_key))
        return back(here, "packs", "fetch_asked")

    def post_icon(self) -> Response:
        """A server's icon (packs; server.settings, while the host copies icons): an upload (a PNG of
        icons.ICON_SIZE pixels square, drawn again by icons.clean) placed as packs.ICON; a plain form
        (action remove) removes it."""
        kind = parse_options_header(request.headers.get("Content-Type", ""))[0].lower()
        if kind == "multipart/form-data":
            return self.multipart("options", icons.UPLOAD_MAX, self.icon_upload)
        checked = self.checked_form(PURPOSE_ICON, "options", "server.settings")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        if not here.all.icon:
            return back(here, "options", "icon_off")
        if form.get("action") != "remove":
            return back(here, "options", "icon_nofile")
        try:
            packs.remove_icon(self.paths(here).packs)
        except packs.PackRefused as refusal_key:
            return back(here, "options", str(refusal_key))
        return back(here, "options", "icon_removed")

    def icon_upload(self, here: Here, boundary: bytes) -> Response:
        """post_icon's upload, one at a time."""
        if not here.all.icon:
            drain()
            return back(here, "options", "icon_off")
        form = Upload(PURPOSE_ICON, lambda _: Kept(icons.UPLOAD_MAX, "icon_invalid"), "icon_nofile")

        def place() -> None:
            try:
                clean = icons.clean(cast(Kept, form.sinks[0]).data)
            except icons.IconRefused as refusal_key:
                raise packs.PackRefused(str(refusal_key)) from refusal_key
            packs.write_icon(self.paths(here).packs, clean)

        return self.received(here, "options", boundary, self.clock(), form, place)

    def post_cancel(self) -> Response:
        """A maintainer's cancellation of a server's waiting import (imports)."""
        checked = self.checked_form(PURPOSE_CANCEL, "import", "server.import")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        files = self.paths(here)
        try:
            imports.cancel(files.imports, files.import_status, form.get("id", ""))
        except imports.ImportRefused as refusal_key:
            return back(here, "import", str(refusal_key))
        return back(here, "import", "import_cancelled")

    def control_request(  # pylint: disable=too-many-arguments,too-many-positional-arguments  # a request's parts
        self,
        here: Here,
        page: str,
        fields: dict[str, Any],
        done: str,
        check: Callable[[control.Status], None] | None = None,
    ) -> Response:
        """Leaves a control request (with who asked, for the server and instance) for the host,
        then 303 to the server's page with its id (&c=: shown as sent until the host lists it);
        the checks (check, one of control.ONCE_ACTIONS not finished yet, the requests not
        finished) and the write under the folder's lock, so two at once cannot both pass them."""
        now = self.clock()
        server = here.server
        try:
            with packs.locked(self.config.control_dir):
                status = control.read_status(self.config.control_status_file, now, server.id, server.instance)
                if check is not None:
                    check(status)
                if fields["action"] in control.ONCE_ACTIONS:
                    listed = control.list_requests(self.config.control_dir)
                    control.check_once(listed, status, server.instance, str(fields["action"]))
                states = control.every_request_state(self.config.control_status_file)
                request_fields = {**fields, "by": here.user}
                request_id = control.write_request(
                    self.config.control_dir, request_fields, (server.id, server.instance), states, now
                )
        except control.ControlRefused as refusal_key:
            return back(here, page, str(refusal_key))
        return back(here, page, done, request_id)

    def post_start(self) -> Response:
        """A start of a sleeping or stopped server (control): its whitelisted players, its
        managers and the maintainers, while it neither runs nor is being changed, once at a time
        and at most STARTS_PER_HOUR times an hour each."""
        checked = self.checked_form(PURPOSE_START, "", "server.start")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        if not self.may_start(here):
            return back(here, "", "start_whitelist")
        now = self.clock()
        if form.get("awake") == "1":
            return self.keep_awake(here, now)
        fields: dict[str, Any] = {"action": "start"}
        conflict = self.conflict(here)
        if conflict is not None:
            other = conflict.other
            if (form.get("replace_server", ""), form.get("replace_instance", "")) != (other.id, other.instance):
                return back(here, "", "other_running")
            if not conflict.may_replace:
                return back(here, "", "replace_refused")
            fields["replace"] = {"server": other.id, "instance": other.instance}

        def check(status: control.Status) -> None:
            requests = control.list_requests(self.config.control_dir)
            control.check_start(requests, status, here.server.instance, here.user, now, self.config.starts_per_hour)

        return self.control_request(here, "", fields, "replace_asked" if conflict else "start_asked", check)

    def keep_awake(self, here: Here, now: float) -> Response:
        """A keep-awake (the start form with awake=1, for who may start the server): the host
        postpones its sleep by control.AWAKE_MINUTES; at most KEEP_AWAKE_PER_HOUR an hour per
        person, one of theirs at a time, while it is online (control.check_awake)."""

        def check(status: control.Status) -> None:
            requests = control.list_requests(self.config.control_dir)
            control.check_awake(requests, status, here.server.instance, here.user, now, control.KEEP_AWAKE_PER_HOUR)

        return self.control_request(here, "", {"action": "keep_awake"}, "awake_asked", check)

    def post_server(self, action: str) -> Response:
        """A stop or restart by the server's manager or a maintainer (control): announced in the
        game, saved first."""
        checked = self.checked_form(PURPOSE_SERVER, "", f"server.{action}")
        if isinstance(checked, Response):
            return checked
        return self.control_request(checked[1], "", {"action": action}, f"{action}_asked")

    def post_settings(self) -> Response:
        """The settings by the server's manager or a maintainer (control), from the server page
        or the options or resource pack page (?page=options, ?page=resourcepack: back there): the
        ones the form gives that the
        deployment does not set, each one of its values; command blocks switched on by owners
        and admins alone."""
        page = request.args.get("page", "") if request.args.get("page") in ("options", "resourcepack") else ""
        limits = (SETTINGS_BODY_MAX, SETTINGS_FIELDS_MAX)
        checked = self.checked_form(PURPOSE_SETTINGS, page, "server.settings", limits=limits)
        if isinstance(checked, Response):
            return checked
        form, here = checked
        done = "options_asked" if page else "settings_asked"
        chosen: dict[str, str] = {}
        if form.get("kind") == "gamerules":

            def check_rules(status: control.Status) -> None:
                try:
                    chosen.update(gamerules.gamerules_request(form, status.gamerules))
                except gamerules.RuleRefused as refusal_key:
                    raise control.ControlRefused(str(refusal_key)) from refusal_key

            fields = {"action": "gamerules", "gamerules": chosen}
            return self.control_request(here, page, fields, "gamerules_asked", check_rules)

        def check(status: control.Status) -> None:
            chosen.update(control.settings_request(form, status, here.role in console.FULL_ROLES))

        # Checked against the status read under the lock: check fills chosen before the write.
        fields = {"action": "settings", "settings": chosen}
        return self.control_request(here, page, fields, done, check)

    def post_players(self) -> Response:
        """An op, deop, kick, ban (with a reason) or pardon of a Minecraft name by the server's
        manager or a maintainer (control); an IP ban of a player online, its pardon, and one
        player's data deleted (the name typed again, while the server does not run) by its owner
        and the admins alone (control.player_request, check_player)."""
        checked = self.checked_form(PURPOSE_PLAYERS, "", "server.players")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        if form.get("action") in ("op", "deop") and "server.ops" not in here.can:
            return self.page_error(403, only_for("server.ops"), here)
        try:
            fields = control.player_request(form, here.role)
        except control.ControlRefused as refusal_key:
            return back(here, "", str(refusal_key))

        def check(status: control.Status) -> None:
            control.check_player(fields, status)

        return self.control_request(here, "", fields, "player_asked", check)

    def files_page(self, server_id: str, path: str = "") -> Response:
        """A server's files (server.files; 404 without SERVER_FILES_DIR): the host's listing of
        its allowlisted folders by folder; with a path, that text file's content and, for those
        who may write, a form to edit it."""
        here = self.visit(server_id, "server.files")
        if isinstance(here, Response):
            return here
        folder = paths_of(self.config, here.server.id).files
        if folder is None:
            return self.page_error(404, "not_found", here)
        index = datafiles.read_index(folder, here.server.instance)
        entry = index.get(path) if index is not None and path else None
        if path and entry is None:
            return self.page_error(404, "not_found", here)
        content = datafiles.read_text(folder, entry) if entry is not None else None
        return self.page(
            "files.html",
            here=here,
            index=index,
            folders=datafiles.tree(index) if index is not None else [],
            entry=entry,
            content=content,
            size=ui.size,
            text_max=datafiles.TEXT_MAX,
            token=self.token(here, PURPOSE_FILES, here.open and content is not None),
            message=self.message(),
        )

    def post_files(self) -> Response:
        """An edit of one allowlisted text file by the server's owner or an admin (control): the
        version shown (base) still the host's, the new text checked (datafiles.edit_of), left beside
        a file_write request for the host, which checks it all again and writes it."""
        checked = self.checked_form(PURPOSE_FILES, "files", "server.files", limits=(datafiles.TEXT_MAX * 6 + 4096, 16))
        if isinstance(checked, Response):
            return checked
        form, here = checked
        folder = paths_of(self.config, here.server.id).files
        try:
            entry, content = datafiles.edit_of(form, datafiles.read_index(folder, here.server.instance))
        except datafiles.FileRefused as refusal_key:
            return back(here, "files", str(refusal_key))
        # Before the text is written: a full queue or the person's edits of the hour refuse it.
        states = control.every_request_state(self.config.control_status_file)
        if len(control.unfinished(control.list_requests(self.config.control_dir), states)) >= control.WAITING_MAX:
            return back(here, "files", "control_waiting")
        if not self.edit_limit.allow(f"{here.user}:{here.server.id}", self.clock()):
            return back(here, "files", "files_limit")
        name = datafiles.write_content(self.config.control_dir, content)
        fields = {"action": "file_write", "path": entry.path, "base": entry.sha256, "content_file": name}
        asked = False
        try:
            answer = self.control_request(here, "files", fields, "file_asked")
            asked = "m=file_asked" in answer.headers.get("Location", "")
        finally:
            if not asked:
                # Refused or failed: no request names the text.
                with contextlib.suppress(OSError):
                    (self.config.control_dir / name).unlink()
        return answer

    def post_console(self) -> Response:
        """A console command by the server's admins, owner or managers (control): checked
        (console.checked: one line, a managers' command from the list for a manager), at most
        console.PER_MINUTE a minute and PER_HOUR an hour per person and server, logged (who, the
        server, the command) and left for the host, which checks it again and runs it."""
        checked = self.checked_form(PURPOSE_CONSOLE, "log", "server.console")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        role = here.role if here.role in console.FULL_ROLES else "manager"
        typed = form.get("command", "")[: 2 * control.COMMAND_MAX]
        user, server = here.user, here.server

        def audit(outcome: str, command: str) -> None:
            print(f"console: {user} ({role}) on {server.id}: {outcome}: {command!r}", file=sys.stderr, flush=True)

        try:
            command = console.checked(typed, role)
        except control.ControlRefused as refusal_key:
            audit(f"refused {refusal_key}", typed)
            return at_console(back(here, "log", str(refusal_key)))

        def check(status: control.Status) -> None:
            if not status.running:
                raise control.ControlRefused("console_not_running")
            # The time under the lock: the requests counted and the one written are of one moment.
            console.check_rate(control.list_requests(self.config.control_dir), user, server.id, self.clock())

        answer = self.control_request(
            here, "log", {"action": "command", "command": command, "role": role}, "command_asked", check
        )
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(answer.headers.get("Location", "")).query)
        audit("sent" if "c" in query else f"refused {query.get('m', ['?'])[0]}", command)
        return at_console(answer)

    def post_backup(self) -> Response:
        """A backup of the server's world now, by its manager or a maintainer (control)."""
        checked = self.checked_form(PURPOSE_BACKUPS, "backups", "server.backups")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        label = form.get("label", "").strip()
        if label and not control.BACKUP_LABEL.fullmatch(label):
            return back(here, "backups", "backup_label")
        fields: dict[str, Any] = {"action": "backup"} | ({"label": label} if label else {})
        if form.get("download") == "1":
            # The host makes it as any backup; the page links it once done (worlds.made_backup).
            return self.control_request(here, "backups", fields | {"download": True}, "download_asked")
        return self.control_request(here, "backups", fields, "backup_asked")

    def post_world(self) -> Response:
        """A new world or one dimension reset by the server's owner or an admin (server.import, the
        role sent; the host checks it again), the server's id typed (worlds.world_request), only
        while the host reports the world (its marker that it takes these): then 303 to the server
        page, which shows the stop, the backup and the start."""
        checked = self.checked_form(PURPOSE_WORLD, "import", "server.worlds")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        role = "admin" if here.role == "admin" else "owner"
        try:
            fields = worlds.world_request(form, here.server.id, role)
        except control.ControlRefused as refusal_key:
            return back(here, "import", str(refusal_key))

        def check(status: control.Status) -> None:
            if status.world is None:
                raise control.ControlRefused("world_unsupported")

        done = "new_world_asked" if fields["action"] == "new_world" else "reset_dimension_asked"
        return self.control_request(here, "", fields, done, check)

    def post_restore(self) -> Response:
        """A restore of a world backup by the server's manager or a maintainer (control), by its
        name: the host checks it is one of its backups. A final one (before a deletion): the
        maintainers alone."""
        checked = self.checked_form(PURPOSE_BACKUPS, "backups", "server.backups.restore")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        name = form.get("backup", "")
        if not control.BACKUP.fullmatch(name):
            return back(here, "backups", "backup_missing")
        if control.reason_of(name) == "final" and "server.backups.final" not in here.can:
            return back(here, "backups", "backup_final")
        # The server page shows how it goes (the server is down meanwhile).
        return self.control_request(here, "", {"action": "restore", "backup": name}, "restore_asked")

    # The servers mode: the lifecycle requests (lifecycle.py), each for the host to do.

    def lifecycle_form(  # pylint: disable=too-many-return-statements  # one per check
        self, action: str, back_to: str
    ) -> tuple[dict[str, str], str] | Response:
        """A lifecycle form that names no listed server (a creation, an undeletion) and the
        person, when a maintainer sends it from the page with their token while the portal may
        write; else the answer (403, or 303 to back_to with read_only or token)."""
        if not self.member():
            return self.page_error(403, "forbidden")
        user = who().user or ""
        if not self.allowed(f"servers.{action}"):
            return self.page_error(403, "maintainers_only")
        if not same_site(browser()):
            return plain(403, "refused\n")
        form = self.form()
        if isinstance(form, Response):
            return form
        if self.config.read_only or not self.servers().fresh:
            return see_other(f"{back_to}?m=read_only")
        if not token_valid(self.config.secret, f"servers-{action}", user, form.get("token", ""), self.clock()):
            return see_other(f"{back_to}?m=token")
        return form, user

    def lifecycle_request(
        self,
        fields: dict[str, str],
        back_to: str,
        done: str,
        check: Callable[[servers.Servers, set[str]], None] | None = None,
    ) -> Response:
        """Leaves a lifecycle request for the host, then 303 to done (a ?m= answer) with the
        request's id (&r=, its outcome shown there: outcome); check (on the servers and
        the names asked for by requests not finished, read again under the folder's lock, so two
        at once cannot both pass it) and the write may refuse it: 303 to back_to with the key."""
        folder = self.config.server_requests_dir
        try:
            with packs.locked(folder):
                every = self.servers()
                states = every.request_states()
                if check is not None:
                    check(every, lifecycle.names_asked(lifecycle.list_requests(folder), states))
                request_id = lifecycle.write_request(folder, fields, states, self.clock())
        except lifecycle.LifecycleRefused as refusal_key:
            return see_other(f"{back_to}?m={refusal_key}")
        return see_other(f"{done}&r={request_id}")

    def post_create(self) -> Response:  # pylint: disable=too-many-return-statements  # one per check
        """A maintainer's new server (servers): its name (lifecycle.name_problem), title, tier (one
        the host offers) and the active server whose modpack it starts with (optional), below the
        limit and while the host says the disk has room."""
        checked = self.lifecycle_form("create", "/new")
        if isinstance(checked, Response):
            return checked
        form, user = checked
        name, title = form.get("server", "").strip(), form.get("title", "").strip()
        problem = lifecycle.name_problem(name, set(), self.config.reserved_servers)
        if problem:
            return see_other(f"/new?m={problem}")
        if not servers.title_ok(title):
            return see_other("/new?m=title_invalid")
        every = self.servers()
        tier = form.get("tier", "")
        if tier not in every.limits.tiers:
            return see_other("/new?m=tier_invalid")
        fields = {"action": "create", "by": user, "server": name, "title": title, "tier": tier}
        source_id = form.get("pack_from", "")
        if source_id:
            source = every.get(source_id)
            if source is None or not source.active:
                return see_other("/new?m=pack_from_invalid")
            fields |= {"pack_from": source.id, "pack_from_instance": source.instance}
        elif "choice" in form or "version" in form:
            # A software (no modpack to copy) on a version the host offers; vanilla "": the newest.
            chosen = software_choice(form, every)
            if isinstance(chosen, str):
                return see_other(f"/new?m={chosen}")
            if chosen[1]:
                fields |= {"software": chosen[0], "version": chosen[1]}

        return self.lifecycle_request(fields, "/new", "/servers?m=create_asked", self.new_name_check(name))

    def new_name_check(self, name: str) -> Callable[[servers.Servers, set[str]], None]:
        """A new server's check under the requests' lock (lifecycle_request): its name free (no
        server's, no deleted one's in its grace, none asked for), below the limit, room on the disk."""

        def check(current: servers.Servers, asked: set[str]) -> None:
            taken = {server.id for server in current.servers} | {item.server for item in current.deleted} | asked
            problem = lifecycle.name_problem(name, taken, self.config.reserved_servers)
            if problem:
                raise lifecycle.LifecycleRefused(problem)
            if current.existing + len(asked) >= current.limits.max_existing:
                raise lifecycle.LifecycleRefused("limit_existing")
            if current.limits.low_space:
                raise lifecycle.LifecycleRefused("no_space")

        return check

    def post_server_delete(self) -> Response:
        """A maintainer's deletion of a server (servers), its name typed as the confirmation: the
        host makes a final backup and keeps it all for the grace period (no purge here)."""
        checked = self.checked_form("servers-delete", "access", "server.delete", DELETABLE)
        if isinstance(checked, Response):
            return checked
        form, here = checked
        server = here.server
        if not server.allows("delete"):
            return back(here, "access", "host_managed")
        if form.get("confirm", "").strip() != server.id:
            return back(here, "access", "confirm_mismatch")
        fields = {"action": "delete", "by": here.user, "server": server.id, "instance": server.instance}
        fields["confirm"] = server.id
        return self.lifecycle_request(fields, server.href("access"), "/servers?m=delete_asked")

    def post_undelete(self) -> Response:
        """A maintainer's undeletion of a server in its grace period (servers), by its instance,
        while no server has its name and below the limit."""
        checked = self.lifecycle_form("undelete", "/deleted")
        if isinstance(checked, Response):
            return checked
        form, user = checked
        instance = form.get("instance", "")
        found = next((item for item in self.servers().deleted if item.instance == instance), None)
        if found is None or found.server != form.get("server", ""):
            return see_other("/deleted?m=not_deleted")
        if found.purge_after and control.parse_time(found.purge_after) <= self.clock():
            return see_other("/deleted?m=grace_over")

        def check(current: servers.Servers, asked: set[str]) -> None:
            if found.server in {server.id for server in current.servers} | asked:
                raise lifecycle.LifecycleRefused("name_taken")
            if current.existing + len(asked) >= current.limits.max_existing:
                raise lifecycle.LifecycleRefused("limit_existing")

        fields = {"action": "undelete", "by": user, "server": found.server, "instance": found.instance}
        return self.lifecycle_request(fields, "/deleted", "/deleted?m=undelete_asked", check)

    def post_person(self, action: str) -> Response:
        """A maintainer's grant of a server's management to a family member, its revocation, or
        the transfer of its ownership to another maintainer (servers): a person people_for offers."""
        permission = "server.transfer" if action == "transfer" else "server.access"
        checked = self.checked_form(f"servers-{action}", "access", permission)
        if isinstance(checked, Response):
            return checked
        form, here = checked
        if action != "transfer" and not self.policy.may_grant(self.person(), policy.MANAGER, here.server):
            return self.page_error(403, "forbidden", here)
        name = form.get("person", "").strip()
        if name not in self.people_for(here, action):
            return back(here, "access", "person_unknown")
        server = here.server
        fields = {"action": action, "by": here.user, "server": server.id, "instance": server.instance}
        fields["person"] = name
        return self.lifecycle_request(fields, server.href("access"), f"{server.href('access')}?m={action}_asked")

    def post_tier(self) -> Response:
        """A maintainer's change of a server's memory tier (servers): one the host offers, another
        than its own; it applies at the server's next start."""
        checked = self.checked_form("servers-tier", "access", "server.tier")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        tier, server = form.get("tier", ""), here.server
        if not server.allows("tier"):
            return back(here, "access", "host_managed")
        if tier not in here.all.limits.tiers:
            return back(here, "access", "tier_invalid")
        if tier == server.tier:
            return back(here, "access", "same_tier")
        fields = {"action": "tier", "by": here.user, "server": server.id, "instance": server.instance, "tier": tier}
        return self.lifecycle_request(fields, server.href("access"), f"{server.href('access')}?m=tier_asked")

    def post_title(self) -> Response:
        """A new title for a server by its managers or a maintainer (servers): 1 to 40 letters,
        digits, spaces and .,!?'()+&:- (servers.title_ok), another than its own."""
        checked = self.checked_form("servers-title", "access", "server.title")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        title, server = form.get("title", "").strip(), here.server
        if not servers.title_ok(title):
            return back(here, "access", "title_invalid")
        if title == server.title:
            return back(here, "access", "same_title")
        fields = {"action": "title", "by": here.user, "server": server.id, "instance": server.instance, "title": title}
        return self.lifecycle_request(fields, server.href("access"), f"{server.href('access')}?m=title_asked")

    def post_duplicate(self) -> Response:
        """A new server made as a copy of this one, its world and all (servers; server.duplicate:
        its owner, the admins; while the host duplicates): its name and title, checked as a new
        server's; the host copies the server and makes the person its owner."""
        checked = self.checked_form("servers-duplicate", "access", "server.duplicate")
        if isinstance(checked, Response):
            return checked
        form, here = checked
        if not here.all.duplicate:
            return back(here, "access", "duplicate_off")
        name, title = form.get("name", "").strip(), form.get("title", "").strip()
        problem = lifecycle.name_problem(name, set(), self.config.reserved_servers)
        if problem:
            return back(here, "access", problem)
        if not servers.title_ok(title):
            return back(here, "access", "title_invalid")
        server = here.server
        fields = {"action": "duplicate", "by": here.user, "server": server.id, "instance": server.instance}
        fields |= {"name": name, "title": title}
        done = f"{server.href('access')}?m=duplicate_asked"
        return self.lifecycle_request(fields, server.href("access"), done, self.new_name_check(name))

    def post_upload(self) -> Response:
        """A maintainer's upload of a pack for a server (packs): one form, or a resumable upload's
        step (?step=, resumable.py)."""
        if "step" in request.args:
            return self.resumable("packs", self.config.max_upload)
        return self.multipart("packs", self.config.max_upload, self.upload)

    def post_import(self) -> Response:
        """A maintainer's upload of a world's archive for a server (imports): one form, or a
        resumable upload's step."""
        if "step" in request.args:
            return self.resumable("import", self.config.max_import)
        return self.multipart("import", self.config.max_import, self.import_upload)

    # A resumable upload (resumable.py): its steps, each answered as JSON for portal.js.

    def resumable(  # pylint: disable=too-many-return-statements,too-many-branches,too-many-locals  # per step
        self, page: str, limit: int
    ) -> Response:
        """A resumable upload's step for a server (its address's query: server, instance, step),
        after the same checks as a form's: who, from where, the server and the permission; the
        ticket (start: the form's token) binds every step to the person, the server, its
        instance and the writer. Refusals answer {"error": key, "next": the page with the message}
        (the ticket's partial file removed unless the refusal may pass: RESUME_KEEP)."""
        step = request.args.get("step", "")
        # Never more read than a step's body may hold, whatever comes next: a chunk, else a small
        # form (an oversized one refused unread).
        if (request.content_length or 0) > (resumable.CHUNK_BYTES if step == "chunk" else BODY_MAX):
            return answer_json(413, {"error": "large"})
        if not self.member():
            drain()
            return answer_json(403, {"error": "forbidden"})
        if not same_site(browser()):
            drain()
            return plain(403, "refused\n")
        if step not in RESUME_STEPS:
            drain()
            return answer_json(400, {"error": "step"})
        here = self.target(request.args.to_dict(), page, UPLOAD_PERMISSIONS[page])
        if isinstance(here, Response):
            drain()
            if here.status_code == 303:
                location = here.headers["Location"]
                key = urllib.parse.parse_qs(urllib.parse.urlsplit(location).query).get("m", ["refused"])[0]
                return answer_json(409, {"error": key, "next": location})
            return answer_json(here.status_code, {"error": "forbidden"})
        files = self.paths(here)
        folder, suffix = (files.packs, packs.SUFFIX) if page == "packs" else (files.imports, "")
        now = self.clock()
        ticket: resumable.Ticket | None = None
        try:
            if step == "start":
                return self.resume_start(here, page, folder, suffix, limit)
            scope = (here.user, here.server.id, here.server.instance, page)
            ticket = resumable.verify(self.config.secret, request.headers.get("X-Upload-Ticket", ""), scope, now)
            if step == "chunk":
                return self.resume_chunk(page, folder, suffix, ticket)
            drain()
            if step == "status":
                with resumable.opened(folder, ticket, suffix) as file:
                    return answer_json(200, {"offset": resumable.offset_of(file), "tail": resumable.tail_of(file)})
            if step == "abort":
                resumable.remove(folder, ticket, suffix)
                return answer_json(200, {"next": f"{here.server.href(page)}?m=resume_aborted"})
            return self.resume_finish(here, page, folder, suffix, ticket)
        except resumable.ResumeOffset as behind:
            return answer_json(409, {"error": "resume_offset", "offset": behind.offset})
        except (packs.PackRefused, resumable.ResumeRefused) as refusal:
            drain()
            key = str(refusal)
            if isinstance(refusal, resumable.ResumeExpired):
                ticket = refusal.ticket
            if ticket is not None and key not in RESUME_KEEP:
                # Under its lock: a step of another tab that holds it keeps it.
                with contextlib.suppress(resumable.ResumeRefused):
                    resumable.remove(folder, ticket, suffix)
            return answer_json(409, {"error": key, "next": f"{here.server.href(page)}?m={key}"})
        except BodyError:
            return answer_json(400, {"error": "body"})

    def resume_start(  # pylint: disable=too-many-arguments,too-many-positional-arguments,too-many-locals,too-many-branches
        self, here: Here, page: str, folder: Path, suffix: str, limit: int
    ) -> Response:
        """A resumable upload begun: its form (JSON: the form's token, the file's name, size and
        the SHA-256 of its first bytes; an import's parts and player) checked as an upload's is,
        room kept for it (with every partial upload's rest), its empty partial file made and its
        ticket given. At most resumable.OPEN_MAX partial uploads in the folder at once."""
        fields = read_json_body()
        now = self.clock()
        purpose = PURPOSE_PACKS if page == "packs" else PURPOSE_IMPORT
        token, name, size, head = fields.get("token"), fields.get("name"), fields.get("size"), fields.get("head")
        if not (isinstance(token, str) and token_valid(self.config.secret, purpose, here.user, token, now)):
            raise packs.PackRefused("token")
        pattern = packs.UPLOAD_NAME if page == "packs" else imports.UPLOAD_NAME
        if not (isinstance(name, str) and pattern.fullmatch(name)):
            raise packs.PackRefused("filename" if page == "packs" else "import_filename")
        if not (isinstance(size, int) and not isinstance(size, bool) and 0 < size):
            raise packs.PackRefused("nofile" if page == "packs" else "import_nofile")
        if size > limit:
            raise packs.PackRefused("large")
        # A pack's name taken already (in any case): refused before a byte is sent.
        if page == "packs" and any(pack.name.casefold() == name.casefold() for pack in packs.list_packs(folder)):
            raise packs.PackRefused("exists")
        if not (isinstance(head, str) and resumable.HEX64.fullmatch(head)):
            raise resumable.ResumeRefused("resume_ticket")
        parts: tuple[str, ...] = ()
        player = ""
        if page == "import":
            chosen: Any = fields.get("parts", [])
            chosen_list = cast(list[Any], chosen) if isinstance(chosen, list) else []
            parts = tuple(part for part in imports.PARTS if part in chosen_list)
            player_value: Any = fields.get("player", "")
            player = player_value.strip() if isinstance(player_value, str) else ""
            if not imports.PLAYER.fullmatch(player):
                raise packs.PackRefused("import_player")
            imports.remove_stale(folder, now)
            if imports.waiting(folder, self.paths(here).import_status) >= imports.WAITING_MAX:
                raise packs.PackRefused("import_waiting")
        else:
            packs.remove_stale(folder, now)
        resumable.remove_stale(folder, now, suffix)
        ticket = resumable.Ticket(
            resumable.new_id(),
            here.user,
            here.server.id,
            here.server.instance,
            page,
            name,
            size,
            head,
            now,
            parts,
            player,
        )
        # One start at a time, and none while a one-form upload runs (the same lock): the room and
        # the count are checked for it alone, with the room every unfinished upload still needs.
        if not self.uploading.acquire(blocking=False):  # pylint: disable=consider-using-with  # released below
            raise packs.PackRefused("busy")
        try:
            if len(resumable.list_partials(folder)) >= resumable.OPEN_MAX:
                raise packs.PackRefused("resume_limit")
            if packs.free_bytes(folder) - self.room_kept(page) - size < self.config.min_free:
                raise packs.PackRefused("space")
            resumable.create(folder, ticket, suffix)
        finally:
            self.uploading.release()
        ticket_text = resumable.sign(self.config.secret, ticket)
        return answer_json(200, {"ticket": ticket_text, "offset": 0, "chunk": resumable.CHUNK_BYTES})

    def room_kept(self, page: str) -> int:
        """The room every unfinished resumable upload of the writer still needs, on every server's
        folder of it (they share its disk)."""
        total = 0
        for server in self.servers().servers:
            files = paths_of(self.config, server.id)
            total += resumable.reserved(files.packs if page == "packs" else files.imports)
        return total

    def resume_chunk(self, page: str, folder: Path, suffix: str, ticket: resumable.Ticket) -> Response:
        """A chunk at its offset (X-Upload-Offset, the bytes the partial file has: else its offset),
        at most resumable.CHUNK_BYTES and never beyond the file's size, kept only when its SHA-256
        is X-Chunk-Sha256's, while the disk keeps its room."""
        length = request.content_length or 0
        offset_text, expected = request.headers.get("X-Upload-Offset", ""), request.headers.get("X-Chunk-Sha256", "")
        kind = request.headers.get("Content-Type", "").split(";")[0].strip().lower()
        if kind != "application/octet-stream" or not 0 < length <= resumable.CHUNK_BYTES:
            raise resumable.ResumeRefused("resume_chunk")
        if not (re.fullmatch(r"[0-9]{1,15}", offset_text) and resumable.HEX64.fullmatch(expected)):
            raise resumable.ResumeRefused("resume_chunk")
        with resumable.opened(folder, ticket, suffix) as file:
            offset = resumable.offset_of(file)
            if int(offset_text) != offset:
                drain()
                raise resumable.ResumeOffset(offset)
            if offset + length > ticket.size:
                raise resumable.ResumeRefused("resume_chunk")
            if packs.free_bytes(folder) - self.room_kept(page) < self.config.min_free:
                raise packs.PackRefused("space")
            try:
                done = resumable.append(file, length, expected, read)
            except resumable.ResumeRefused:
                drain()
                raise resumable.ResumeOffset(offset)  # pylint: disable=raise-missing-from  # the answer is the offset
        return answer_json(200, {"offset": done})

    def resume_finish(  # pylint: disable=too-many-arguments,too-many-positional-arguments
        self, here: Here, page: str, folder: Path, suffix: str, ticket: resumable.Ticket
    ) -> Response:
        """The whole file: its size the ticket's, its first bytes the ticket's head (the file
        begun is the one finished), the person still allowed, then placed as a one-form upload is
        (packs.place_file, imports.place_file with its request)."""
        with resumable.opened(folder, ticket, suffix) as file:
            offset = resumable.offset_of(file)
            if offset != ticket.size:
                raise resumable.ResumeOffset(offset)
            if resumable.digest_range(file, 0, min(ticket.size, resumable.HEAD_BYTES)) != ticket.head:
                raise resumable.ResumeRefused("resume_mismatch")
            self.still_open(here, UPLOAD_PERMISSIONS[page])
            path = resumable.path_of(folder, ticket, suffix)
            if page == "packs":
                packs.place_file(folder, path, ticket.name)
                return answer_json(200, {"next": f"{here.server.href(page)}?m=uploaded"})
            kind = imports.kind_of(ticket.name)
            if not imports.sniffed_kind(path, kind):
                raise packs.PackRefused("import_archive")
            now = self.clock()
            import_id = imports.new_id(now)
            request_data = {
                "id": import_id,
                "server": here.server.id,
                "instance": here.server.instance,
                "archive": import_id + imports.SUFFIXES[kind],
                "format": kind,
                "name": ticket.name,
                "size": ticket.size,
                "parts": ["map", *ticket.parts],
                "player": ticket.player,
                "by": here.user,
                "created": imports.stamp(now),
            }
            # The imports not finished counted and this one placed under the folder's lock: two
            # uploads finished at once never make more than WAITING_MAX.
            with packs.locked(folder):
                if imports.waiting(folder, self.paths(here).import_status) >= imports.WAITING_MAX:
                    raise packs.PackRefused("import_waiting")
                imports.place_file(folder, path, import_id, request_data)
        return answer_json(200, {"next": f"{here.server.href(page)}?m=import_uploaded"})

    def multipart(  # pylint: disable=too-many-return-statements  # one per check
        self, page: str, limit: int, work: Callable[[Here, bytes], Response]
    ) -> Response:
        """An upload's checks before its body is read (who, from where, the server its address
        names, a form with a boundary, its size), then work on its boundary, one upload at a
        time: read as it arrives, the token before the file."""
        if not self.member():
            return self.page_error(403, "forbidden")
        if not same_site(browser()):
            return plain(403, "refused\n")
        kind, options = parse_options_header(request.headers.get("Content-Type", ""))
        boundary = options.get("boundary", "")
        if kind.lower() != "multipart/form-data" or not BOUNDARY.fullmatch(boundary):
            return plain(415, "unsupported media type\n")
        if (request.content_length or 0) > limit + UPLOAD_OVERHEAD:
            return self.page_error(413, "m_large")
        here = self.target(request.args.to_dict(), page, UPLOAD_PERMISSIONS[page])
        if isinstance(here, Response):
            if here.status_code == 303:
                drain()
            return here
        # One upload at a time: the free space is checked for it alone.
        if not self.uploading.acquire(blocking=False):  # pylint: disable=consider-using-with  # released below
            drain()
            return back(here, page, "busy")
        try:
            return work(here, boundary.encode("ascii"))
        finally:
            self.uploading.release()

    def upload(self, here: Here, boundary: bytes) -> Response:
        """post_upload's work, one at a time."""
        now = self.clock()
        folder = self.paths(here).packs
        packs.remove_stale(folder, now)
        resumable.remove_stale(folder, now, packs.SUFFIX)
        if packs.free_bytes(folder) - self.room_kept("packs") - (request.content_length or 0) < self.config.min_free:
            drain()
            return back(here, "packs", "space")

        def open_pack(name: str) -> Sink:
            if not packs.UPLOAD_NAME.fullmatch(name):
                raise packs.PackRefused("filename")
            return packs.Incoming(folder, self.config.max_upload)

        form = Upload(PURPOSE_PACKS, open_pack, "nofile")

        def place() -> None:
            cast(packs.Incoming, form.sinks[0]).place(form.name)

        return self.received(here, "packs", boundary, now, form, place)

    def import_upload(self, here: Here, boundary: bytes) -> Response:
        """post_import's work, one at a time: the archive and the parts chosen, then the request
        beside it. Refused while WAITING_MAX of the server's imports are not finished."""
        now = self.clock()
        files = self.paths(here)
        folder, status_file = files.imports, files.import_status
        imports.remove_stale(folder, now)
        resumable.remove_stale(folder, now, "")
        if not imports.has_room(
            folder, (request.content_length or 0) + resumable.reserved(folder), self.config.min_free
        ):
            drain()
            return back(here, "import", "space")
        if imports.waiting(folder, status_file) >= imports.WAITING_MAX:
            drain()
            return back(here, "import", "import_waiting")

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
                "server": here.server.id,
                "instance": here.server.instance,
                "archive": import_id + imports.SUFFIXES[archive.kind],
                "format": archive.kind,
                "name": form.name,
                "size": archive.size,
                "parts": ["map", *(part for part in imports.PARTS if part in chosen)],
                "player": player,
                "by": here.user,
                "created": imports.stamp(now),
            }
            with packs.locked(folder):
                if imports.waiting(folder, status_file) >= imports.WAITING_MAX:
                    raise imports.ImportRefused("import_waiting")
                archive.place(import_id, request_data)

        return self.received(here, "import", boundary, now, form, place)

    def still_open(self, here: Here, permission: str) -> None:
        """PackRefused unless requests may still be made for the server (an upload's, after its
        body: the portal not read-only meanwhile, the server still active, of that instance, the
        person still holding the permission)."""
        again = self.here(here.server.id)
        if again is None or again.server.instance != here.server.instance:
            raise packs.PackRefused("stale_instance")
        # The person's permission again too: a grant taken back during a long upload counts.
        if permission not in again.can:
            raise packs.PackRefused("upload_refused")
        if not again.writable:
            raise packs.PackRefused("read_only")
        if not again.server.active:
            raise packs.PackRefused("server_unavailable")

    def received(  # pylint: disable=too-many-arguments,too-many-positional-arguments  # an upload's parts
        self, here: Here, page: str, boundary: bytes, now: float, form: Upload, place: Callable[[], None]
    ) -> Response:
        """Reads the form, then places its file; whatever goes wrong, nothing of it stays."""
        placed = False
        try:
            self.receive(boundary, now, form)
            self.still_open(here, UPLOAD_PERMISSIONS[page])
            place()
            placed = True
        except packs.PackRefused as refusal_key:
            drain()
            return back(here, page, str(refusal_key))
        except BodyError:
            return plain(400, "bad request\n")
        finally:
            if not placed:
                for sink in form.sinks:
                    sink.discard()
        return back(here, page, {"packs": "uploaded", "options": "icon_saved"}.get(page, "import_uploaded"))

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
                    token_ok = token_valid(self.config.secret, form.purpose, who().user or "", text, now)
                    part = ""
            elif isinstance(event, Data) and part.startswith("field:"):
                value = (value + event.data)[: FIELD_MAX + 1]
                if not event.more_data:
                    if len(value) <= FIELD_MAX:
                        form.values.setdefault(part[6:], []).append(value.decode("utf-8", "replace"))
                    part = ""
        if not form.sinks:
            raise packs.PackRefused(form.nofile if token_ok else "token")


def software_offers(every: servers.Servers) -> dict[str, servers.Offer]:
    """The host's offers of software and versions, by software."""
    return {name: every.offer(name) for name in servers.SOFTWARE}


def software_choice(form: dict[str, str], every: servers.Servers) -> tuple[str, str] | str:
    """A form's software and Minecraft version (its "choice", "<software>:<version>" from the
    picker, else its "software" and "version"), one the host offers: vanilla "" (the newest, only
    while the host lists no versions) or one of its versions, Paper and Purpur one of theirs; else
    the message key (vanilla_bad: no such software or no version field; version_not_offered)."""
    if "choice" in form:
        name, colon, version = form["choice"].partition(":")
        if not colon:
            return "vanilla_bad"
    elif "version" in form:
        name, version = form.get("software", "vanilla"), form["version"]
    else:
        return "vanilla_bad"
    if name not in servers.SOFTWARE:
        return "vanilla_bad"
    listed = every.offer(name).versions
    # "" (the newest) only while the host lists no versions: else the picker names one, which is
    # checked against the world.
    if version in listed or (name == "vanilla" and version == "" and not listed):
        return name, version
    return "version_not_offered"


def provider_of(form: dict[str, str]) -> str:
    """A form's provider's name when it is a preset's (oauth2.PRESETS), else ""."""
    name = form.get("provider", "")
    return name if name in oauth2.PRESETS else ""


def form_list(name: str) -> list[str]:
    """Every value a form read by Portal.form gave for a field (a set of checkboxes)."""
    found: Any = g.get("form_lists", {})
    return [str(value) for value in cast(dict[str, list[str]], found).get(name, [])]


def set_cookie(response: Response, name: str, value: str, seconds: int) -> None:
    """A cookie of the portal's own sign-in: __Host- (Secure, Path=/, no Domain), HttpOnly,
    SameSite=Lax (sent on the issuer's redirect back and on links, never on another site's POST)."""
    response.set_cookie(name, value, max_age=seconds, path="/", secure=True, httponly=True, samesite="Lax")


def client() -> str:
    """Who asks, for the front page's limit: the proxy's X-Real-Ip (the address the proxy was
    reached from, a visitor's own copy replaced) when it is an IP address, else the peer's."""
    try:
        return str(ipaddress.ip_address(request.headers.get("X-Real-Ip", "").strip()))
    except ValueError:
        return request.remote_addr or ""


def at_console(answer: Response) -> Response:
    """A console form's answer: to the log page's console card (#h-console), so its answer and the
    form are in view."""
    if answer.headers.get("Location", "").startswith("/s/"):
        answer.headers["Location"] += "#h-console"
    return answer


def back(here: Here, page: str, key: str, request_id: str = "") -> Response:
    """A form's answer: 303 to the server's page with the message key (both checked: a listed
    server's id, a fixed key) and the control request it left (&c=, its id), when one."""
    return see_other(f"{here.server.href(page)}?m={key}" + (f"&c={request_id}" if request_id else ""))


def waiting(outcome: ui.Outcome | None, changes: Sequence[servers.Lifecycle] = ()) -> bool:
    """Whether a page shows a lifecycle request the host has not answered yet: the one its form
    just made (outcome: not seen, waiting or under way) or one of its list (changes)."""
    states = ("unseen", "queued", "running")
    return (outcome is not None and outcome.state in states) or any(item.state in states for item in changes)


def lifecycle_watch(
    changes: Sequence[servers.Lifecycle], every: servers.Servers, server_id: str = ""
) -> dict[str, str]:
    """The lifecycle requests a page shows (changes) and the one its form just made (?r=; not
    reported yet: "") as watched states (/progress's lifecycle-<id>); a request of another
    server than server_id (when given) is not watched: the page tells nothing of it."""
    watch = {f"lifecycle-{item.id}": item.state for item in changes}
    asked = request.args.get("r", "")
    found = next((item for item in every.requests if item.id == asked), None)
    if servers.REQUEST_ID.fullmatch(asked) and (found is None or not server_id or found.server == server_id):
        watch.setdefault(f"lifecycle-{asked}", found.state if found else "")
    return watch


def join_state(states: list[signup.Json], user: str) -> str:
    """The person's own sign-up requests of a server as a watched state (the join page,
    /progress): a digest of their ids and states, nobody's name."""
    listed = ",".join(
        f"{item.get('id', '')}={item.get('status', '')}" for item in states if item.get("requested_by") == user
    )
    return hashlib.sha256(listed.encode()).hexdigest()[:12] if listed else "none"


def requests_state(status: control.Status) -> str:
    """The host's list of a server's control requests as a watched state (the server and backups
    pages, /progress): a digest of their ids and states, so a request the host takes, finishes or
    lists (also one made elsewhere) reloads the pages that show the list or its sent request."""
    listed = ",".join(f"{item.id}={item.state}" for item in status.requests)
    return hashlib.sha256(listed.encode()).hexdigest()[:12] if listed else "none"


# pylint: disable-next=too-many-arguments,too-many-positional-arguments  # a server's parts and the time
def server_watch(
    server: servers.Server, status: control.Status, failures: list[ui.Op], every: servers.Servers, now: float
) -> dict[str, str]:
    """A server's watched states as its page shows them and /progress reports them: its registry
    and game state, what ended badly, its control requests, how many play on it (a number,
    nobody's name) and when it goes to sleep (the minutes left: the page shown again each
    minute), so a change made anywhere (the game, the host, another person) shows."""
    sleep = sleep_shown(every, server.id, status, now)
    return {
        f"server-{server.id}": f"{server.state}/{status.state}",
        f"failures-{server.id}": failure_state(failures),
        f"requests-{server.id}": requests_state(status),
        f"players-{server.id}": str(len(status.players)),
        f"sleep-{server.id}": f"{sleep.at}/{sleep.minutes}/{sleep.awake_until}" if sleep else "none",
    }


def sleep_at(every: servers.Servers, server_id: str, status: control.Status) -> float:
    """When the server, online and empty, goes to sleep (seconds; 0 not known): the host's
    sleeps_at, else its empty_since (the control status's, else servers-status' for the server
    that runs) plus sleep_minutes."""
    if status.sleeps_at:
        return control.parse_time(status.sleeps_at)
    empty = status.empty_since or (
        every.empty_since if every.running == server_id and every.running_players == 0 else ""
    )
    if empty and status.sleep_minutes and control.parse_time(empty):
        return control.parse_time(empty) + status.sleep_minutes * 60
    return 0.0


def sleep_shown(every: servers.Servers, server_id: str, status: control.Status, now: float) -> ui.Sleep | None:
    """When the server goes to sleep as its page shows it (sleep_at), with the minutes left and
    until when a keep-awake holds it; None while someone plays, it does not run, the status is
    old or the time is not known."""
    if status.state != "online" or status.players or status.stale:
        return None
    at = sleep_at(every, server_id, status)
    if not at:
        return None
    awake = control.parse_time(status.awake_until) if status.awake_until else 0.0
    return ui.Sleep(
        at=ui.clock(at),
        minutes=max(0, math.ceil((at - now) / 60)),
        awake_until=ui.clock(awake) if awake > now else "",
        at_time=at,
        awake_time=awake if awake > now else 0.0,
    )


def failure_state(failures: list[ui.Op]) -> str:
    """What ended badly on a server as a watched state (the server page and /progress): its keys,
    so a failure that came between two polls reloads the page that would show it."""
    return ",".join(sorted(item.key for item in failures)) or "none"


def answer_json(status: int, body: dict[str, Any]) -> Response:
    """A resumable upload's answer (portal.js reads it)."""
    return Response(json.dumps(body, separators=(",", ":")), status, content_type="application/json")


def read_json_body() -> dict[str, Any]:
    """A small JSON object as a body (a resumable upload's start, at most BODY_MAX bytes, its
    Content-Type application/json); BodyError otherwise."""
    kind = request.headers.get("Content-Type", "").split(";")[0].strip().lower()
    length = request.content_length or 0
    if kind != "application/json" or not 0 < length <= BODY_MAX:
        raise BodyError("no JSON form")
    data = b""
    while len(data) < length:
        chunk = read(length - len(data))
        if not chunk:
            raise BodyError("cut short")
        data += chunk
    try:
        found: Any = json.loads(data)
    except ValueError as error:
        raise BodyError("no JSON") from error
    if not isinstance(found, dict):
        raise BodyError("no JSON object")
    return cast(dict[str, Any], found)


def upload_query(server: servers.Server) -> str:
    """An upload's address's query: the server and its instance (checked before the body is read)."""
    return urllib.parse.urlencode({"server": server.id, "instance": server.instance})


def attachment(opened: tuple[BinaryIO, int], name: str, kind: str) -> Response:
    """A file opened for its download (a pack, a backup): an attachment under its name (a
    fallback of safe characters, and the name itself encoded), streamed; one byte range of it
    (Range, 206) when asked for by a GET and the file is the one the range was for (If-Range: its
    ETag, the file's identity, size and time to the nanosecond), so a browser resumes a download
    cut short; 416 for a range beyond it."""
    file, length = opened
    fallback = re.sub(r"[^A-Za-z0-9 ._+-]", "_", name)
    disposition = f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{urllib.parse.quote(name, safe='')}"
    info = os.fstat(file.fileno())
    tag = f'"{info.st_dev:x}-{info.st_ino:x}-{info.st_size:x}-{info.st_mtime_ns:x}"'
    headers = {
        "Content-Disposition": disposition,
        "Accept-Ranges": "bytes",
        "ETag": tag,
        "Last-Modified": http_date(int(info.st_mtime)),
    }
    start, size, status = 0, length, 200
    bounds = asked_range(length, tag)
    if bounds == (-1, -1):
        file.close()
        return Response(b"", 416, {"Content-Range": f"bytes */{length}", "Accept-Ranges": "bytes"})
    if bounds is not None:
        start, size, status = bounds[0], bounds[1] - bounds[0], 206
        headers["Content-Range"] = f"bytes {start}-{bounds[1] - 1}/{length}"
        file.seek(start)
    headers["Content-Length"] = str(size)
    return Response(stream(file, size), status, headers, content_type=kind, direct_passthrough=True)


def asked_range(length: int, tag: str) -> tuple[int, int] | None:
    """The one byte range a GET of a download asks for (Range: bytes, a single range) as (start,
    end), when it is for this file (If-Range none, or the file's ETag, tag: a date is no strong
    validator, so it gets the whole file); None for the whole file; (-1, -1) for a range beyond
    its length. A suffix longer than the file is the whole file (206)."""
    if request.method != "GET":
        return None
    wanted = parse_range_header(request.headers.get("Range"))
    condition = request.headers.get("If-Range")
    if wanted is None or wanted.units != "bytes" or len(wanted.ranges) != 1:
        return None
    if condition is not None and condition.strip() != tag:
        return None
    first, last = wanted.ranges[0]
    if first < 0 and last is None and length > 0:
        return (max(0, length + first), length)
    bounds = wanted.range_for_length(length)
    return (-1, -1) if bounds is None else bounds


def stream(file: BinaryIO, size: int) -> Iterator[bytes]:
    """size bytes of a file in chunks, closed at the end, within a deadline the size's (at least
    DOWNLOAD_SECONDS, else the time it takes at DOWNLOAD_RATE): a slow reader of a large backup
    is not cut off, one that stalls gives its connection back (SOCKET_SECONDS)."""
    deadline = time.monotonic() + download_seconds(size)
    left = size
    with file:
        while left > 0 and (chunk := file.read(min(CHUNK, left))) and time.monotonic() < deadline:
            left -= len(chunk)
            yield chunk


def download_seconds(size: int) -> float:
    """The time a download of size bytes may take (README, Downloads)."""
    return max(float(DOWNLOAD_SECONDS), size / DOWNLOAD_RATE)


def moved(location: str) -> Response:
    """An address of before, for good (301)."""
    return cast(Response, redirect(location, 301))


def legacy(page: str) -> Callable[..., Response]:
    """A single server's page of before (0.4): main's, for good; /server?server=<id> that server's."""

    def answer(**_: str) -> Response:
        server_id = request.args.get("server", servers.MAIN) if page == "" else servers.MAIN
        server_id = server_id if servers.ID.fullmatch(server_id) else servers.MAIN
        return moved(servers.Server(server_id).href(page))

    return answer


def legacy_file(page: str) -> Callable[..., Response]:
    """A download's address of before (/packs/<name>, /backups/<name>): main's, for good."""

    def answer(name: str) -> Response:
        return moved(servers.Server(servers.MAIN).href(f"{page}/{urllib.parse.quote(name, safe='')}"))

    return answer


def create_app(  # pylint: disable=too-many-locals,too-many-statements,too-many-branches  # its handlers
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

    def paged(key: str, total: int, **more: Any) -> pages.Pages:
        """A long list's pages for the request shown (pager.html)."""
        return pages.Pages.of(request.args, request.path, key, total, **more)

    # The helpers every template may call (ui's; the texts come as t).
    helpers: dict[str, Any] = {
        "scene": ui.scene_state,
        "state_icon": ui.server_state_icon,
        "badge_icon": ui.badge_icon,
        "start_key": ui.start_key,
        "face": ui.face,
        "xp": ui.xp_class,
        "done": ui.DONE,
        "size": ui.size,
        "memory": ui.memory,
        "tier_text": ui.tier_text,
        "when": ui.time_tag,
        "fold_above": ui.FOLD_ABOVE,
        "paged": paged,
        "folder_key": pages.folder_key,
        "lifecycle_message": ui.lifecycle_message,
    }
    cast(dict[str, Any], app.jinja_env.globals).update(helpers)
    static = pathlib.Path(__file__).parent / "static"
    style = (static / "portal.css").read_bytes()
    script = (static / "portal.js").read_bytes()
    font = (static / "fonts" / "PixelifySans.woff2").read_bytes()
    inner = app.wsgi_app

    def trimmed(environ: dict[str, Any], start_response: Any) -> Any:
        # /join/ is /join, /s/main/ is /s/main: the paths are matched without a trailing slash.
        environ["PATH_INFO"] = str(environ.get("PATH_INFO", "")).rstrip("/") or "/"
        return inner(environ, start_response)

    app.wsgi_app = trimmed  # type: ignore[method-assign]

    def route(path: str, endpoint: str, func: Callable[..., Response], methods: tuple[str, ...] = ("GET",)) -> None:
        app.add_url_rule(path, endpoint, func, methods=list(methods), provide_automatic_options=False)

    if config.mode == "engine":
        # The docker backend's engine: no page, its health its rounds' (server.py starts them).
        worker = engine.Engine(config, engine.DockerRuntime(config.docker_url, config.docker_prefix), clock)
        app.extensions["engine"] = worker
        route("/healthz", "healthz", lambda: plain(200, "ok\n") if worker.healthy() else plain(503, "stuck\n"))
    else:
        route("/healthz", "healthz", lambda: plain(200, "ok\n"))
    if config.mode == "live":
        route("/live", "live", portal.live_stream)
    for path in (*WRITER_PATHS, *LIFECYCLE_PATHS):
        route(path, path, functools.partial(portal.writer, path), ("GET", "POST"))
    if view and portal.client is not None:
        # The issuer's configuration and keys fetched once the worker serves (server.py), so the
        # first sign-in after a start does not wait for them.
        app.extensions["warm"] = portal.client.warm
    if view:
        route("/", "front_page", portal.front_page)
        route("/servers", "servers_page", portal.servers_page)
        route("/signin", "signin", portal.signin)
        if config.auth_mode == "oidc":
            route("/auth/callback", "callback", portal.callback)
            route("/signout", "signout", portal.signout, ("POST",))
        if config.auth_mode == "oidc" and portal.party is not None:
            passkey_script = (static / "passkey.js").read_bytes()
            route("/signin/oidc", "signin_oidc", portal.signin)
            route("/signin/passkey", "signin_passkey", portal.post_signin_passkey, ("POST",))
            route("/signin/password", "signin_password", portal.post_signin_password, ("POST",))
            route("/signin/totp", "signin_totp", portal.post_signin_totp, ("POST",))
            route("/signin/email", "signin_email", portal.post_signin_email, ("POST",))
            route("/invite/password", "invite_password", portal.post_invite_password, ("POST",))
            for path, purpose in (("/signin/link", "signin"), ("/email/verify", "verify")):
                route(path, path, functools.partial(portal.link, purpose), ("GET", "POST"))
            route("/profile/totp", "profile_totp_setup", portal.totp_setup)
            route("/profile/provider", "profile_provider", portal.oauth_unlink, ("POST",))
            for name in portal.providers:
                route(
                    f"/auth/{name}/start",
                    f"oauth_start_{name}",
                    functools.partial(portal.oauth_signin, name),
                    ("GET", "POST"),
                )
                route(
                    f"/auth/{name}/callback", f"oauth_callback_{name}", functools.partial(portal.oauth_callback, name)
                )
                route(f"/auth/{name}/link", f"oauth_link_{name}", functools.partial(portal.oauth_link, name), ("POST",))
            for action in ("password", "totp", "email", "resend"):
                route(
                    f"/profile/{action}", f"profile_{action}", functools.partial(portal.post_methods, action), ("POST",)
                )
            route(
                "/invite",
                "invite",
                lambda: portal.post_invite() if request.method == "POST" else portal.invite_page(),
                ("GET", "POST"),
            )
            route(
                "/accounts",
                "accounts",
                lambda: portal.post_accounts() if request.method == "POST" else portal.accounts_page(),
                ("GET", "POST"),
            )
            route(
                PASSKEY_SCRIPT,
                "passkey_script",
                lambda: Response(passkey_script, 200, STYLE_HEADERS, content_type="text/javascript"),
            )
        route("/s", "switch", portal.switch)
        route("/progress", "progress", portal.progress)
        route("/s/<server_id>", "server_page", portal.server_page)
        route("/s/<server_id>/packs", "pack_page", portal.pack_page)
        route("/s/<server_id>/packs/<name>", "download", portal.download)
        route("/s/<server_id>/join", "join_page", portal.join_page)
        route("/s/<server_id>/import", "import_page", portal.import_page)
        route("/s/<server_id>/backups", "backups_page", portal.backups_page)
        route("/s/<server_id>/backups/<name>", "backup_download", portal.backup_download)
        route("/s/<server_id>/access", "access_page", portal.access_page)
        route("/s/<server_id>/options", "options_page", portal.options_page)
        route("/s/<server_id>/mods", "mods_page", portal.mods_page)
        route("/s/<server_id>/resourcepack", "resourcepack_page", portal.resourcepack_page)
        route("/s/<server_id>/usage", "usage_part", portal.usage_part)
        route("/s/<server_id>/log", "log_page", portal.log_page)
        route("/s/<server_id>/files", "files_page", portal.files_page)
        route("/s/<server_id>/files/<path:path>", "file_page", portal.files_page)
        route("/s/<server_id>/log/part", "log_part", portal.log_part)
        route("/s/<server_id>/log.txt", "log_download", portal.log_download)
        route("/s/<server_id>/log/share", "log_share", portal.post_share, ("POST",))
        route("/s/<server_id>/icon.png", "server_icon", portal.server_icon)
        route("/profile/notify", "profile_notify", portal.post_notify, ("POST",))
        route("/s/<server_id>/console", "console_part", portal.console_part)
        route("/s/<server_id>/mods/<project>", "mod_page", portal.mod_page)
        route("/s/<server_id>/resourcepack/<project>", "resourcepack_project_page", portal.resourcepack_project_page)
        route("/s/<server_id>/modpacks", "modpacks_page", portal.modpacks_page)
        route("/s/<server_id>/modpacks/<project>", "modpack_page", portal.modpack_page)
        route("/new", "new_page", portal.new_page)
        route("/roles", "roles_page", portal.roles_page)
        route("/roles/grant", "role_grant", functools.partial(portal.post_role, "grant"), ("POST",))
        route("/roles/revoke", "role_revoke", functools.partial(portal.post_role, "revoke"), ("POST",))
        route("/deleted", "deleted_page", portal.deleted_page)
        route(
            "/profile",
            "profile",
            lambda: portal.post_profile() if request.method == "POST" else portal.profile_page(),
            ("GET", "POST"),
        )
        route("/icon", "icon", portal.icon)
        route("/p/<name>", "public_pack", portal.pack_download)
        route("/favicon.ico", "favicon", portal.icon)
        route("/static/portal.css", "style", lambda: Response(style, 200, STYLE_HEADERS, content_type="text/css"))
        route(SCRIPT_PATH, "script", functools.partial(portal.script, script))
        route(FONT_PATH, "font", lambda: Response(font, 200, FONT_HEADERS, content_type="font/woff2"))
        join = legacy("join")
        route("/join", "join", lambda: portal.post_request() if request.method == "POST" else join(), ("GET", "POST"))
        for old, page in LEGACY.items():
            if old != "/join":
                route(old, old, legacy(page))
        route("/packs/<name>", "/packs/", legacy_file("packs"))
        route("/backups/<name>", "/backups/", legacy_file("backups"))
        for old in ("/files", "/download"):
            route(old, old, legacy("packs"))
            route(old + "/<path:_rest>", old + "/", legacy("packs"))

    @app.before_request
    def identity() -> Response | None:
        # A Remote-User that cannot be used is no person: refused everywhere but the open paths.
        if not is_open(request.path) and who().user is None:
            return portal.page_error(403, "m_user")
        # The portal's own sign-in: a page asked for without a session leads to it (view's pages).
        if (
            portal.client is not None
            and request.method in ("GET", "HEAD")
            and not is_open(request.path)
            and request.path not in SIGN_IN_PATHS | portal.open_sign_in
            and not who().user
        ):
            return see_other("/signin")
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

    @app.errorhandler(servers.UpdatePending)
    def update_pending(_: servers.UpdatePending) -> Response:
        return portal.page_error(503, "update_pending")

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
