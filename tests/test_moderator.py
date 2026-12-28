"""The moderator role (slice 14 of the Aternos roadmap): between manager and player, granted on a
server's access page; it starts, stops and restarts the server, reads its log, kicks and bans
players and makes backups, but changes no settings, operators, mods, sign-ups nor access. Like
owner and manager it counts for nothing on a host-managed server."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json

import pytest
from conftest import INSTANCES, NOW, Portal, family, text, with_roles
from test_policy import role_form

from minecraft_portal import policy

CREATIVE = {"server": "creative", "instance": INSTANCES["creative"]}


@pytest.fixture(name="moderated")
def fixture_moderated(site: Portal) -> Portal:
    """alice (a player by the groups) made creative's moderator by an admin."""
    with_roles(site)
    answer = role_form(
        site, "/roles/grant", "oscar", "family,maintainers", person="alice", role="moderator", **CREATIVE
    )
    assert answer.headers["location"] == "/s/creative/access?m=role_granted"
    return site


def written(site: Portal) -> list[str]:
    return [json.loads(path.read_text())["action"] for path in sorted((site.root / "control").glob("*.json"))]


def test_a_moderator_stops_and_restarts_but_changes_no_settings(moderated: Portal) -> None:
    site = moderated
    assert site.post("/server/stop", family("alice"), NOW, "server", "creative").status == 303
    assert written(site) == ["stop"]
    reply = site.post("/server/settings", family("alice"), NOW, "settings", "creative", difficulty="hard")
    assert written(site) == ["stop"] and reply.status == 403
    assert site.get("/s/creative/backups", family("alice")).status == 200
    assert site.get("/s/creative/access", family("alice")).status == 403
    assert site.get("/s/creative/options", family("alice")).status == 403


def test_the_server_page_says_who_moderates_and_offers_only_their_controls(moderated: Portal) -> None:
    shown = text(moderated.get("/s/creative/", family("alice")))
    assert "you moderate it" in shown and 'href="/s/creative/backups"' in shown
    assert 'action="/server/settings"' not in shown and 'value="op"' not in shown


def test_an_owner_offers_the_moderator_role(site: Portal) -> None:
    with_roles(site)
    role_form(site, "/roles/grant", "oscar", "family,maintainers", person="alice", role="owner", **CREATIVE)
    assert '<option value="moderator">moderator</option>' in text(site.get("/s/creative/access", family()))


def test_no_moderator_on_a_host_managed_server(site: Portal) -> None:
    with_roles(site)
    main = {"server": "main", "instance": INSTANCES["main"]}
    answer = role_form(site, "/roles/grant", "oscar", "family,maintainers", person="alice", role="moderator", **main)
    assert answer.headers["location"] != "/s/main/access?m=role_granted"
    assert policy.MODERATOR in policy.MANAGING_ROLES


def test_the_new_world_needs_its_own_permission() -> None:
    assert policy.SERVER_PERMISSIONS["server.worlds"] == policy.OWNER
    assert policy.SERVER_PERMISSIONS["server.files"] == policy.OWNER
