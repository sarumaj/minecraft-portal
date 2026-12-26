"""The portal as the image runs it (python -m minecraft_portal: gunicorn on a port), spoken to over
a socket: whole answers that close the connection, bodies of exact length only, streamed
downloads and uploads, no access log; and, through the test client, the deadlines and a failure
answered 500 without its details."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import contextlib
import os
import pathlib
import socket
import subprocess
import sys
import time
import urllib.parse
from collections.abc import Generator, Iterator

import pytest
from conftest import (
    INSTANCES,
    servers_status,
    upload_path,
    SECRET,
    Portal,
    family,
    handle,
    modpack,
    multipart,
    routes_of,
    world_zip,
)

from minecraft_portal import __main__ as main
from minecraft_portal import app as portal
from minecraft_portal import server
from minecraft_portal.security import make_token

SRC = pathlib.Path(__file__).parent.parent / "src"


@contextlib.contextmanager
def started(site: Portal, mode: str) -> Generator[tuple[int, subprocess.Popen[str]]]:
    """A mode on the site's folders, as the image starts it, on a free port."""
    (site.root / "secret").write_bytes(SECRET)
    # Fresh at the real time the server runs at.
    servers_status(site.root, now=time.time())
    environ = os.environ | {
        "PYTHONPATH": str(SRC),
        "SECRET_FILE": str(site.root / "secret"),
        "REQUESTS_DIR": str(site.root / "requests"),
        "DECISIONS_DIR": str(site.root / "decisions"),
        "SIGNUP_STATUS_DIR": str(site.root / "status"),
        "PACKS_DIR": str(site.root / "packs"),
        "IMPORTS_DIR": str(site.root / "imports"),
        "IMPORT_STATUS_DIR": str(site.root / "import-status"),
        "SERVERS_STATUS_FILE": str(site.root / "servers-status" / "status.json"),
        "PEOPLE_FILE": str(site.root / "people" / "people.json"),
        "BRANDING_DIR": str(site.root / "branding"),
        "MIN_FREE_MB": "0",
    }
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    process = subprocess.Popen(  # pylint: disable=consider-using-with  # stopped below
        [sys.executable, "-m", "minecraft_portal"],
        env=environ | {"PORT": str(port), "MODE": mode},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=1).close()
                break
            except OSError:
                time.sleep(0.1)
        yield port, process
    finally:
        process.terminate()
        process.wait(10)


@pytest.fixture(name="running")
def fixture_running(site: Portal) -> Iterator[tuple[int, subprocess.Popen[str]]]:
    """The view mode, running."""
    with started(site, "view") as running:
        yield running


def exchange(port: int, raw: bytes) -> bytes:
    with socket.create_connection(("127.0.0.1", port), timeout=10) as client:
        client.sendall(raw)
        data = b""
        while chunk := client.recv(65536):
            data += chunk
    return data


def head(user: str = "oscar", groups: str = "family,maintainers") -> str:
    return f"Host: mc.example.org\r\nRemote-User: {user}\r\nRemote-Groups: {groups}\r\n"


def test_a_get_is_answered_whole_and_the_connection_closed(running: tuple[int, subprocess.Popen[str]]) -> None:
    data = exchange(running[0], b"GET /healthz HTTP/1.1\r\nHost: x\r\n\r\n")
    status, _, rest = data.partition(b"\r\n")
    assert status == b"HTTP/1.1 200 OK"
    headers, _, body = rest.partition(b"\r\n\r\n")
    assert body == b"ok\n"
    lower = headers.lower()
    assert b"content-security-policy: default-src 'none'" in lower and b"content-length: 3" in lower
    assert b"connection: close" in lower
    assert b"Server: minecraft-portal\r\n" in headers


def test_a_form_is_posted_over_the_socket(running: tuple[int, subprocess.Popen[str]], site: Portal) -> None:
    token = make_token(SECRET, "request", "oscar", time.time())
    fields = {"token": token, "name": "Bob_1", "kind": "self", "server": "main", "instance": INSTANCES["main"]}
    body = urllib.parse.urlencode(fields).encode()
    raw = (
        f"POST /join HTTP/1.1\r\n{head()}Content-Type: application/x-www-form-urlencoded\r\n"
        f"Sec-Fetch-Site: same-origin\r\nContent-Length: {len(body)}\r\n\r\n"
    ).encode() + body
    data = exchange(running[0], raw)
    assert data.startswith(b"HTTP/1.1 303") and b"location: /s/main/join?m=requested" in data.lower()
    assert [s["name"] for s in site.states()] == ["Bob_1"]


