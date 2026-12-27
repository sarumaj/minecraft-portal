"""Who the portal takes the person for: the proxy's Remote-User as gunicorn hands it over (a
header sent twice is joined with a comma, whitespace around it dropped, names in any case, one with
an underscore dropped), a login of the form <name>@<USER_DOMAIN>, the refusal of one that cannot be
used in every mode (described on stderr, never the value), and the header and footer that show who
is signed in (Remote-Name, else the name) with the sign-out link."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import pathlib
import socket
from typing import cast

import pytest
from conftest import NOW, SECRET, Portal, family, handle, maintainer, make_config, text
from flask import Flask
from gunicorn.config import Config as GunicornConfig
from gunicorn.http.parser import RequestParser
from gunicorn.http.wsgi import create

from minecraft_portal import __version__, control, signup
from minecraft_portal import app as portal
from minecraft_portal.security import describe, display_name, make_token, remote_user


def gunicorn_headers(*lines: bytes) -> dict[str, str]:
    """The HTTP_* entries gunicorn's own parser makes of a request with these header lines."""
    raw = b"GET / HTTP/1.1\r\nHost: mc.example.org\r\n" + b"".join(line + b"\r\n" for line in lines) + b"\r\n"
    config = GunicornConfig()
    parsed = next(iter(RequestParser(config, [raw], ("192.0.2.1", 1))))
    _, environ = create(parsed, cast(socket.socket, None), ("192.0.2.1", 1), ("192.0.2.2", 8080), config)
    return {key: str(value) for key, value in environ.items() if key.startswith("HTTP_REMOTE")}


@pytest.mark.parametrize(
    ("lines", "wanted"),
    [
        ((b"Remote-User: oscar",), "oscar"),
        ((b"Remote-User:   oscar  \t",), "oscar"),
        ((b"Remote-User: oscar", b"Remote-User: oscar"), "oscar"),
        ((b"Remote-User: oscar", b"remote-user: oscar", b"REMOTE-USER:  oscar "), "oscar"),
        ((b"Remote_User: eve", b"Remote-User: oscar"), "oscar"),
        ((b"Remote_User: eve",), ""),
        ((b"Remote-User: oscar", b"Remote-User: eve"), None),
        ((b"Remote-User: ", b"Remote-User: oscar"), None),
        ((b"Remote-User: oscar@example.org",), None),
        ((b"Remote-User: alice smith",), None),
    ],
)
def test_the_name_is_taken_as_gunicorn_hands_the_header_over(lines: tuple[bytes, ...], wanted: str | None) -> None:
    environ = gunicorn_headers(*lines)
    values = [environ["HTTP_REMOTE_USER"]] if "HTTP_REMOTE_USER" in environ else []
    assert remote_user(values) == wanted


@pytest.mark.parametrize(
    ("values", "domain", "wanted"),
    [
        (["oscar@example.org"], "example.org", "oscar"),
        (["Oscar@Example.ORG"], "example.org", "Oscar"),
        (["oscar@example.org", "oscar@example.org"], "example.org", "oscar"),
        (["oscar@example.org, oscar@example.org"], "example.org", "oscar"),
        (["oscar@other.org"], "example.org", None),
        (["oscar@sub.example.org"], "example.org", None),
        (["@example.org"], "example.org", None),
        (["a@b@example.org"], "example.org", None),
        (["oscar"], "example.org", "oscar"),
        (["oscar", "eve"], "", None),
        (["oscar", "oscar"], "", "oscar"),
        ([], "example.org", ""),
        ([""], "", None),
        ([" , "], "", None),
        (["a" * 65], "", None),
    ],
)
def test_a_login_with_the_configured_domain_is_its_name(values: list[str], domain: str, wanted: str | None) -> None:
    assert remote_user(values, domain) == wanted


