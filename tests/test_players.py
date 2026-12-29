"""The players (slice 8 of the Aternos roadmap): a name let in at once by a server's managers (a
request and its approval, the whitelist job unchanged), the server's own whitelist and ban lists
as the host reads them back, a ban's reason, IP bans and one player's data deleted by the owner
and the admins alone; every action a control request the host checks again."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import re
from typing import Any

import pytest
from conftest import INSTANCES, NOW, SECRET, Portal, family, maintainer, text

from minecraft_portal import control
from minecraft_portal.imports import stamp
from minecraft_portal.security import make_token


def status(site: Portal, server: str = "main", state: str = "online", **players: Any) -> None:
    entry: dict[str, Any] = {"state": state, "players": ["Alex_1"], "updated": stamp(NOW)}
    content = {"servers": {server: {"instance": INSTANCES[server], "server": entry, "players": players}}}
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))


def written(site: Portal) -> list[dict[str, Any]]:
    return [json.loads(path.read_text()) for path in sorted((site.root / "control").glob("*.json"))]


def manager() -> dict[str, str]:
    return family("milo")


def player(site: Portal, headers: dict[str, str], server: str = "main", **form: Any) -> str:
    answer = site.post("/server/players", headers, server=server, **form)
    assert answer.status == 303
    return answer.headers["Location"]


# A name let in at once.


def direct_form(site: Portal, headers: dict[str, str], server: str, name: str) -> dict[str, Any]:
    shown = text(site.get(f"/s/{server}/join", headers))
    [request_id] = re.findall(
        r'name="direct" value="1">\s*<input type="hidden" name="id" value="([0-9a-f]{16})">', shown
    )
    user = headers["remote-user"]
    return {
        "token": make_token(SECRET, "request", user, NOW),
        "decide_token": make_token(SECRET, "decide", user, NOW),
        "direct": "1",
        "id": request_id,
        "action": "approve",
        "name": name,
    }


def test_a_manager_lets_a_name_in_at_once(site: Portal) -> None:
    status(site, "creative")
    form = direct_form(site, manager(), "creative", "Sunny_Builder")
    answer = site.post("/join", manager(), server="creative", **form)
    assert answer.status == 307 and answer.headers["Location"] == "/join/decide"
    decided = site.post("/join/decide", manager(), server="creative", **form)
    assert decided.headers["Location"] == "/s/creative/join?m=decided"
    [state] = site.states("creative")
    assert state["name"] == "Sunny_Builder" and state["status"] == "approved"
    assert state["requested_by"] == "milo" and state["kind"] == "friend"
    # No address: nobody is to be mailed for a name a manager let in themselves.
    assert (state["requested_by_email"], state["requested_by_email_verified"]) == ("", False)


def test_a_name_let_in_twice_or_taken_is_refused(site: Portal) -> None:
    status(site, "creative")
    form = direct_form(site, manager(), "creative", "Sunny_Builder")
    site.post("/join", manager(), server="creative", **form)
    again = site.post("/join", manager(), server="creative", **form)
    assert again.headers["Location"] == "/s/creative/join?m=stale"
    other = direct_form(site, manager(), "creative", "sunny_builder")
    assert site.post("/join", manager(), server="creative", **other).headers["Location"] == "/s/creative/join?m=taken"


def test_a_family_member_cannot_let_a_name_in(site: Portal) -> None:
    form = direct_form(site, maintainer(), "main", "Sunny_Builder")
    form["token"] = make_token(SECRET, "request", "alice", NOW)
    assert site.post("/join", family(), **form).status == 403
    assert not site.states("main")


def test_the_join_page_shows_the_servers_own_whitelist(site: Portal) -> None:
    # Alex is always let in on main (RESERVED, conftest).
    status(site, whitelist=["Alex", "Console_Guy", "bad name"])
    shown = text(site.get("/s/main/join", maintainer()))
    assert "On the server&#39;s whitelist now" in shown
    entry = shown.split("<strong>Console_Guy</strong>")[1][:120]
    assert "added on the server" in entry
    assert "bad name" not in shown
    assert "Added on the server" not in shown.split("<strong>Alex</strong>")[1][:60]


# Bans: a reason, the server's list with its details.


def test_a_ban_carries_its_reason(site: Portal) -> None:
    status(site)
    assert player(site, maintainer(), action="ban", player="Griefer", reason="  took  the  diamonds ")
    [request] = written(site)
    assert request["action"] == "ban" and request["player"] == "Griefer" and request["reason"] == "took the diamonds"
    assert "role" not in request


@pytest.mark.parametrize("reason", ['say "hi"', "costs $5", "§cred", "x" * 101, "back\\slash"])
def test_a_reason_not_allowed_is_refused(site: Portal, reason: str) -> None:
    status(site)
    assert player(site, maintainer(), action="ban", player="Griefer", reason=reason) == "/s/main/?m=player_reason"
    assert not written(site)


def test_the_ban_list_shows_when_by_whom_and_why(site: Portal) -> None:
    ban_list = [
        {
            "name": "Griefer",
            "created": "2026-12-13T10:00:00Z",
            "source": "milo",
            "reason": "griefing",
            "expires": "forever",
        },
        {"name": "Spam_Bot", "reason": "<script>", "created": "yesterday"},
        {"name": "not a name"},
    ]
    status(site, bans=["Old_Name"], ban_list=ban_list)
    shown = text(site.get("/s/main/", maintainer()))
    assert "Reason: griefing" in shown and "by milo" in shown
    assert "Reason: &lt;script&gt;" in shown
    assert "Old_Name" not in shown and "not a name" not in shown


def test_without_the_ban_list_the_names_are_shown(site: Portal) -> None:
    status(site, bans=["Old_Name"])
    assert "<strong>Old_Name</strong>" in text(site.get("/s/main/", maintainer()))


# IP bans and one player's data: the owner and the admins alone.


def test_the_owner_bans_an_online_players_address(site: Portal) -> None:
    status(site, "creative")
    location = player(site, maintainer(), "creative", action="ban_ip", player="Alex_1", reason="alts")
    assert location.startswith("/s/creative/?m=player_asked")
    [request] = written(site)
    assert request["action"] == "ban_ip" and request["reason"] == "alts" and request["role"] in ("owner", "admin")


def test_an_address_is_banned_only_while_the_player_is_online(site: Portal) -> None:
    status(site, "creative")
    assert player(site, maintainer(), "creative", action="ban_ip", player="Gone") == "/s/creative/?m=player_not_online"


def test_a_manager_neither_bans_addresses_nor_sees_them(site: Portal) -> None:
    status(site, "creative", ip_bans=[{"ip": "203.0.113.7", "reason": "alts"}])
    assert player(site, manager(), "creative", action="ban_ip", player="Alex_1") == "/s/creative/?m=player_owners"
    assert player(site, manager(), "creative", action="pardon_ip", ip="203.0.113.7") == "/s/creative/?m=player_owners"
    assert player(site, manager(), "creative", action="reset_player", player="Alex_1", confirm="Alex_1") == (
        "/s/creative/?m=player_owners"
    )
    assert not written(site)
    shown = text(site.get("/s/creative/", manager()))
    assert "203.0.113.7" not in shown and 'value="ban_ip"' not in shown and 'value="reset_player"' not in shown


def test_the_owner_sees_the_banned_addresses_and_lifts_a_listed_one(site: Portal) -> None:
    status(site, "creative", ip_bans=[{"ip": "203.0.113.7", "reason": "alts"}, {"ip": "1.2.3.4; rm"}])
    shown = text(site.get("/s/creative/", maintainer()))
    assert "<code>203.0.113.7</code>" in shown and "1.2.3.4; rm" not in shown
    assert player(site, maintainer(), "creative", action="pardon_ip", ip="198.51.100.1") == (
        "/s/creative/?m=player_unknown_ip"
    )
    player(site, maintainer(), "creative", action="pardon_ip", ip="203.0.113.7")
    assert written(site)[0]["ip"] == "203.0.113.7"


def test_a_players_data_is_deleted_only_while_stopped_with_the_name_typed_again(site: Portal) -> None:
    status(site)
    form = {"action": "reset_player", "player": "Alex_1", "confirm": "alex_1"}
    assert player(site, maintainer(), **form) == "/s/main/?m=player_reset_running"
    status(site, state="stopped")
    assert player(site, maintainer(), **form | {"confirm": "Alex"}) == "/s/main/?m=player_confirm"
    player(site, maintainer(), **form)
    [request] = written(site)
    assert request["action"] == "reset_player" and request["player"] == "Alex_1" and "confirm" not in request


def test_the_host_reports_of_bans_are_checked() -> None:
    found = control.bans_of(
        [{"ip": "::1", "source": "x\x1b", "expires": "2027-01-01T00:00:00Z"}, "junk", {"ip": "999"}], "ip", control.IP
    )
    assert found == (control.Ban("::1", expires="2027-01-01T00:00:00Z"),)
    assert control.bans_of({"ip": "::1"}, "ip", control.IP) is None


# Codex review of slice 8.


def test_a_players_data_is_not_deleted_on_an_old_or_missing_status(site: Portal) -> None:
    form = {"action": "reset_player", "player": "Alex_1", "confirm": "Alex_1"}
    assert player(site, maintainer(), **form) == "/s/main/?m=player_reset_running"
    status(site, state="busy")
    assert player(site, maintainer(), **form) == "/s/main/?m=player_reset_running"
    status(site, state="stopped")
    assert player(site, maintainer(), now=NOW + 3600, **form) == "/s/main/?m=player_reset_running"
    assert not written(site)


def test_the_name_form_sends_nothing_on_enter_and_the_reset_has_its_own_form(site: Portal) -> None:
    status(site, state="stopped")
    shown = text(site.get("/s/main/", maintainer()))
    name_form = shown.split('id="player-name"')[0].rsplit("<form", 1)[1]
    assert '<button type="submit" disabled hidden' in name_form
    reset_form = shown.split('value="reset_player"')[0].rsplit("<form", 1)[1]
    assert 'name="player"' in reset_form and 'name="confirm"' in reset_form and 'value="op"' not in reset_form


def test_addresses_in_a_players_ban_are_masked_and_bad_ones_left_out() -> None:
    entry = {"name": "Griefer", "reason": "from 203.0.113.7", "source": "2001:db8::1"}
    found = control.bans_of([entry], "name", control.PLAYER)
    assert found
    ban = found[0]
    assert "203.0.113.7" not in ban.reason and "2001:db8::1" not in ban.source
    assert control.bans_of([{"ip": "999.1.1.1"}, {"ip": ":::"}, {"ip": "x\ud800"}], "ip", control.IP) == ()
    assert control.bans_of([{"name": "Griefer", "reason": "a\ud800"}], "name", control.PLAYER) == (
        control.Ban("Griefer"),
    )


def test_a_direct_name_with_an_old_approval_token_leaves_no_request(site: Portal) -> None:
    status(site, "creative")
    form: dict[str, Any] = direct_form(site, manager(), "creative", "Sunny_Builder") | {"decide_token": "old"}
    assert site.post("/join", manager(), server="creative", **form).headers["Location"] == "/s/creative/join?m=token"
    form = direct_form(site, manager(), "creative", " Sunny_Builder")
    assert site.post("/join", manager(), server="creative", **form).headers["Location"] == "/s/creative/join?m=name"
    assert not site.states("creative")


def test_long_player_lists_are_folded_with_their_counts(site: Portal) -> None:
    status(site, ops=["Alex_1"], bans=[f"Griefer_{n}" for n in range(12)])
    shown = text(site.get("/s/main", maintainer()))
    # Short lists open, a long one folded; each with its count.
    assert '<details class="fold" open><summary>Online now <span class="fold-count">1</span></summary>' in shown
    assert '<details class="fold" open><summary>Operators <span class="fold-count">1</span></summary>' in shown
    assert '<details class="fold"><summary>Banned <span class="fold-count">12</span></summary>' in shown
    assert '<details class="fold"><summary>Someone not online</summary>' in shown
