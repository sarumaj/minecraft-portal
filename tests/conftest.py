"""Shared fixtures: the five modes on one set of folders, as the containers mount them, and
requests made through Flask's test client at a fixed time."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import io
import json
import pathlib
import urllib.parse
import zipfile
from typing import Any, cast

import pytest
from flask import Flask
from werkzeug.datastructures import Headers

from minecraft_portal import app as portal
from minecraft_portal.config import Config
from minecraft_portal.security import make_token

NOW = 1_797_242_400.0
SECRET = b"0123456789abcdef0123456789abcdef-test"
HOST = "mc.example.org"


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
    cast(portal.Portal, app.extensions["portal"]).clock = lambda: now
    overrides = {} if length is None else {"CONTENT_LENGTH": str(length)}
    response = app.test_client().open(
        target, method=method, headers=dict(headers or {}), data=body, environ_overrides=overrides
    )
    return Reply(response.status_code, response.headers, response.get_data())


@dataclasses.dataclass
class Portal:
    """The five modes on the same folders."""

    root: pathlib.Path
    view: Flask
    decide: Flask
    packs: Flask
    imports: Flask
    control: Flask

    @property
    def packs_dir(self) -> pathlib.Path:
        return self.root / "packs"

    def by_path(self, method: str, path: str) -> Flask:
        """The mode the proxy sends a request to."""
        if method == "POST" and path == "/join/decide":
            return self.decide
        if method == "POST" and path in ("/packs/upload", "/packs/delete"):
            return self.packs
        if method == "POST" and path in ("/import/upload", "/import/cancel"):
            return self.imports
        if method == "POST" and path in CONTROL_PATHS:
            return self.control
        return self.view

    def get(self, target: str, headers: dict[str, str] | None = None, now: float = NOW) -> Reply:
        return handle(self.by_path("GET", target.split("?")[0]), "GET", target, headers, now=now)

    def post(
        self,
        path: str,
        headers: dict[str, str],
        now: float = NOW,
        purpose: str | None = None,
        **form: str,
    ) -> Reply:
        """A form's POST with the person's token for the path's form (unless form has one)."""
        purpose = purpose or PURPOSES.get(path, "packs")
        form.setdefault("token", make_token(SECRET, purpose, headers.get("remote-user", ""), now))
        body = urllib.parse.urlencode(form).encode()
        all_headers = {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin"} | headers
        return handle(self.by_path("POST", path), "POST", path, all_headers, body, now)

    def upload(
        self, headers: dict[str, str], filename: str, content: bytes, now: float = NOW, token: str | None = None
    ) -> Reply:
        """An upload as a browser sends it: the token first, then the file."""
        token = token if token is not None else make_token(SECRET, "packs", headers.get("remote-user", ""), now)
        body, kind = multipart([("token", None, token.encode())], [("file", filename, content)])
        all_headers = {"content-type": kind, "sec-fetch-site": "same-origin"} | headers
        return handle(self.packs, "POST", "/packs/upload", all_headers, body, now)

    def import_upload(  # pylint: disable=too-many-arguments,too-many-positional-arguments  # the form's parts
        self,
        headers: dict[str, str],
        filename: str,
        content: bytes,
        parts: tuple[str, ...] = (),
        now: float = NOW,
        token: str | None = None,
    ) -> Reply:
        """A world's upload as a browser sends it: the token, the parts chosen, then the file."""
        token = token if token is not None else make_token(SECRET, "import", headers.get("remote-user", ""), now)
        fields: list[tuple[str, str | None, bytes]] = [("token", None, token.encode())]
        fields += [("part", None, part.encode()) for part in parts]
        body, kind = multipart(fields, [("file", filename, content)])
        all_headers = {"content-type": kind, "sec-fetch-site": "same-origin"} | headers
        return handle(self.imports, "POST", "/import/upload", all_headers, body, now)

    def states(self) -> list[dict[str, Any]]:
        return routes_of(self.view).states()


# The control mode's paths (the proxy sends their POSTs there) and each form's token purpose.
CONTROL_PATHS = (
    "/server/start",
    "/server/stop",
    "/server/restart",
    "/server/settings",
    "/server/players",
    "/backups/create",
    "/backups/restore",
)
PURPOSES = {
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


def family(user: str = "anna") -> dict[str, str]:
    return {"remote-user": user, "remote-groups": "family", "remote-email": f"{user}@example.org", "host": HOST}


def maintainer(user: str = "dawid") -> dict[str, str]:
    return {"remote-user": user, "remote-groups": "family,maintainers", "host": HOST}


def stranger(user: str = "eve") -> dict[str, str]:
    return {"remote-user": user, "remote-groups": "guests", "host": HOST}


def make_config(root: pathlib.Path, mode: str, **changes: Any) -> Config:
    config = Config(
        mode=mode,
        secret=SECRET,
        requests_file=root / "requests" / "requests.json",
        decisions_file=root / "decisions" / "decisions.json",
        status_file=root / "status" / "status.json",
        packs_dir=root / "packs",
        applied_dir=root / "applied",
        branding_dir=root / "branding",
        reserved=frozenset({"Steve"}),
        max_upload=2_000_000,
        min_free=0,
        imports_dir=root / "imports",
        import_status_file=root / "import-status" / "status.json",
        max_import=3_000_000,
        control_dir=root / "control",
        control_status_file=root / "control-status" / "status.json",
        backups_dir=root / "backups",
    )
    return dataclasses.replace(config, **changes)


@pytest.fixture(name="site")
def fixture_site(tmp_path: pathlib.Path) -> Portal:
    folders = ("requests", "decisions", "status", "packs", "applied", "branding", "imports", "import-status")
    for folder in (*folders, "control", "control-status", "backups"):
        (tmp_path / folder).mkdir()
    (tmp_path / "status" / "status.json").write_text(json.dumps({"accounts": {"alex_1": "0" * 32}}))
    return Portal(
        tmp_path,
        portal.create_app(make_config(tmp_path, "view")),
        portal.create_app(make_config(tmp_path, "decide")),
        portal.create_app(make_config(tmp_path, "packs")),
        portal.create_app(make_config(tmp_path, "imports")),
        portal.create_app(make_config(tmp_path, "control")),
    )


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
