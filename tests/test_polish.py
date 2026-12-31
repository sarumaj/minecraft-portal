"""Small consistency fixes of the 0.12.0 UI review (K): one heading pattern, a folder icon for the
files, wider pages for long rows, labels that do not repeat their card's heading, a revoke on the
roles page, the profile's own fixes and the look's details (portal.css)."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import pathlib
import urllib.parse

import pytest
from conftest import INSTANCES, NOW, SECRET, Portal, family, handle, maintainer, make_config, text, with_roles

from minecraft_portal import app as portal
from minecraft_portal.security import make_token

PACKAGE = pathlib.Path(__file__).parent.parent / "src" / "minecraft_portal"


def page(site: Portal, target: str, headers: dict[str, str] | None = None) -> str:
    answer = site.get(target, headers or maintainer())
    assert answer.status == 200, target
    return text(answer)


def logged(site: Portal) -> Portal:
    """The site with SERVER_LOGS_DIR for view (the log page)."""
    for server in INSTANCES:
        (site.root / "server-logs" / server).mkdir(parents=True)
    site.view = portal.create_app(make_config(site.root, "view", server_logs_dir=site.root / "server-logs"))
    return site


@pytest.mark.parametrize("target", ["/servers", "/s/main/log", "/s/main/packs"])
def test_the_page_s_heading_is_in_its_first_card(site: Portal, target: str) -> None:
    shown = page(logged(site), target)
    heading = shown.index("<h1")
    # The h1 is the first card's head, as on the mods, files, options and backups pages.
    assert shown.rindex('<section class="card', 0, heading) > shown.index('<main id="main"')
    assert shown[heading - 80 : heading].rstrip().endswith("</svg>")


def test_the_files_have_a_folder_icon_of_their_own() -> None:
    base = (PACKAGE / "templates" / "base.html").read_text()
    assert '("nav_files", here.server.href("files"), "folder")' in base
    assert '("nav_servers", "/servers", "grid")' in base
    assert '{{ icon("folder") }}<h1 id="h-files">' in (PACKAGE / "templates" / "files.html").read_text()


@pytest.mark.parametrize("target", ["/s/main/", "/s/main/log", "/s/main/backups", "/s/main/access", "/servers"])
def test_every_page_has_the_one_content_width(site: Portal, target: str) -> None:
    # No page widens its main (portal.css --content-max): switching a server's tabs keeps the width.
    assert '<main id="main" data-sending' in page(logged(site), target)
    for name in ("mods.html", "files.html", "resourcepack.html"):
        assert "set wide" not in (PACKAGE / "templates" / name).read_text()
    assert "main.wide" not in (PACKAGE / "static" / "portal.css").read_text()


def test_the_servers_limit_reads_as_a_limit(site: Portal) -> None:
    assert "Servers now: 2; at most 4 may exist." in page(site, "/new")


def test_a_card_s_label_does_not_repeat_its_heading(site: Portal) -> None:
    shown = page(site, "/s/creative/access")
    assert '<label for="set-title">New title' in shown
    assert '<p class="muted">There is no other maintainer to hand it over to.</p>' in shown


def test_the_roles_page_takes_back_a_role_on_one_server(site: Portal) -> None:
    with_roles(site)
    form = {"token": make_token(SECRET, "roles", "oscar", NOW), "person": "alice", "role": "viewer"}
    form |= {"server": "creative", "instance": INSTANCES["creative"]}
    headers = maintainer() | {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin"}
    granted = handle(site.view, "POST", "/roles/grant", headers, urllib.parse.urlencode(form).encode())
    assert granted.headers["location"] == "/s/creative/access?m=role_granted"
    shown = page(site, "/roles").split("On one server")[1]
    assert 'name="back" value="roles"' in shown and f'name="instance" value="{INSTANCES["creative"]}"' in shown
    body = urllib.parse.urlencode(form | {"back": "roles"}).encode()
    revoked = handle(site.view, "POST", "/roles/revoke", headers, body)
    assert revoked.headers["location"] == "/roles?m=role_revoked"
    assert 'name="back" value="roles"' not in page(site, "/roles")


def test_the_profile_shows_the_account_only_when_it_is_not_the_name(site: Portal) -> None:
    assert "<dd><code>alice</code></dd>" not in page(site, "/profile", family())
    assert "<dd><code>lena</code></dd>" in page(site, "/profile", family("lena") | {"remote-name": "Lena L."})


def test_the_password_is_saved_by_a_green_button() -> None:
    profile = (PACKAGE / "templates" / "profile.html").read_text()
    assert '<button class="go">{{ icon("lock") }} {{ t("password_save") }}</button>' in profile


def test_every_tick_box_is_big_enough() -> None:
    for name in ("accounts.html", "log.html"):
        shown = (PACKAGE / "templates" / name).read_text()
        assert shown.count('type="checkbox"') == shown.count('<label class="check"><input type="checkbox"'), name


def test_the_look_s_details() -> None:
    css = (PACKAGE / "static" / "portal.css").read_text()
    # The nav on its own row on a computer, so what is under way keeps its place beside the person.
    assert ".menu-toggle ~ .nav{order:3;flex-basis:100%}" in css
    # Its list opens to the left of the chip, inside the window.
    assert ".running-body{left:auto;right:0}" in css
    # The console's prompt as high and as framed as its field.
    assert ".console-line .prompt{display:grid;place-items:center;margin-top:.3rem;padding:0 .7rem;" in css
    assert "border:3px solid var(--line)" in css.split(".console-line .prompt{")[1].split("}")[0]
    # The MOTD legend's dark codes on a light chip; a heading after a list or form has room.
    assert ".motd-legend :is(.mc-0,.mc-1,.mc-4,.mc-5,.mc-8){padding:0 .25rem;background:#d8d8d8}" in css
    assert "dl + h2,form + h2,ul + h2" in css
    # A phone's big button keeps its label on one line; links in rows are 24 px high at least.
    assert "@media (max-width:40rem){.big{font-size:1.1rem;" in css
    assert ".what a:not(.button):not(.badge),.back-link{display:inline-block;min-height:1.5rem}" in css