@pytest.mark.parametrize(
    "extra",
    [
        "Transfer-Encoding: chunked\r\n\r\n0",
        "Content-Length: -1\r\n",
        "Content-Length: 1e3\r\n",
        "Content-Length: " + "9" * 5000 + "\r\n",
    ],
)
def test_a_body_without_an_exact_length_is_refused(running: tuple[int, subprocess.Popen[str]], extra: str) -> None:
    data = exchange(running[0], f"POST /join HTTP/1.1\r\n{head()}{extra}\r\n".encode())
    assert data.startswith(b"HTTP/1.1 400")


def test_a_form_too_large_is_refused_before_it_is_read(running: tuple[int, subprocess.Popen[str]]) -> None:
    raw = (
        f"POST /join HTTP/1.1\r\n{head()}Content-Type: application/x-www-form-urlencoded\r\n"
        "Sec-Fetch-Site: same-origin\r\nContent-Length: 100000000\r\n\r\n"
    ).encode()
    assert exchange(running[0], raw).startswith(b"HTTP/1.1 413")


def test_a_download_is_streamed(running: tuple[int, subprocess.Popen[str]], site: Portal) -> None:
    content = b"z" * 300_000
    (site.packs_dir / "big.mrpack").write_bytes(content)
    data = exchange(running[0], f"GET /s/main/packs/big.mrpack HTTP/1.1\r\n{head()}\r\n".encode())
    headers, _, body = data.partition(b"\r\n\r\n")
    assert headers.startswith(b"HTTP/1.1 200") and b"content-length: 300000" in headers.lower()
    assert body == content


def test_no_access_log_names_anyone(running: tuple[int, subprocess.Popen[str]]) -> None:
    port, process = running
    exchange(port, f"GET / HTTP/1.1\r\n{head('alice')}\r\n".encode())
    process.terminate()
    output, _ = process.communicate(timeout=10)
    assert "view on port" in output and "alice" not in output


def test_an_upload_is_streamed_into_place(site: Portal) -> None:
    token = make_token(SECRET, "packs", "oscar", time.time())
    content = modpack()
    body, kind = multipart([("token", None, token.encode())], [("file", "Family.mrpack", content)])
    raw = (
        f"POST {upload_path('/packs/upload', 'main')} HTTP/1.1\r\n{head()}Content-Type: {kind}\r\n"
        "Sec-Fetch-Site: same-origin\r\n"
        f"Content-Length: {len(body)}\r\n\r\n"
    ).encode() + body
    with started(site, "packs") as (port, _):
        data = exchange(port, raw)
    assert b"location: /s/main/packs?m=uploaded" in data.lower()
    assert (site.packs_dir / "Family.mrpack").read_bytes() == content


def test_a_worlds_archive_is_streamed_into_place(site: Portal) -> None:
    token = make_token(SECRET, "import", "oscar", time.time())
    content = world_zip({"world/region/r.0.0.mca": os.urandom(300_000)})
    body, kind = multipart([("token", None, token.encode()), ("part", None, b"players")], [("file", "w.zip", content)])
    raw = (
        f"POST {upload_path('/import/upload', 'main')} HTTP/1.1\r\n{head()}Content-Type: {kind}\r\n"
        "Sec-Fetch-Site: same-origin\r\n"
        f"Content-Length: {len(body)}\r\n\r\n"
    ).encode() + body
    with started(site, "imports") as (port, _):
        data = exchange(port, raw)
    assert b"location: /s/main/import?m=import_uploaded" in data.lower()
    [archive] = (site.folder("imports")).glob("*.zip")
    assert archive.read_bytes() == content


def test_a_body_that_arrives_too_late_is_given_up(site: Portal, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(portal, "REQUEST_SECONDS", -1)
    headers = family() | {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin"}
    assert handle(site.view, "POST", "/join", headers, b"name=Bob_1").status == 400
    assert not site.states()


def test_a_failure_is_a_500_without_its_details(
    site: Portal, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken(_: object) -> object:
        raise RuntimeError("secret detail")

    monkeypatch.setattr(routes_of(site.view), "states", broken)
    response = handle(site.view, "GET", "/s/main/join", family())
    assert response.status == 500 and b"secret detail" not in response.body
    assert "secret detail" in capsys.readouterr().err


def test_the_server_settings_follow_the_configuration(site: Portal) -> None:
    settings = server.options(routes_of(site.view).config)
    assert settings["bind"] == ["0.0.0.0:8080"] and settings["threads"] == 32
    assert settings["accesslog"] is None and settings["worker_tmp_dir"] == "/dev/shm"
    assert settings["control_socket_disable"] is True and settings["keepalive"] == 0


def test_a_wrong_setting_stops_the_start(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(os, "environ", {"MODE": "admin"})
    assert main.main() == 2
    assert "MODE" in capsys.readouterr().err