def test_the_description_of_a_refused_name_never_holds_it() -> None:
    said = describe(["Oscar.C@example.org", "x y,ä\x01"])
    assert "Oscar" not in said and "example" not in said and "x y" not in said
    assert said.startswith("copies=2 parts=3 length=")
    for part in ("lower", "upper", "dot_dash_underscore", "other_ascii", "non_ascii", "control"):
        assert part in said
    assert "comma=True" in said and "space=True" in said and "at=True" in said
    assert describe([]) == "copies=0 parts=0 length=0 classes=none comma=False space=False at=False"


@pytest.mark.parametrize(
    ("values", "wanted"),
    [
        ([], "oscar"),
        (["Oscar Owens"], "Oscar Owens"),
        ([" Oscar ", "Oscar"], "Oscar"),
        (["Owens, Oscar"], "Owens, Oscar"),
        (["Łukasz".encode().decode("latin-1")], "Łukasz"),
        (["\xff\xfe"], "oscar"),
        (["a\x01b"], "oscar"),
        (["x" * 65], "oscar"),
        (["  "], "oscar"),
    ],
)
def test_the_display_name_is_remote_name_when_it_is_usable(values: list[str], wanted: str) -> None:
    assert display_name(values, "oscar") == wanted


def joined(app: Flask, method: str, path: str, remote: str, **extra: str) -> tuple[int, str, str]:
    """A request with Remote-User as gunicorn hands it over (HTTP_REMOTE_USER as given)."""
    environ = {"HTTP_REMOTE_USER": remote, "HTTP_REMOTE_GROUPS": "family,maintainers", "HTTP_HOST": "mc.example.org"}
    response = app.test_client().open(path, method=method, environ_overrides=environ | extra)
    return response.status_code, response.headers.get("location", ""), response.get_data(as_text=True)


@pytest.mark.parametrize("mode", ["view", "decide", "packs", "imports", "control", "servers"])
def test_every_mode_refuses_a_name_it_cannot_use_and_logs_only_its_shape(
    site: Portal, mode: str, capsys: pytest.CaptureFixture[str]
) -> None:
    app: Flask = getattr(site, mode)
    path = {
        "view": "/server",
        "decide": "/join/decide",
        "packs": "/packs/delete",
        "imports": "/import/cancel",
        "servers": "/servers/create",
    }
    status, _, body = joined(app, "POST" if mode != "view" else "GET", path.get(mode, "/server/start"), "oscar,eve")
    assert status == 403 and "Your account name cannot be used here" in body
    assert "oscar" not in body and "eve" not in body
    err = capsys.readouterr().err
    assert "refused: a Remote-User the portal cannot use: copies=1 parts=2 length=9" in err and "comma=True" in err
    assert "oscar" not in err and "eve" not in err


def test_the_open_paths_answer_without_a_usable_name(site: Portal) -> None:
    for path in ("/healthz", "/static/portal.css", "/icon", "/favicon.ico"):
        assert joined(site.view, "GET", path, "a,b")[0] == 200


def sleeping(site: Portal) -> None:
    """main asleep in the host's control status."""
    entry: dict[str, object] = {"state": "sleeping", "players": [], "updated": "2026-12-14T10:00:00Z"}
    (site.root / "control-status" / "status.json").write_text(json.dumps({"servers": {"main": {"server": entry}}}))


def test_a_header_sent_twice_alike_starts_the_server(site: Portal) -> None:
    sleeping(site)
    token = make_token(SECRET, "start", "oscar", NOW)
    response = site.post("/server/start", maintainer("oscar, oscar"), token=token)
    assert response.headers["location"].split("&c=")[0] == "/s/main/?m=start_asked"
    assert [r["by"] for r in control.list_requests(site.root / "control")] == ["oscar"]


