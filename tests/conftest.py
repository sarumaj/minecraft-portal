"""Shared fixtures: the six modes on one set of folders, as the containers mount them (a folder
per function, in each a folder per server: main and creative), the host's servers-status and the
host's people.json, and requests made through Flask's test client at a fixed time."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import io
import json
import pathlib
import re
import urllib.parse
import zipfile
from typing import Any, cast

import pytest
from flask import Flask
from werkzeug.datastructures import Headers

from minecraft_portal import app as portal
from minecraft_portal import signup
from minecraft_portal.config import Config
from minecraft_portal.imports import stamp
from minecraft_portal.security import make_token

NOW = 1_797_242_400.0
SECRET = b"0123456789abcdef0123456789abcdef-test"
HOST = "mc.example.org"
# The two servers the host reports: main (today's, owned by oscar, the host's own: "kind": "role")
# and creative (oscar's too, managed by milo, self-service: "kind": "panel"), each with its instance.
INSTANCES = {"main": "0123456789abcdef0123456789abcdef", "creative": "fedcba9876543210fedcba9876543210"}
# The per-function folders, each with a folder per server (the host makes those).
PER_SERVER = ("requests", "decisions", "status", "packs", "applied", "imports", "import-status", "backups")


def keep_fresh(status_file: pathlib.Path, now: float) -> None:
    """A servers-status written without a time of its own (servers_status's now None) as of now,
    as the host's job keeps it: fresh at every test's time."""
    try:
        content = json.loads(status_file.read_text())
    except OSError, ValueError:
        return
    if isinstance(content, dict) and cast(dict[str, Any], content).get("test_fresh"):
        status_file.write_text(json.dumps(cast(dict[str, Any], content) | {"updated": stamp(now)}))


def servers_status(root: pathlib.Path, now: float | None = None, **servers: Any) -> dict[str, Any]:
    """The host's servers-status (written, as of now; None: as of every request's time, as the
    host keeps it fresh): main and creative active, changed by servers (an id to its entry's
    changes, or None to leave it out)."""
    entries: dict[str, Any] = {
        "main": {
            "instance": INSTANCES["main"],
            "title": "Minecraft",
            "address": "main.minecraft.example.org",
            "aliases": ["minecraft.example.org"],
            "kind": "role",
            "state": "active",
            "tier": "medium",
            "owner": "oscar",
            "managers": [],
            "stale_grants": [],
        },
        "creative": {
            "instance": INSTANCES["creative"],
            "title": "Creative",
            "address": "creative.minecraft.example.org",
            "kind": "panel",
            "state": "active",
            "tier": "small",
            "owner": "oscar",
            "managers": ["milo"],
            "stale_grants": [],
        },
    }
    for server_id, changes in servers.items():
        if changes is None:
            entries.pop(server_id, None)
        else:
            entries[server_id] = entries.get(server_id, {}) | changes
    content: dict[str, Any] = {
        "v": 1,
        "updated": stamp(NOW if now is None else now),
        "running": None,
        "servers": entries,
        "deleted": {},
        "requests": {},
    }
    if now is None:
        content["test_fresh"] = True
    (root / "servers-status" / "status.json").write_text(json.dumps(content))
    return content


# The people as the host writes them: alice's and milo's Minecraft names are always admitted
# (RESERVED: so they are on main's whitelist, and on no other server's); milo is
# family alone (creative's manager).
PEOPLE = {
    "oscar": {"groups": ["family", "maintainers"]},
    "alice": {"groups": ["family"], "minecraft": ["Steve"]},
    "milo": {"groups": ["family"], "minecraft": ["Alex"]},
}


def people(root: pathlib.Path, found: dict[str, Any] | None = None) -> None:
    """The host's people.json (written)."""
    (root / "people" / "people.json").write_text(json.dumps({"v": 1, "people": PEOPLE if found is None else found}))


