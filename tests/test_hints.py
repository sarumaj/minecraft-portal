"""The operators' and managers' hints: next to "Make operator" what an operator is and where a
server's management is given; "Make operator and manager" where the player's person may be made
manager (a role in the portal's database, then the operator's request in the control mode: one
form, passed on by a 307), else why not; and on the access page the operators whose person could
manage the server."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import urllib.parse

import pytest
from conftest import (
    with_roles,
    INSTANCES,
    NOW,
    SECRET,
    Portal,
    family,
    handle,
    maintainer,
    routes_of,
    text,
)

from minecraft_portal import control, policy
from minecraft_portal.security import make_token

STAMP = "2026-12-14T10:00:00Z"


@pytest.fixture(name="roles")
def fixture_roles(site: Portal) -> Portal:
    """The site with the portal's database in view and the snapshot in every mode, two players online
    on both servers (Steve is alice's: people.json), nobody an operator yet."""
    with_roles(site)
    entry = {"server": {"state": "online", "players": ["Steve", "Bob_2"], "max_players": 8, "updated": STAMP}}
    content = {"servers": {"main": entry, "creative": entry | {"players": {"ops": ["Steve"]}}}}
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))
    return site


def test_the_players_card_says_what_an_operator_is(roles: Portal) -> None:
    shown = text(roles.get("/s/main/", maintainer()))
    assert "Operators use the game&#39;s commands in Minecraft itself" in shown and "Access page" in shown


def test_make_operator_and_manager_where_the_person_may_manage(roles: Portal) -> None:
    status = json.loads((roles.root / "control-status" / "status.json").read_text())
    status["servers"]["creative"]["players"] = {"ops": []}
    (roles.root / "control-status" / "status.json").write_text(json.dumps(status))
    shown = text(roles.get("/s/creative/", maintainer()))
    assert "Make operator and manager" in shown and 'name="person" value="alice"' in shown
    # Bob_2: nobody here is known to play as him, said once above the list, not in his row.
    assert shown.count("Players nobody here is known to play as can be made operators only") == 1
    # main: the maintainers alone run it.
    assert "The maintainers alone run this server: operator only." in text(roles.get("/s/main/", maintainer()))
    # A manager makes operators, not managers.
    database = routes_of(roles.view).database
    assert database is not None
    database.grant(policy.Grant("milo", "manager", "creative", INSTANCES["creative"]), "oscar", NOW)
    milo = text(roles.get("/s/creative/", family("milo")))
    assert "Make operator and manager" not in milo and "Only the server&#39;s owners and the maintainers" in milo


def test_the_combined_form_grants_then_goes_on_to_the_operator(roles: Portal) -> None:
    form = {
        "token": make_token(SECRET, "roles", "oscar", NOW),
        "server": "creative",
        "instance": INSTANCES["creative"],
        "person": "alice",
        "role": "manager",
        "then": "op",
        "players_token": make_token(SECRET, "players", "oscar", NOW),
        "player": "Steve",
        "action": "op",
    }
    headers = maintainer() | {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin"}
    body = urllib.parse.urlencode(form).encode()
    answer = handle(roles.view, "POST", "/roles/grant", headers, body)
    assert answer.status == 307 and answer.headers["location"] == "/server/players"
    database = routes_of(roles.view).database
    assert database is not None
    assert policy.Grant("alice", "manager", "creative", INSTANCES["creative"]) in [g for g, _, _ in database.grants()]
    # The browser sends the same form to the control mode, which checks it by its own token.
    answer = handle(roles.control, "POST", "/server/players", headers, body)
    assert answer.headers["location"].split("&c=")[0] == "/s/creative/?m=player_asked"
    [request] = control.list_requests(roles.root / "control")
    assert (request["action"], request["player"], request["by"]) == ("op", "Steve", "oscar")
    # The roles' token alone is no players' token.
    bad = urllib.parse.urlencode(form | {"players_token": "1.x"}).encode()
    assert handle(roles.control, "POST", "/server/players", headers, bad).headers["location"].endswith("m=token")


def test_the_access_page_offers_the_operators_as_managers(roles: Portal) -> None:
    shown = text(roles.get("/s/creative/access", maintainer()))
    assert "Operators who could manage it" in shown and "alice plays as Steve" in shown
    database = routes_of(roles.view).database
    assert database is not None
    database.grant(policy.Grant("alice", "manager", "creative", INSTANCES["creative"]), "oscar", NOW)
    assert "Operators who could manage it" not in text(roles.get("/s/creative/access", maintainer()))