def test_the_owners_login_starts_the_server_with_the_user_domain(site: Portal) -> None:
    """The proxy's users are mail addresses (<name>@<domain>): with USER_DOMAIN the name is theirs."""
    sleeping(site)
    login = maintainer("oscar@example.org") | {"remote-groups": "family,admins,two_factor,maintainers"}
    token = make_token(SECRET, "start", "oscar", NOW)
    assert site.post("/server/start", login, token=token).status == 403
    site.control = portal.create_app(make_config(site.root, "control", user_domain="example.org"))
    site.view = portal.create_app(make_config(site.root, "view", user_domain="example.org"))
    assert "Signed in as oscar" in text(site.get("/s/main/", login))
    assert (
        site.post("/server/start", login, token=token).headers["location"].split("&c=")[0] == "/s/main/?m=start_asked"
    )
    assert [r["by"] for r in control.list_requests(site.root / "control")] == ["oscar"]


def test_the_header_shows_who_is_signed_in_and_the_footer_the_version(site: Portal) -> None:
    page = text(handle(site.view, "GET", "/servers", family() | {"remote-name": "<Alice & Co>"}))
    assert '<span class="avatar" aria-hidden="true">&lt;</span><span class="name">&lt;Alice &amp; Co&gt;</span>' in page
    assert "Signed in as &lt;Alice &amp; Co&gt;" in page and "<Alice" not in page
    assert f"<span>minecraft-portal {__version__}</span>" in page
    assert 'class="sign-out"' not in page and '<html lang="en">' in page
    plain = text(handle(site.view, "GET", "/s/main/join", family()))
    assert '<span class="avatar" aria-hidden="true">A</span><span class="name">alice</span>' in plain


def test_the_sign_out_link_is_shown_when_set(tmp_path: pathlib.Path, site: Portal) -> None:
    del tmp_path
    url = "https://auth.example.org/logout?rd=https%3A%2F%2Fmc.example.org%2F&x=1"
    view = portal.create_app(make_config(site.root, "view", sign_out_url=url))
    page = text(handle(view, "GET", "/s/main/", family()))
    assert f'<a class="sign-out" href="{url.replace("&", "&amp;")}">Sign out</a>' in page
    nobody = text(handle(view, "GET", "/nothing", {"host": "mc.example.org"}))
    assert "Sign out" in nobody and "Signed in as" not in nobody and 'class="avatar"' not in nobody


def test_the_friend_note_is_shown_only_for_a_friend(site: Portal) -> None:
    page = text(handle(site.view, "GET", "/s/main/join", family()))
    assert '<input type="radio" name="kind" value="friend" id="kind-friend">' in page
    assert '<input type="radio" name="kind" value="self" id="kind-self" checked>' in page
    assert '<div class="friend-note">' in page and 'name="note"' in page
    # Shown unless "For me" is chosen: a browser without :has() shows it always.
    style = handle(site.view, "GET", "/static/portal.css").body.decode()
    assert "form:has(#kind-self:checked) .friend-note{display:none}" in style
    assert ".friend-note{display:block}" not in style


def test_the_files_still_refuse_a_name_outside_the_allowlist() -> None:
    """Behind who(): signup's own check, for a caller that skipped it."""
    with pytest.raises(signup.Refused, match="user"):
        signup.valid_user("oscar@example.org")


def test_the_servers_page_and_the_switcher_have_the_same_frame(site: Portal) -> None:
    for target in ("/servers", "/s/creative/packs"):
        shown = text(site.get(target, family() | {"remote-name": "Alice"}))
        assert '<a class="skip" href="#main">Skip to content</a>' in shown and '<main id="main"' in shown
        assert '<span class="name">Alice</span>' in shown and "<span>Signed in as Alice</span>" in shown
    shown = text(site.get("/s/creative/packs", family()))
    # The switcher is in the server strip, below the top bar.
    assert shown.index('<div class="user">') < shown.index("</header>") < shown.index('<div class="where">')
    assert (
        shown.index('<div class="where">')
        < shown.index('<form class="switch"')
        < shown.index("</div>", shown.index('<form class="switch"'))
    )
