"""One confirmation pattern (confirm.html): every action that disconnects, locks out, takes a
right back, deletes something shared or switches a server's modpack opens a red confirmation that
says what happens, with a red button naming whom it hits; a rename is the same disclosure, plain."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import pathlib
import re

import pytest
from conftest import Portal, maintainer, text
from test_accounts import Issuer, fixture_issuer, handle, make_friend, session
from test_players import status

# The accounts tests' fixture, used here by its name (issuer).
__all__ = ["fixture_issuer"]

TEMPLATES = pathlib.Path(__file__).parent.parent / "src" / "minecraft_portal" / "templates"


def confirmed(name: str, marker: str) -> bool:
    """Whether the template's marker (a button) is inside a {% call confirm(...) %} block."""
    source = (TEMPLATES / name).read_text()
    blocks = re.findall(r"\{% call confirm\((.*?)\{% endcall %\}", source, re.S)
    return any(marker in block for block in blocks)


@pytest.mark.parametrize(
    ("name", "marker"),
    [
        ("server.html", 'value="kick" class="danger"'),
        ("access.html", 'action="/servers/revoke"'),
        ("access.html", 'action="/roles/revoke"'),
        ("roles.html", 'action="/roles/revoke"'),
        ("log.html", 'name="action" value="remove"'),
        ("modpack.html", 'action="/packs/modrinth"'),
        ("accounts.html", 'value="disable" class="danger"'),
        ("accounts.html", 'value="rename"'),
    ],
)
def test_each_action_that_hurts_is_behind_a_confirmation(name: str, marker: str) -> None:
    assert confirmed(name, marker)


def test_kick_asks_first_and_names_the_player(site: Portal) -> None:
    status(site)
    page = text(site.get("/s/main", maintainer()))
    assert '<span class="when-closed">Kick…</span><span class="when-open">Do not kick</span>' in page
    assert "Alex_1 is disconnected at once" in page
    assert '<button name="action" value="kick" class="danger">Kick Alex_1</button>' in page


def test_switching_to_vanilla_is_red(site: Portal) -> None:
    page = text(site.get("/s/main/packs", maintainer()))
    assert '<button class="danger">Switch</button>' in page and '<button class="go">Switch</button>' not in page


def test_disable_asks_first_and_rename_is_plain(site: Portal, issuer: Issuer) -> None:
    _, _, cookie = make_friend(site, issuer, "Sam Smith")
    shown = text(handle(site.view, "GET", "/accounts", session(cookie)))
    assert "Sam Smith can no longer sign in" in shown
    assert re.search(r'<button name="action" value="disable" class="danger">Disable Sam Smith</button>', shown)
    assert 'value="disable" class="quiet small"' not in shown
    assert '<details class="confirm plain"><summary><span class="when-closed">Rename…</span>' in shown
