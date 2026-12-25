"""The public front page (owner decision of 2026-12-24): `/` answers anybody, without reading the
proxy's headers, with the servers' titles, addresses, states and player counts and nothing about
people; made at most once every FRONT_SECONDS and limited per client. Sign in (/signin) and every
other route still need a person, as before; the open paths are the front page, the style, its
font, the icon and the health check alone."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import pathlib
from typing import Any

import pytest
from conftest import NOW, PEOPLE, Portal, family, handle, maintainer, servers_status, stranger, text

from minecraft_portal import app as portal
from minecraft_portal.security import Limit

STAMP = "2026-12-14T10:00:00Z"
# Every name the site's data holds: the players online, the owner, a manager, the people, a
# sign-up's name and its asker.
NAMES = ("Alex_1", "Bob_2", "Griefer", "Steve", "Friend_9", "dawid", "maciej", "anna")


def busy_site(site: Portal) -> None:
    """main online with two players, operators and bans; creative asleep; a sign-up waiting."""
    content: dict[str, Any] = {
        "servers": {
            "main": {
                "server": {
                    "state": "online",
                    "players": ["Alex_1", "Bob_2"],
                    "max_players": 10,
                    "updated": STAMP,
                },
                "players": {"ops": ["Bob_2"], "inventory_ops": ["Steve"], "bans": ["Griefer"]},
            },
            "creative": {"server": {"state": "sleeping", "players": [], "updated": STAMP}},
        }
    }
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))
    assert site.post("/join", family(), kind="friend", name="Friend_9", note="anna's friend").status == 303


def anonymous(site: Portal, target: str = "/", headers: dict[str, str] | None = None, now: float = NOW) -> Any:
    return handle(site.view, "GET", target, {"host": "mc.example.org"} | (headers or {}), now=now)


def test_the_front_page_shows_the_servers_without_a_person(site: Portal) -> None:
    busy_site(site)
    response = anonymous(site)
    page = text(response)
    assert response.status == 200 and response.headers["cache-control"] == f"public, max-age={portal.FRONT_SECONDS}"
    assert '<h3 id="front-1">Minecraft</h3>' in page and '<h3 id="front-2">Creative</h3>' in page
    assert '<code class="addr">main.minecraft.example.org</code>' in page
    assert '<code class="addr">creative.minecraft.example.org</code>' in page
    assert "2 of 10 players online" in page and '<span class="xp x2" aria-hidden="true">' in page
    assert (
        '<section class="card server-card is-online"' in page
        and '<section class="card server-card is-sleeping"' in page
    )
    assert "<span>online</span>" in page and "<span>sleeping</span>" in page and "Nobody is playing." in page
    assert page.count('href="/signin"') == 2 and "How to join" in page
    # No nav, chip or sign-out: there is nobody.
    assert '<nav class="nav"' not in page and 'class="avatar"' not in page and "Signed in as" not in page
    assert '<a class="brand" href="/">' in page
    assert "style=" not in page and "<script" not in page


@pytest.mark.parametrize(
    "headers",
    [
        {},
        maintainer(),
        maintainer() | {"remote-name": "Dawid Ciepiela", "remote-email": "dawid@example.org"},
        family("maciej"),
        {"remote-user": "a b c", "remote-groups": "maintainers"},
        {"remote-user": "dawid, eve"},
    ],
)
def test_no_name_owner_or_manager_reaches_the_front_page_whatever_the_headers(
    site: Portal, headers: dict[str, str]
) -> None:
    busy_site(site)
    response = anonymous(site, headers=headers)
    page = text(response)
    assert response.status == 200
    for name in (*NAMES, *PEOPLE, "Dawid Ciepiela", "dawid@example.org", "Owner", "Managers"):
        assert name not in page, name
    assert "you own it" not in page and "you are a maintainer" not in page
    # The same page for everyone.
    assert response.body == anonymous(site).body


def test_servers_not_active_are_left_out(site: Portal) -> None:
    busy_site(site)
    status = json.loads((site.root / "servers-status" / "status.json").read_text())
    status["servers"]["creative"]["state"] = "creating"
    (site.root / "servers-status" / "status.json").write_text(json.dumps(status))
    page = text(anonymous(site))
    assert "Minecraft" in page and "creative.minecraft.example.org" not in page


def test_the_front_page_is_made_at_most_once_every_few_seconds(site: Portal) -> None:
    busy_site(site)
    first = anonymous(site).body
    (site.root / "control-status" / "status.json").write_text(json.dumps({"servers": {}}))
    assert anonymous(site, now=NOW + portal.FRONT_SECONDS - 1).body == first
    later = anonymous(site, now=NOW + portal.FRONT_SECONDS).body
    assert later != first and "players online" not in later.decode()
    # A clock set back makes it anew too.
    assert anonymous(site, now=NOW - 100).body == later


def test_the_front_page_is_limited_per_client(site: Portal) -> None:
    for _ in range(portal.FRONT_PER_MINUTE):
        assert anonymous(site, headers={"x-real-ip": "198.51.100.7"}).status == 200
    refused = anonymous(site, headers={"x-real-ip": "198.51.100.7"})
    assert refused.status == 429 and refused.headers["retry-after"] == "60"
    assert "Too many requests" in text(refused)
    assert anonymous(site, headers={"x-real-ip": "198.51.100.8"}).status == 200
    assert anonymous(site, headers={"x-real-ip": "198.51.100.7"}, now=NOW + 60).status == 200


def test_a_full_limit_keeps_its_counts_and_new_clients_share_one() -> None:
    limit = Limit(1, 60.0, keys=2)
    assert limit.allow("a", 0.0) and not limit.allow("a", 1.0)
    assert limit.allow("b", 1.0)
    # Full: "a" stays limited, new keys share the overflow's count.
    assert not limit.allow("a", 2.0)
    assert limit.allow("c", 2.0) and not limit.allow("d", 2.0)
    # The next window forgets them all.
    assert limit.allow("a", 60.0) and limit.allow("d", 60.0)


def test_a_malformed_real_ip_counts_as_the_peer(site: Portal) -> None:
    for _ in range(portal.FRONT_PER_MINUTE):
        assert anonymous(site, headers={"x-real-ip": "not an address"}).status == 200
    assert anonymous(site, headers={"x-real-ip": "x" * 30}).status == 429
    assert anonymous(site, headers={"x-real-ip": "2001:db8::1"}).status == 200


def test_an_unreadable_status_is_a_503_without_a_person(site: Portal) -> None:
    (site.root / "servers-status" / "status.json").write_text("[1]")
    response = anonymous(site, headers=maintainer())
    page = text(response)
    assert response.status == 503 and "tell a maintainer" in page
    assert 'class="avatar"' not in page and "dawid" not in page and '<a href="/">Back</a>' in page


def test_sign_in_needs_a_person_and_leads_to_the_servers(site: Portal) -> None:
    assert site.get("/signin", family()).headers["location"] == "/servers"
    assert site.get("/signin", maintainer()).headers["location"] == "/servers"
    assert site.get("/signin", stranger()).status == 403
    assert anonymous(site, "/signin").status == 403
    assert anonymous(site, "/signin", {"remote-user": "a b"}).status == 403


def concrete(rule: str) -> str:
    """A rule's path with its parts filled in (a listed server, a file's name)."""
    return rule.replace("<server_id>", "main").replace("<name>", "a.mrpack").replace("<path:_rest>", "x")


@pytest.mark.parametrize("mode", ["view", "decide", "packs", "imports", "control", "servers"])
def test_every_other_route_still_refuses_anybody(site: Portal, mode: str) -> None:
    busy_site(site)
    (site.packs_dir / "a.mrpack").write_bytes(b"x")
    app = getattr(site, mode)
    opened: set[str] = set()
    for rule in app.url_map.iter_rules():
        path = concrete(rule.rule)
        for method in sorted(set(rule.methods or ()) - {"HEAD", "OPTIONS"}):
            for headers in ({}, {"remote-user": "a b c"}):
                response = handle(app, method, path, {"host": "mc.example.org"} | headers)
                page = response.body.decode("utf-8", "replace")
                for name in NAMES:
                    assert name not in page, (method, path, name)
                if path in portal.OPEN_PATHS and method == "GET" and response.status == 200:
                    opened.add(path)
                    continue
                # Refused (403), or as before a redirect that shows nothing (an old address, a
                # writer's path's GET) or a 404 for another mode's path; never a page.
                assert response.status in (301, 303, 403, 404, 405), (method, path, response.status)
                if method == "POST":
                    assert response.status in (403, 404, 405), (method, path, response.status)
    expected: set[str] = {"/healthz"} | (portal.OPEN_PATHS if mode == "view" else set())
    assert opened == expected


def test_the_open_paths_are_exactly_the_ones_the_readme_names() -> None:
    assert portal.OPEN_PATHS == {
        "/",
        "/healthz",
        "/static/portal.css",
        "/static/fonts/PixelifySans.woff2",
        "/icon",
        "/favicon.ico",
    }


def test_the_font_is_served_and_allowed_by_the_csp(site: Portal) -> None:
    font = anonymous(site, portal.FONT_PATH)
    assert font.status == 200 and font.headers["content-type"] == "font/woff2"
    assert font.body.startswith(b"wOF2") and font.headers["cache-control"].startswith("public, max-age=")
    assert "font-src 'self'" in font.headers["content-security-policy"]
    assert "font-src 'self';" in portal.CSP and "default-src 'none';" in portal.CSP
    style = anonymous(site, "/static/portal.css").body.decode()
    assert f"src:url({portal.FONT_PATH}) format('woff2')" in style and "font-display:swap" in style
    # Its licence ships beside it.
    licence = pathlib.Path(portal.__file__).parent / "static" / "fonts" / "OFL.txt"
    assert licence.read_text().startswith("Copyright 2021 The Pixelify Sans Project Authors")
    assert handle(site.packs, "GET", portal.FONT_PATH).status == 404


# The current modpack for anybody (owner decision of 2026-12-25): /p/<id>.mrpack.


def packs_of(site: Portal, server: str, current: str | None, *names: str) -> None:
    """A server's uploaded packs (each holding its name) and minecraft-pack's CURRENT.txt."""
    folder = site.folder("packs", server)
    for name in names:
        (folder / name).write_bytes(f"pack {name}".encode())
    if current is not None:
        (folder / "CURRENT.txt").write_text(
            f"The server runs {current}\n" if current else "The server has no modpack yet"
        )


def test_the_current_modpack_is_downloaded_without_a_person(site: Portal) -> None:
    packs_of(site, "main", "Family 1.2.mrpack", "Family 1.2.mrpack", "Family 1.3.mrpack")
    for method in ("GET", "HEAD"):
        response = handle(site.view, method, "/p/main.mrpack", {"host": "mc.example.org"})
        assert response.status == 200, method
        assert response.headers["content-type"] == "application/x-modrinth-modpack+zip"
        assert response.headers["cache-control"] == f"public, max-age={portal.PACK_SECONDS}"
        assert "filename*=UTF-8''Family%201.2.mrpack" in response.headers["content-disposition"]
    assert anonymous(site, "/p/main.mrpack").body == b"pack Family 1.2.mrpack"


@pytest.mark.parametrize(
    "headers",
    [
        {"remote-user": "dawid", "remote-groups": "family,maintainers"},
        {"remote-user": "a b,c", "remote-groups": "x"},
        {"remote-user": "eve", "remote-name": "Dawid Ciepiela", "remote-email": "dawid@example.org"},
    ],
)
def test_forged_proxy_headers_change_nothing_on_the_public_pack(site: Portal, headers: dict[str, str]) -> None:
    packs_of(site, "creative", "Build.mrpack", "Build.mrpack")
    response = anonymous(site, "/p/creative.mrpack", headers)
    assert response.status == 200 and response.body == b"pack Build.mrpack"
    for name in (*NAMES, "Dawid Ciepiela", "dawid@example.org"):
        assert name.encode() not in response.body and name not in str(response.headers)


@pytest.mark.parametrize(
    "target",
    [
        "/p/../main.mrpack",
        "/p/%2e%2e%2fmain.mrpack",
        "/p/main%2fFamily.mrpack",
        "/p/Main.mrpack",
        "/p/-main.mrpack",
        "/p/main.zip",
        "/p/main",
        "/p/main.mrpack.mrpack",
        "/p/main/Family.mrpack",
        "/p/" + "a" * 33 + ".mrpack",
        "/p/nowhere.mrpack",
        "/p/.mrpack",
    ],
)
def test_odd_ids_and_traversal_get_no_pack(site: Portal, target: str) -> None:
    packs_of(site, "main", "Family.mrpack", "Family.mrpack")
    response = anonymous(site, target)
    assert response.status in (404, 301, 308) and b"pack " not in response.body, target


def test_only_an_active_servers_current_pack_is_served(site: Portal) -> None:
    packs_of(site, "main", "", "Old.mrpack")
    assert anonymous(site, "/p/main.mrpack").status == 404
    packs_of(site, "main", "Gone.mrpack")
    assert anonymous(site, "/p/main.mrpack").status == 404
    (site.folder("packs", "main") / "CURRENT.txt").unlink()
    assert anonymous(site, "/p/main.mrpack").status == 404
    packs_of(site, "creative", "Build.mrpack", "Build.mrpack")
    servers_status(site.root, creative={"state": "deleting"})
    assert anonymous(site, "/p/creative.mrpack").status == 404
    linked = site.folder("packs", "main") / "Link.mrpack"
    linked.symlink_to(site.root / "people" / "people.json")
    packs_of(site, "main", "Link.mrpack")
    assert anonymous(site, "/p/main.mrpack").status == 404


def test_the_front_page_offers_each_servers_pack(site: Portal) -> None:
    packs_of(site, "main", "Family.mrpack", "Family.mrpack")
    page = text(anonymous(site))
    assert page.count("Download the modpack") == 1 and 'href="/p/main.mrpack" download' in page
    assert "no sign-in needed" in page


def test_the_public_pack_is_limited_per_client(site: Portal) -> None:
    packs_of(site, "main", "Family.mrpack", "Family.mrpack")
    routes = site.view.extensions["portal"]
    routes.pack_limit = Limit(2, 60.0)
    assert [anonymous(site, "/p/main.mrpack").status for _ in range(3)] == [200, 200, 429]


def test_the_public_pack_is_the_current_ones_exact_name_alone(site: Portal) -> None:
    packs_of(site, "main", "Family.mrpack", "Family.mrpack")
    newer = site.folder("packs", "main") / "family.mrpack"
    newer.write_bytes(b"pack newer")
    assert anonymous(site, "/p/main.mrpack").body == b"pack Family.mrpack"
    (site.folder("packs", "main") / "Family.mrpack").unlink()
    assert anonymous(site, "/p/main.mrpack").status == 404


def test_without_a_fresh_servers_status_no_pack_is_public(site: Portal) -> None:
    packs_of(site, "main", "Family.mrpack", "Family.mrpack")
    servers_status(site.root, now=NOW - 400)
    assert anonymous(site, "/p/main.mrpack").status == 404
    assert "/p/main.mrpack" not in text(anonymous(site))
    (site.root / "servers-status" / "status.json").unlink()
    assert anonymous(site, "/p/main.mrpack").status == 404
