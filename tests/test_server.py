"""The HTTP server on a socket pair (no TCP port): whole requests and answers, bodies of exact
length only, a deadline for slow clients, the connection limit, streamed downloads and uploads,
and a failure answered 500 without its details."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import socket
import time
import urllib.parse
from collections.abc import Iterator

import pytest
from conftest import SECRET, Portal, modpack, multipart

from minecraft_portal import app as portal
from minecraft_portal import server
from minecraft_portal.security import make_token


@pytest.fixture(name="serve")
def fixture_serve(site: Portal) -> Iterator[dict[str, server.Server]]:
    servers = {mode: server.Server(("127.0.0.1", 0), getattr(site, mode), bind=False) for mode in ("view", "packs")}
    yield servers
    for item in servers.values():
        item.server_close()


def connect(srv: server.Server) -> socket.socket:
    client, inner = socket.socketpair()
    client.settimeout(10)
    srv.process_request(inner, ("test", 0))
    return client


def exchange(srv: server.Server, raw: bytes) -> bytes:
    client = connect(srv)
    client.sendall(raw)
    data = b""
    while chunk := client.recv(65536):
        data += chunk
    client.close()
    return data


def head(user: str = "dawid", groups: str = "family,maintainers") -> str:
    return f"Host: mc.example.org\r\nRemote-User: {user}\r\nRemote-Groups: {groups}\r\n"


def test_a_get_is_answered_whole_and_the_connection_closed(serve: dict[str, server.Server]) -> None:
    data = exchange(serve["view"], b"GET /healthz HTTP/1.1\r\nHost: x\r\n\r\n")
    status, _, rest = data.partition(b"\r\n")
    assert status == b"HTTP/1.0 200 OK"
    headers, _, body = rest.partition(b"\r\n\r\n")
    assert body == b"ok\n"
    assert b"content-security-policy: default-src 'none'" in headers.lower()
    assert b"Content-Length: 3" in headers or b"content-length: 3" in headers
    assert b"Server: minecraft-portal\r\n" in headers


def test_a_form_is_posted_over_the_socket(serve: dict[str, server.Server], site: Portal) -> None:
    token = make_token(SECRET, "request", "dawid", time.time())
    body = urllib.parse.urlencode({"token": token, "name": "Bob_1", "kind": "self"}).encode()
    raw = (
        f"POST /join HTTP/1.1\r\n{head()}Content-Type: application/x-www-form-urlencoded\r\n"
        f"Sec-Fetch-Site: same-origin\r\nContent-Length: {len(body)}\r\n\r\n"
    ).encode() + body
    data = exchange(serve["view"], raw)
    assert data.startswith(b"HTTP/1.0 303") and b"location: /join?m=requested" in data.lower()
    assert [s["name"] for s in site.states()] == ["Bob_1"]


@pytest.mark.parametrize(
    "extra",
    [
        "Transfer-Encoding: chunked\r\n",
        "Content-Length: -1\r\n",
        "Content-Length: 1e3\r\n",
        "Content-Length: ١\r\n",
        "Content-Length: " + "9" * 5000 + "\r\n",
    ],
)
def test_a_body_without_an_exact_length_is_refused(serve: dict[str, server.Server], extra: str) -> None:
    data = exchange(serve["view"], f"POST /join HTTP/1.1\r\n{head()}{extra}\r\n".encode())
    assert data.startswith(b"HTTP/1.0 400")


def test_a_form_too_large_is_refused_before_it_is_read(serve: dict[str, server.Server]) -> None:
    raw = (
        f"POST /join HTTP/1.1\r\n{head()}Content-Type: application/x-www-form-urlencoded\r\n"
        "Sec-Fetch-Site: same-origin\r\nContent-Length: 100000000\r\n\r\n"
    ).encode()
    assert exchange(serve["view"], raw).startswith(b"HTTP/1.0 413")


def test_a_slow_client_is_cut_off_at_the_deadline(
    serve: dict[str, server.Server], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(server, "REQUEST_SECONDS", 0.3)
    client = connect(serve["view"])
    client.sendall(b"GET / HTTP/1.1\r\nHost: x\r\n")
    started = time.monotonic()
    assert client.recv(1024) == b""
    assert time.monotonic() - started < 5
    client.close()


def test_a_body_that_stops_arriving_is_given_up(
    serve: dict[str, server.Server], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(server, "REQUEST_SECONDS", 0.3)
    client = connect(serve["view"])
    client.sendall(
        f"POST /join HTTP/1.1\r\n{head()}Content-Type: application/x-www-form-urlencoded\r\n"
        "Sec-Fetch-Site: same-origin\r\nContent-Length: 50\r\n\r\nname=".encode()
    )
    data = b""
    while chunk := client.recv(1024):
        data += chunk
    assert data == b"" or data.startswith(b"HTTP/1.0 400")
    client.close()


def test_connections_beyond_the_limit_are_answered_503(site: Portal) -> None:
    app = portal.App(dataclasses.replace(site.view.config, max_connections=1))
    srv = server.Server(("127.0.0.1", 0), app, bind=False)
    try:
        first = connect(srv)
        time.sleep(0.1)
        second = connect(srv)
        assert second.recv(1024).startswith(b"HTTP/1.0 503")
        second.close()
        first.sendall(b"GET /healthz HTTP/1.1\r\n\r\n")
        assert first.recv(1024).startswith(b"HTTP/1.0 200")
        first.close()
        time.sleep(0.1)
        assert exchange(srv, b"GET /healthz HTTP/1.1\r\n\r\n").startswith(b"HTTP/1.0 200")
    finally:
        srv.server_close()


def test_a_download_is_streamed(serve: dict[str, server.Server], site: Portal) -> None:
    content = b"z" * 300_000
    (site.packs_dir / "big.mrpack").write_bytes(content)
    data = exchange(serve["view"], f"GET /packs/big.mrpack HTTP/1.1\r\n{head()}\r\n".encode())
    headers, _, body = data.partition(b"\r\n\r\n")
    assert headers.startswith(b"HTTP/1.0 200") and b"content-length: 300000" in headers.lower()
    assert body == content


def test_an_upload_is_streamed_into_place(serve: dict[str, server.Server], site: Portal) -> None:
    token = make_token(SECRET, "packs", "dawid", time.time())
    body, kind = multipart([("token", None, token.encode())], [("file", "Family.mrpack", modpack())])
    raw = (
        f"POST /packs/upload HTTP/1.1\r\n{head()}Content-Type: {kind}\r\nSec-Fetch-Site: same-origin\r\n"
        f"Content-Length: {len(body)}\r\n\r\n"
    ).encode() + body
    data = exchange(serve["packs"], raw)
    assert b"location: /?m=uploaded" in data.lower()
    assert (site.packs_dir / "Family.mrpack").read_bytes() == modpack()


def test_a_failure_is_a_500_without_its_details(
    serve: dict[str, server.Server], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken(_: object, __: object) -> object:
        raise RuntimeError("secret detail")

    monkeypatch.setattr(portal.App, "handle", broken)
    data = exchange(serve["view"], b"GET / HTTP/1.1\r\n\r\n")
    assert data.startswith(b"HTTP/1.0 500") and b"secret detail" not in data
    assert "secret detail" in capsys.readouterr().err


def test_no_access_log_names_anyone(serve: dict[str, server.Server], capsys: pytest.CaptureFixture[str]) -> None:
    exchange(serve["view"], f"GET / HTTP/1.1\r\n{head('anna')}\r\n".encode())
    captured = capsys.readouterr()
    assert "anna" not in captured.err + captured.out