@dataclasses.dataclass
class Reply:
    """An answer as the tests read it: status, headers (any case), the whole body."""

    status: int
    headers: Headers
    body: bytes


def handle(  # pylint: disable=too-many-arguments,too-many-positional-arguments  # a request's parts
    app: Flask,
    method: str,
    target: str,
    headers: dict[str, str] | None = None,
    body: bytes = b"",
    now: float = NOW,
    length: int | None = None,
) -> Reply:
    """A request through Flask's test client at the time now; length: a Content-Length other
    than the body's (a body cut short)."""
    routes = cast(portal.Portal, app.extensions["portal"])
    routes.clock = lambda: now
    keep_fresh(routes.config.servers_status_file, now)
    overrides = {} if length is None else {"CONTENT_LENGTH": str(length)}
    # No cookie jar: a test sends the cookies it means (the Cookie header) and reads Set-Cookie.
    response = app.test_client(use_cookies=False).open(
        target, method=method, headers=dict(headers or {}), data=body, environ_overrides=overrides
    )
    return Reply(response.status_code, response.headers, response.get_data())


@dataclasses.dataclass
class Portal:
    """The six modes on the same folders."""

    root: pathlib.Path
    view: Flask
    decide: Flask
    packs: Flask
    imports: Flask
    control: Flask
    servers: Flask

    @property
    def packs_dir(self) -> pathlib.Path:
        return self.root / "packs" / "main"

    def folder(self, function: str, server: str = "main") -> pathlib.Path:
        """A server's folder of a function (requests, packs, imports, ...)."""
        return self.root / function / server

    def by_path(self, method: str, path: str) -> Flask:
        """The mode the proxy sends a request to."""
        if method == "POST" and path == "/join/decide":
            return self.decide
        if method == "POST" and path in (
            "/packs/upload",
            "/packs/delete",
            "/packs/software",
            "/packs/modrinth",
            "/packs/icon",
        ):
            return self.packs
        if method == "POST" and path in ("/import/upload", "/import/cancel"):
            return self.imports
        if method == "POST" and path in CONTROL_PATHS:
            return self.control
        if method == "POST" and path in LIFECYCLE_PATHS:
            return self.servers
        return self.view

    def get(self, target: str, headers: dict[str, str] | None = None, now: float = NOW) -> Reply:
        return handle(self.by_path("GET", target.split("?")[0]), "GET", target, headers, now=now)

    def post(  # pylint: disable=too-many-arguments  # a form's parts
        self,
        path: str,
        headers: dict[str, str],
        now: float = NOW,
        purpose: str | None = None,
        server: str | None = "main",
        **form: str,
    ) -> Reply:
        """A form's POST with the person's token for the path's form (unless form has one), for
        the server (its id and instance, unless form has them; None: neither)."""
        purpose = purpose or PURPOSES.get(path.split("?")[0], "packs")
        form.setdefault("token", make_token(SECRET, purpose, headers.get("remote-user", ""), now))
        if server is not None:
            form.setdefault("server", server)
            form.setdefault("instance", INSTANCES.get(server, ""))
        body = urllib.parse.urlencode(form).encode()
        all_headers = {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin"} | headers
        return handle(self.by_path("POST", path.split("?")[0]), "POST", path, all_headers, body, now)

    def upload(  # pylint: disable=too-many-arguments,too-many-positional-arguments  # the form's parts
        self,
        headers: dict[str, str],
        filename: str,
        content: bytes,
        now: float = NOW,
        token: str | None = None,
        server: str = "main",
    ) -> Reply:
        """An upload as a browser sends it, for the server (its address's query): the token
        first, then the file."""
        token = token if token is not None else make_token(SECRET, "packs", headers.get("remote-user", ""), now)
        body, kind = multipart([("token", None, token.encode())], [("file", filename, content)])
        all_headers = {"content-type": kind, "sec-fetch-site": "same-origin"} | headers
        return handle(self.packs, "POST", upload_path("/packs/upload", server), all_headers, body, now)

    def import_upload(  # pylint: disable=too-many-arguments,too-many-positional-arguments  # the form's parts
        self,
        headers: dict[str, str],
        filename: str,
        content: bytes,
        parts: tuple[str, ...] = (),
        now: float = NOW,
        token: str | None = None,
        server: str = "main",
    ) -> Reply:
        """A world's upload as a browser sends it, for the server: the token, the parts chosen,
        then the file."""
        token = token if token is not None else make_token(SECRET, "import", headers.get("remote-user", ""), now)
        fields: list[tuple[str, str | None, bytes]] = [("token", None, token.encode())]
        fields += [("part", None, part.encode()) for part in parts]
        body, kind = multipart(fields, [("file", filename, content)])
        all_headers = {"content-type": kind, "sec-fetch-site": "same-origin"} | headers
        return handle(self.imports, "POST", upload_path("/import/upload", server), all_headers, body, now)

    def states(self, server: str = "main") -> list[dict[str, Any]]:
        files = portal.paths_of(routes_of(self.view).config, server)
        return signup.request_states(signup.read_requests(files.requests), signup.read_decisions(files.decisions))


def upload_path(path: str, server: str) -> str:
    """An upload's address for the server: its id and instance in the query."""
    return f"{path}?{urllib.parse.urlencode({'server': server, 'instance': INSTANCES.get(server, '')})}"


# The control mode's paths (the proxy sends their POSTs there) and each form's token purpose.
CONTROL_PATHS = (
    "/server/start",
    "/server/stop",
    "/server/restart",
    "/server/settings",
    "/server/players",
    "/backups/create",
    "/backups/restore",
    "/server/mods",
    "/server/console",
    "/server/world",
    "/server/files",
)
# The servers mode's paths, each form's token purpose servers-<action>.
LIFECYCLE_PATHS = tuple(
    f"/servers/{action}"
    for action in ("create", "delete", "undelete", "grant", "revoke", "transfer", "tier", "title", "duplicate")
)
PURPOSES = {
    **{path: "servers-" + path.rsplit("/", 1)[1] for path in LIFECYCLE_PATHS},
    "/join": "request",
    "/join/decide": "decide",
    "/import/cancel": "import-cancel",
    "/server/start": "start",
    "/server/stop": "server",
    "/server/restart": "server",
    "/server/settings": "settings",
    "/server/players": "players",
    "/backups/create": "backups",
    "/backups/restore": "backups",
    "/server/mods": "mods",
    "/server/console": "console",
    "/server/files": "files",
    "/server/world": "world",
}


def routes_of(app: Flask) -> portal.Portal:
    """A mode's routes and configuration."""
    return cast(portal.Portal, app.extensions["portal"])


def multipart(
    fields: list[tuple[str, str | None, bytes]], files: list[tuple[str, str, bytes]] | None = None
) -> tuple[bytes, str]:
    """A multipart/form-data body and its Content-Type."""
    boundary = "----WebKitFormBoundaryX3abcDEF"
    out = b""
    for name, filename, value in [*fields, *(files or [])]:
        disposition = f'form-data; name="{name}"' + (f'; filename="{filename}"' if filename is not None else "")
        out += f"--{boundary}\r\nContent-Disposition: {disposition}\r\n".encode()
        if filename is not None:
            out += b"Content-Type: application/octet-stream\r\n"
        out += b"\r\n" + value + b"\r\n"
    out += f"--{boundary}--\r\n".encode()
    return out, f"multipart/form-data; boundary={boundary}"


def modpack(index: Any = None, extra: dict[str, bytes] | None = None) -> bytes:
    """A .mrpack: a zip with modrinth.index.json (Minecraft's by default) and extra files."""
    if index is None:
        index = cast(
            dict[str, Any],
            {
                "formatVersion": 1,
                "game": "minecraft",
                "versionId": "1.0.0",
                "name": "Family",
                "files": [{"path": "mods/sodium.jar", "hashes": {}, "downloads": [], "fileSize": 1}],
                "dependencies": {"minecraft": "1.21.11", "fabric-loader": "0.18.4"},
            },
        )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        if index is not False:
            archive.writestr("modrinth.index.json", index if isinstance(index, (bytes, str)) else json.dumps(index))
        for name, data in (extra or {}).items():
            archive.writestr(name, data)
    return buffer.getvalue()


def family(user: str = "alice") -> dict[str, str]:
    return {"remote-user": user, "remote-groups": "family", "remote-email": f"{user}@example.org", "host": HOST}


def maintainer(user: str = "oscar") -> dict[str, str]:
    return {"remote-user": user, "remote-groups": "family,maintainers", "host": HOST}


def stranger(user: str = "eve") -> dict[str, str]:
    return {"remote-user": user, "remote-groups": "guests", "host": HOST}


def make_config(root: pathlib.Path, mode: str, **changes: Any) -> Config:
    config = Config(
        mode=mode,
        secret=SECRET,
        requests_dir=root / "requests",
        decisions_dir=root / "decisions",
        signup_status_dir=root / "status",
        packs_dir=root / "packs",
        applied_dir=root / "applied",
        branding_dir=root / "branding",
        reserved=frozenset({"Steve", "Alex"}),
        max_upload=2_000_000,
        min_free=0,
        imports_dir=root / "imports",
        import_status_dir=root / "import-status",
        max_import=3_000_000,
        control_dir=root / "control",
        control_status_file=root / "control-status" / "status.json",
        backups_dir=root / "backups",
        servers_status_file=root / "servers-status" / "status.json",
        people_file=root / "people" / "people.json",
        server_requests_dir=root / "server-requests",
    )
    return dataclasses.replace(config, **changes)


@pytest.fixture(name="site")
def fixture_site(tmp_path: pathlib.Path) -> Portal:
    for folder in (*PER_SERVER, "branding", "control", "control-status", "servers-status", "people", "server-requests"):
        (tmp_path / folder).mkdir()
    for folder in PER_SERVER:
        for server in INSTANCES:
            (tmp_path / folder / server).mkdir()
    (tmp_path / "status" / "main" / "status.json").write_text(json.dumps({"accounts": {"alex_1": "0" * 32}}))
    servers_status(tmp_path)
    people(tmp_path)
    return Portal(
        tmp_path,
        portal.create_app(make_config(tmp_path, "view")),
        portal.create_app(make_config(tmp_path, "decide")),
        portal.create_app(make_config(tmp_path, "packs")),
        portal.create_app(make_config(tmp_path, "imports")),
        portal.create_app(make_config(tmp_path, "control")),
        portal.create_app(make_config(tmp_path, "servers")),
    )


def with_roles(site: Portal) -> Portal:
    """The site with the portal's database in view (PORTAL_DB) and the policy snapshot every mode
    reads (POLICY_FILE): roles granted in the portal."""
    (site.root / "db").mkdir()
    (site.root / "policy").mkdir()
    snapshot = site.root / "policy" / "grants.csv"
    for mode in ("view", "decide", "packs", "imports", "control", "servers"):
        extra: dict[str, Any] = {"policy_file": snapshot}
        if mode == "view":
            extra["portal_db"] = site.root / "db" / "portal.sqlite"
        setattr(site, mode, portal.create_app(make_config(site.root, mode, **extra)))
    return site


def world_zip(extra: dict[str, bytes] | None = None) -> bytes:
    """A world's archive as a host's backup has it (the app never looks inside)."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("world/level.dat", b"\x1f\x8b level")
        for name, data in (extra or {}).items():
            archive.writestr(name, data)
    return buffer.getvalue()


def text(response: Reply) -> str:
    return response.body.decode()


def untimed(html: str) -> str:
    """A page's HTML without its times' <time> tags (ui.time_tag): their UTC text alone."""
    return re.sub(r"</?time\b[^>]*>", "", html)
