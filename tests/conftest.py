"""Shared fixtures: the three modes on one set of folders, as the containers mount them, and
requests made without a socket (App.handle)."""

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

from minecraft_portal import app as portal
from minecraft_portal.config import Config
from minecraft_portal.security import make_token

NOW = 1_797_242_400.0
SECRET = b"0123456789abcdef0123456789abcdef-test"
HOST = "mc.example.org"


class BytesBody:
    """A body from bytes, read in pieces as from a socket."""

    def __init__(self, data: bytes, piece: int = 7000) -> None:
        self.data = io.BytesIO(data)
        self.declared = len(data)
        self.piece = piece

    @property
    def length(self) -> int:
        return self.declared

    def read(self, size: int) -> bytes:
        return self.data.read(min(size, self.piece))


@dataclasses.dataclass
class Portal:
    """The three modes on the same folders."""

    root: pathlib.Path
    view: portal.App
    decide: portal.App
    packs: portal.App

    @property
    def packs_dir(self) -> pathlib.Path:
        return self.root / "packs"

    def by_path(self, method: str, path: str) -> portal.App:
        """The mode the proxy sends a request to."""
        if method == "POST" and path == "/join/decide":
            return self.decide
        if method == "POST" and path in ("/packs/upload", "/packs/delete"):
            return self.packs
        return self.view

    def get(self, target: str, headers: dict[str, str] | None = None, now: float = NOW) -> portal.Response:
        request = portal.Request("GET", target, dict(headers or {}), BytesBody(b""))
        return self.by_path("GET", target.split("?")[0]).handle(request, now)

    def post(
        self,
        path: str,
        headers: dict[str, str],
        now: float = NOW,
        purpose: str | None = None,
        **form: str,
    ) -> portal.Response:
        """A form's POST with the person's token for the path's form (unless form has one)."""
        purpose = purpose or {"/join": "request", "/join/decide": "decide"}.get(path, "packs")
        form.setdefault("token", make_token(SECRET, purpose, headers.get("remote-user", ""), now))
        body = urllib.parse.urlencode(form).encode()
        all_headers = {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin"} | headers
        request = portal.Request("POST", path, all_headers, BytesBody(body))
        return self.by_path("POST", path).handle(request, now)

    def upload(
        self, headers: dict[str, str], filename: str, content: bytes, now: float = NOW, token: str | None = None
    ) -> portal.Response:
        """An upload as a browser sends it: the token first, then the file."""
        token = token if token is not None else make_token(SECRET, "packs", headers.get("remote-user", ""), now)
        body, kind = multipart([("token", None, token.encode())], [("file", filename, content)])
        all_headers = {"content-type": kind, "sec-fetch-site": "same-origin"} | headers
        return self.packs.handle(portal.Request("POST", "/packs/upload", all_headers, BytesBody(body)), now)

    def states(self) -> list[dict[str, Any]]:
        return self.view.states()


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
    )
    return dataclasses.replace(config, **changes)


@pytest.fixture(name="site")
def fixture_site(tmp_path: pathlib.Path) -> Portal:
    for folder in ("requests", "decisions", "status", "packs", "applied", "branding"):
        (tmp_path / folder).mkdir()
    (tmp_path / "status" / "status.json").write_text(json.dumps({"accounts": {"alex_1": "0" * 32}}))
    return Portal(
        tmp_path,
        portal.App(make_config(tmp_path, "view")),
        portal.App(make_config(tmp_path, "decide")),
        portal.App(make_config(tmp_path, "packs")),
    )


def text(response: portal.Response) -> str:
    return response.body.decode()
