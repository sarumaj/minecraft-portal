"""The server page, the backups page and their writer (control): the server's state as the host
reports it (its status file, read as untrusted) for everyone signed in, the start for the family
and the maintainers (only while the server sleeps or is stopped, one at a time, a few an hour
each), the maintainers' stop, restart, players and settings, the world backups listed and
downloaded by the maintainers alone, a backup now and a restore; every request a small file the
host acts on, nothing reflected."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import os
import pathlib
import threading
import time
import urllib.parse
from typing import Any

import pytest
from conftest import CONTROL_PATHS, NOW, SECRET, Portal, family, handle, maintainer, make_config, stranger, text

from minecraft_portal import app as portal
from minecraft_portal import control, texts, ui
from minecraft_portal.security import make_token

STAMP = "2026-12-14T10:00:00Z"


def status(site: Portal, server: dict[str, Any] | None = None, **parts: Any) -> None:
    """The host's status file: the server's part (online with two players by default) and others."""
    entry: dict[str, Any] = {
        "state": "online",
        "players": ["Alex_1", "Bob_2"],
        "max_players": 20,
        "version": "1.21.11",
        "pack": "ourpack-1.3.mrpack",
        "sleep_minutes": 15,
        "updated": STAMP,
    } | (server or {})
    content = {"servers": {"main": {"server": entry} | parts}}
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))


def requests(site: Portal) -> list[dict[str, Any]]:
    folder = site.root / "control"
    return [json.loads(path.read_text()) for path in sorted(folder.glob("*.json"))]


def page(site: Portal, headers: dict[str, str], target: str = "/server") -> str:
    response = site.get(target, headers)
    assert response.status == 200
    return text(response)


def sleeping(site: Portal) -> None:
    status(site, {"state": "sleeping", "players": []})


# The server page.


def test_everyone_signed_in_sees_the_state_who_is_online_the_version_and_the_pack(site: Portal) -> None:
    status(site)
    shown = page(site, family())
    assert "online" in shown and "2 of 20 players online: Alex_1, Bob_2" in shown
    assert "Minecraft 1.21.11" in shown and "Modpack: ourpack-1.3.mrpack" in shown
    assert "after 15 minutes without players" in shown and "As of 2026-12-14 10:00 UTC." in shown
    # Running: nothing to start; the family has no stop, restart, players or settings.
    assert 'action="/server/start"' not in shown
    for action in ("/server/stop", "/server/restart", "/server/players", "/server/settings"):
        assert action not in shown
    assert '<a href="/server" aria-current="page">Server</a>' in shown
    assert 'href="/backups"' not in shown


def test_a_sleeping_server_offers_the_family_its_start(site: Portal) -> None:
    sleeping(site)
    shown = page(site, family())
    assert "sleeping" in shown and "Wake it up below" in shown
    assert 'action="/server/start"' in shown
    assert make_token(SECRET, "start", "anna", NOW) in shown
    assert "players online" not in shown


def test_the_maintainers_see_the_controls_the_players_and_the_settings(site: Portal) -> None:
    status(
        site,
        players={"ops": ["Bob_2"], "inventory_ops": ["Steve"], "bans": ["Griefer"]},
        settings={
            "values": {"difficulty": "hard", "gamemode": "survival", "pvp": "false", "view_distance": "12"},
            "locked": ["max_players"],
            "restart_pending": True,
        },
        requests={
            "20261214T095000Z-0123abcd": {"action": "restart", "by": "dawid", "created": STAMP, "state": "done",
                                          "message": "done"},
            "20261214T095500Z-0123abcd": {"action": "ban", "by": "maciej", "created": STAMP, "state": "failed",
                                          "message": "not_running"},
        },
    )  # fmt: skip
    shown = page(site, maintainer())
    for action in ("/server/stop", "/server/restart", "/server/players", "/server/settings"):
        assert f'action="{action}"' in shown
    assert 'href="/backups"' in shown and 'action="/server/start"' not in shown
    # Who is online, with kick, op (not for an operator) and ban.
    assert 'name="player" value="Alex_1"><button name="action" value="op"' in shown
    assert 'name="player" value="Bob_2"><button name="action" value="op"' not in shown
    assert 'name="player" value="Bob_2"><button name="action" value="deop"' in shown
    assert "Steve<small>set by the administrator</small>" in shown
    assert 'name="player" value="Griefer"><button name="action" value="pardon"' in shown
    # The settings as they apply, the inventory's not to be changed.
    assert '<option value="hard" selected>hard</option>' in shown
    assert '<option value="12" selected>12</option>' in shown
    assert '<select name="max_players" disabled>' in shown and "Set by the administrator." in shown
    assert "Changed settings apply at the next restart" in shown
    # The recent actions, the newest first, with the host's messages.
    assert shown.index("by maciej") < shown.index("by dawid")
    assert "The server does not run; start it first." in shown and "by maciej" in shown


def test_without_a_status_the_state_is_not_known_and_a_start_is_offered(site: Portal) -> None:
    shown = page(site, family())
    assert "not known" in shown and 'action="/server/start"' in shown
    shown = page(site, maintainer())
    assert '<option value="" selected>(not known)</option>' in shown and "Nothing yet." in shown


def test_an_old_status_says_so(site: Portal) -> None:
    status(site, {"updated": "2026-12-14T09:00:00Z"})
    assert "has not been updated since" in page(site, family())


@pytest.mark.parametrize(
    "content",
    [
        b"not json",
        b"[]",
        json.dumps({"server": "x", "players": [], "settings": 1, "requests": []}).encode(),
        json.dumps({"server": {"state": "exploded", "updated": "yesterday"}}).encode(),
    ],
)
def test_a_status_that_is_none_shows_nothing_of_it(site: Portal, content: bytes) -> None:
    (site.root / "control-status" / "status.json").write_bytes(content)
    shown = page(site, maintainer())
    # Nor at the top level, where the status of no server is.
    assert "not known" in shown and "exploded" not in shown


def test_what_the_status_holds_is_checked_and_escaped(site: Portal) -> None:
    status(
        site,
        {"players": ["Alex_1", "<script>", 3], "version": "<b>", "pack": "../x.mrpack", "max_players": True},
        players={"ops": ["<i>"], "bans": "Griefer"},
        settings={"values": {"difficulty": "brutal", "pvp": True, "view_distance": 99}, "locked": ["x", 1]},
        requests={
            "garbage": {"action": "start", "state": "done"},
            "20261214T095000Z-0123abcd": {"action": "explode", "state": "done"},
            "20261214T095100Z-0123abcd": {"action": "start", "state": "done", "message": "<script>",
                                          "by": "<b>", "created": "x"},
        },
    )  # fmt: skip
    shown = page(site, maintainer())
    assert "<script>" not in shown and "&lt;script&gt;" not in shown and "<b>" not in shown
    assert "1 of ? players online: Alex_1" in shown and "Modpack:" not in shown
    assert "Griefer" not in shown and "explode" not in shown
    assert "No details." in shown and "by ?" in shown


def test_strangers_get_no_server_page(site: Portal) -> None:
    assert site.get("/server", stranger()).status == 403
    assert site.get("/server", {}).status == 403


# The start.


def test_the_family_starts_a_sleeping_server(site: Portal) -> None:
    sleeping(site)
    response = site.post("/server/start", family())
    assert (response.status, response.headers["location"]) == (303, "/server?m=start_asked")
    [request] = requests(site)
    assert request == {"id": request["id"], "server": "main", "action": "start", "by": "anna", "created": STAMP}
    assert control.ID.fullmatch(request["id"]) and request["id"].startswith("20261214T100000Z-")
    # Whole and in place, readable by the host, nothing else left.
    path = site.root / "control" / f"{request['id']}.json"
    assert os.stat(path).st_mode & 0o777 == 0o640
    assert [p.name for p in (site.root / "control").iterdir()] == [path.name]
    assert "The server starts within a minute or two" in page(site, family(), "/server?m=start_asked")


@pytest.mark.parametrize("state", ["online", "starting", "busy"])
def test_a_running_or_changing_server_is_not_started(site: Portal, state: str) -> None:
    status(site, {"state": state})
    assert site.post("/server/start", family()).headers["location"] == "/server?m=server_running"
    assert not requests(site)


@pytest.mark.parametrize("state", ["sleeping", "stopped", "failed"])
def test_a_server_that_does_not_run_can_be_started(site: Portal, state: str) -> None:
    status(site, {"state": state})
    assert site.post("/server/start", family()).headers["location"] == "/server?m=start_asked"


def test_a_start_waiting_is_not_asked_for_twice(site: Portal) -> None:
    sleeping(site)
    site.post("/server/start", family())
    assert site.post("/server/start", family("maciej"), now=NOW + 1).headers["location"] == ("/server?m=start_waiting")
    # Once the host has finished it, another may come (the server went to sleep again).
    [first] = requests(site)
    status(
        site,
        {"state": "sleeping", "players": []},
        requests={first["id"]: {"action": "start", "state": "done", "message": "done"}},
    )
    assert site.post("/server/start", family("maciej"), now=NOW + 2).headers["location"] == "/server?m=start_asked"


def test_a_person_starts_at_most_a_few_times_an_hour(site: Portal) -> None:
    for minute in range(3):
        now = NOW + minute * 600
        assert site.post("/server/start", family(), now=now).headers["location"] == "/server?m=start_asked"
        finished = {r["id"]: {"action": "start", "state": "done", "message": "done"} for r in requests(site)}
        status(site, {"state": "sleeping", "players": []}, requests=finished)
    assert site.post("/server/start", family(), now=NOW + 1800).headers["location"] == "/server?m=start_limit"
    # Someone else may; and the person again an hour after their first.
    assert site.post("/server/start", family("maciej"), now=NOW + 1800).headers["location"] == ("/server?m=start_asked")
    finished = {r["id"]: {"action": "start", "state": "done", "message": "done"} for r in requests(site)}
    status(site, {"state": "sleeping", "players": []}, requests=finished)
    assert site.post("/server/start", family(), now=NOW + 3601).headers["location"] == "/server?m=start_asked"


def test_only_so_many_requests_wait(site: Portal) -> None:
    status(site)
    for second in range(control.WAITING_MAX):
        site.post("/server/players", maintainer(), now=NOW + second, action="kick", player="Alex_1")
    response = site.post("/server/players", maintainer(), now=NOW + 60, action="kick", player="Alex_1")
    assert response.headers["location"] == "/server?m=control_waiting"
    assert len(requests(site)) == control.WAITING_MAX


def test_strangers_start_nothing_and_a_wrong_token_or_another_site_is_refused(site: Portal) -> None:
    sleeping(site)
    assert site.post("/server/start", stranger()).status == 403
    assert site.post("/server/start", {}).status == 403
    assert site.post("/server/start", family(), token="1.x").headers["location"] == "/server?m=token"
    # A token of another form is no start's.
    other = make_token(SECRET, "server", "anna", NOW)
    assert site.post("/server/start", family(), token=other).headers["location"] == "/server?m=token"
    assert site.post("/server/start", family() | {"sec-fetch-site": "cross-site"}).status == 403
    assert not requests(site)


# The maintainers' controls.


@pytest.mark.parametrize("path", [path for path in CONTROL_PATHS if path != "/server/start"])
def test_the_family_changes_nothing_but_the_start(site: Portal, path: str) -> None:
    status(site)
    response = site.post(path, family(), action="kick", player="Alex_1", backup="a.tar.gz", difficulty="easy")
    assert response.status == 403
    assert not requests(site)


@pytest.mark.parametrize("action", ["stop", "restart"])
def test_a_maintainer_stops_or_restarts(site: Portal, action: str) -> None:
    status(site)
    response = site.post(f"/server/{action}", maintainer())
    assert response.headers["location"] == f"/server?m={action}_asked"
    [request] = requests(site)
    assert (request["action"], request["by"]) == (action, "dawid")


@pytest.mark.parametrize("action", control.PLAYER_ACTIONS)
def test_a_maintainer_acts_on_a_player(site: Portal, action: str) -> None:
    response = site.post("/server/players", maintainer(), action=action, player=" Alex_1 ")
    assert response.headers["location"] == "/server?m=player_asked"
    [request] = requests(site)
    assert (request["action"], request["player"]) == (action, "Alex_1")


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"action": "op", "player": "no way"}, "player_name"),
        ({"action": "op", "player": "ab"}, "player_name"),
        ({"action": "explode", "player": "Alex_1"}, "player_action"),
        ({"action": "start", "player": "Alex_1"}, "player_action"),
    ],
)
def test_a_player_action_or_name_not_allowed_is_refused(site: Portal, fields: dict[str, Any], message: str) -> None:
    assert site.post("/server/players", maintainer(), **fields).headers["location"] == f"/server?m={message}"
    assert not requests(site)


def test_only_the_settings_changed_on_the_page_are_sent(site: Portal) -> None:
    """A page shown before another maintainer's change does not undo it: what was left as shown
    is not sent."""
    status(site, settings={"values": {"difficulty": "hard", "pvp": "true"}})
    response = site.post(
        "/server/settings", maintainer(), difficulty="normal", shown_difficulty="normal", pvp="false", shown_pvp="true"
    )
    assert response.headers["location"] == "/server?m=settings_asked"
    assert requests(site)[0]["settings"] == {"pvp": "false"}
    shown = page(site, maintainer())
    assert '<input type="hidden" name="shown_difficulty" value="hard">' in shown
    assert '<input type="hidden" name="shown_max_players" value="">' in shown


def test_a_maintainer_changes_the_settings_but_those_the_inventory_sets(site: Portal) -> None:
    status(site, settings={"values": {}, "locked": ["max_players"]})
    response = site.post(
        "/server/settings", maintainer(), difficulty="hard", gamemode="creative", pvp="false",
        view_distance="12", simulation_distance="", max_players="50",
    )  # fmt: skip
    assert response.headers["location"] == "/server?m=settings_asked"
    [request] = requests(site)
    assert request["settings"] == {"difficulty": "hard", "gamemode": "creative", "pvp": "false", "view_distance": "12"}


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"difficulty": "brutal"}, "settings_invalid"),
        ({"gamemode": "spectator"}, "settings_invalid"),
        ({"view_distance": "64"}, "settings_invalid"),
        ({"simulation_distance": "2"}, "settings_invalid"),
        ({}, "settings_none"),
        ({"max_players": "20"}, "settings_none"),
    ],
)
def test_settings_not_allowed_are_refused(site: Portal, fields: dict[str, Any], message: str) -> None:
    status(site, settings={"locked": ["max_players"]})
    assert site.post("/server/settings", maintainer(), **fields).headers["location"] == f"/server?m={message}"
    assert not requests(site)


# The world backups.


def backups(site: Portal) -> None:
    folder = site.root / "backups"
    for name, size in (
        ("2026-12-10T080000Z-before-ourpack 1.2.tar.gz", 3_000_000),
        ("2026-12-12T090000Z-before-import-20261212T085900Z-0123abcd.tar.gz", 2_000_000),
        ("2026-12-13T100000Z-manual.tar.gz", 1_000),
        ("2026-12-13T110000Z-before-restore.tar.gz", 2_000),
        ("2026-12-14T120000Z-replaced.tar.gz", 3_000),
        ("minecraft-world.tar.gz", 4_000),
    ):
        (folder / name).write_bytes(b"\x1f\x8b" + b"w" * size)
    (folder / ".2026-12-15T000000Z-manual.tar.gz.tmp").write_bytes(b"incoming")
    (folder / "notes.txt").write_bytes(b"x")
    (folder / "2026-12-16T000000Z-a.tar.gz").symlink_to(site.root / "control-status")
    (folder / "2026-12-17T000000Z-b.tar.gz").mkdir()


def test_the_maintainers_see_the_backups_newest_first_with_why_and_their_size(site: Portal) -> None:
    backups(site)
    shown = page(site, maintainer(), "/backups")
    order = [
        "2026-12-14T120000Z-replaced", "2026-12-13T110000Z-before-restore", "2026-12-13T100000Z-manual",
        "2026-12-12T090000Z-before-import", "2026-12-10T080000Z-before-ourpack 1.2",
    ]  # fmt: skip
    assert [shown.index(name) for name in order] == sorted(shown.index(name) for name in order)
    assert "before a modpack switch, 3.0 MB" in shown and "before an import, 2.0 MB" in shown
    assert "backed up by hand" in shown and "before a restore" in shown
    assert "the world a restore by an administrator replaced" in shown and "2026-12-14 12:00 UTC" in shown
    # A backup without a time in its name gets its file's, and is called other.
    assert "minecraft-world.tar.gz" in shown and "other, 4.0 kB" in shown
    assert 'href="/backups/2026-12-10T080000Z-before-ourpack%201.2.tar.gz"' in shown
    assert 'action="/backups/restore"' in shown and 'action="/backups/create"' in shown
    for hidden in (".2026-12-15", "notes.txt", "2026-12-16", "2026-12-17"):
        assert hidden not in shown
    assert '<a href="/backups" aria-current="page">Backups</a>' in shown


def test_without_backups_the_page_says_so(site: Portal) -> None:
    assert "No backup yet." in page(site, maintainer(), "/backups")


def test_the_family_gets_no_backups_page_or_download(site: Portal) -> None:
    backups(site)
    response = site.get("/backups", family())
    assert response.status == 403 and "maintainers only" in text(response)
    assert site.get("/backups/2026-12-13T100000Z-manual.tar.gz", family()).status == 403
    assert site.get("/backups/2026-12-13T100000Z-manual.tar.gz", stranger()).status == 403
    assert site.get("/backups", {}).status == 403


def test_a_maintainer_downloads_a_backup_as_an_attachment(site: Portal) -> None:
    backups(site)
    response = site.get("/backups/2026-12-10T080000Z-before-ourpack%201.2.tar.gz", maintainer())
    assert response.status == 200 and response.body == b"\x1f\x8b" + b"w" * 3_000_000
    assert response.headers["content-type"] == "application/gzip"
    assert response.headers["content-disposition"] == (
        'attachment; filename="2026-12-10T080000Z-before-ourpack 1.2.tar.gz"; '
        "filename*=UTF-8''2026-12-10T080000Z-before-ourpack%201.2.tar.gz"
    )
    assert response.headers["content-length"] == "3000002"


@pytest.mark.parametrize(
    "name",
    [
        "2026-12-16T000000Z-a.tar.gz",
        "2026-12-17T000000Z-b.tar.gz",
        ".2026-12-15T000000Z-manual.tar.gz.tmp",
        "notes.txt",
        "..%2Fcontrol-status%2Fstatus.json",
        "nothing.tar.gz",
    ],
)
def test_only_a_listed_backup_is_downloaded(site: Portal, name: str) -> None:
    backups(site)
    assert site.get(f"/backups/{name}", maintainer()).status == 404


def test_a_backup_replaced_by_a_link_after_the_listing_is_not_followed(
    site: Portal, monkeypatch: pytest.MonkeyPatch
) -> None:
    backups(site)
    real = control.list_backups

    def listed(folder: pathlib.Path) -> list[control.Backup]:
        found = real(folder)
        target = folder / "2026-12-13T100000Z-manual.tar.gz"
        target.unlink()
        target.symlink_to(site.root / "control-status")
        return found

    monkeypatch.setattr(control, "list_backups", listed)
    assert site.get("/backups/2026-12-13T100000Z-manual.tar.gz", maintainer()).status == 404


def test_an_unreadable_backups_folder_is_a_503_page(site: Portal) -> None:
    (site.root / "backups").rmdir()
    assert site.get("/backups", maintainer()).status == 503


def test_a_maintainer_backs_up_now_and_restores(site: Portal) -> None:
    backups(site)
    assert site.post("/backups/create", maintainer()).headers["location"] == "/backups?m=backup_asked"
    response = site.post("/backups/restore", maintainer(), now=NOW + 1, backup="2026-12-13T100000Z-manual.tar.gz")
    assert response.headers["location"] == "/backups?m=restore_asked"
    backup, restore = requests(site)
    assert (backup["action"], restore["action"]) == ("backup", "restore")
    assert restore["backup"] == "2026-12-13T100000Z-manual.tar.gz" and restore["by"] == "dawid"


@pytest.mark.parametrize("name", ["../etc/passwd.tar.gz", "/x.tar.gz", "a/../b.tar.gz", ".hidden.tar.gz", "x.zip"])
def test_a_restore_of_no_backup_name_is_refused(site: Portal, name: str) -> None:
    assert site.post("/backups/restore", maintainer(), backup=name).headers["location"] == "/backups?m=backup_missing"
    assert not requests(site)


# The routes and the texts.


@pytest.mark.parametrize(
    ("mode", "method", "target", "status_code"),
    [
        ("view", "GET", "/server", 200),
        ("view", "GET", "/backups", 200),
        ("view", "POST", "/server", 405),
        ("control", "GET", "/server", 404),
        ("control", "GET", "/backups", 404),
        ("control", "GET", "/backups/a.tar.gz", 404),
        ("control", "POST", "/join", 404),
        ("control", "POST", "/import/upload", 404),
        ("control", "POST", "/packs/delete", 404),
        ("decide", "GET", "/server", 404),
        ("imports", "GET", "/backups", 404),
        *(("view", "POST", path, 404) for path in CONTROL_PATHS),
        *(("imports", "POST", path, 404) for path in CONTROL_PATHS),
    ],
)
def test_the_control_mode_and_view_answer_their_own_routes_alone(
    site: Portal, mode: str, method: str, target: str, status_code: int
) -> None:
    assert handle(getattr(site, mode), method, target, maintainer()).status == status_code


@pytest.mark.parametrize("path", CONTROL_PATHS)
@pytest.mark.parametrize("mode", ["view", "control", "packs"])
def test_a_get_of_a_control_path_leads_to_its_page(site: Portal, mode: str, path: str) -> None:
    response = handle(getattr(site, mode), "GET", path, maintainer())
    page_path = "/backups" if path.startswith("/backups") else "/server"
    assert (response.status, response.headers["location"]) == (303, page_path)


def test_the_control_mode_answers_its_health_check_with_the_security_headers(site: Portal) -> None:
    response = handle(site.control, "GET", "/healthz")
    assert (response.status, response.body) == (200, b"ok\n")
    assert "default-src 'none'" in response.headers["content-security-policy"]


def test_every_host_message_action_and_state_has_a_text() -> None:
    for key in control.MESSAGES:
        assert "ctl_" + key in texts.TEXTS, key
    for key in control.ACTIONS:
        assert "action_" + key in texts.TEXTS, key
    for key in (*control.STATES, "unknown"):
        assert "server_state_" + key in texts.TEXTS and "server_is_" + key in texts.TEXTS, key
    for key in control.REQUEST_STATES:
        assert "request_state_" + key in texts.TEXTS, key
    for key, values in control.SETTINGS.items():
        assert "setting_" + key in texts.TEXTS, key
        assert all("value_" + value in texts.TEXTS for value in values if not value.isdigit()), key
    for key in ("pack", "import", "restore", "manual", "replaced", "other"):
        assert "backup_reason_" + key in texts.TEXTS, key
    keys = {
        "start_asked", "stop_asked", "restart_asked", "settings_asked", "player_asked", "backup_asked",
        "restore_asked", "server_running", "start_waiting", "start_limit", "control_waiting", "settings_invalid",
        "settings_none", "player_action", "player_name", "backup_missing",
    }  # fmt: skip
    assert keys <= ui.MESSAGES
    assert [ui.server_state_class(state) for state in (*control.STATES, "")] == [
        "approved", "pending", "removed", "removed", "denied", "pending", "removed"
    ]  # fmt: skip


def test_an_unreadable_control_folder_refuses_the_start_with_a_503(site: Portal) -> None:
    sleeping(site)
    (site.root / "control").rmdir()
    assert site.post("/server/start", family()).status == 503


def test_a_request_not_as_written_here_is_left_out(site: Portal) -> None:
    folder = site.root / "control"
    good = {"id": "20261214T100000Z-0123abcd", "action": "start", "by": "anna", "created": STAMP}
    (folder / "20261214T100000Z-0123abcd.json").write_text(json.dumps(good))
    (folder / "20261214T100100Z-0123abcd.json").write_text(json.dumps(good))
    (folder / "20261214T100200Z-0123abcd.json").write_text("[]")
    (folder / "20261214T100300Z-0123abcd.json").write_text("{")
    (folder / "garbage.json").write_text(json.dumps(good))
    (folder / "20261214T100400Z-0123abcd.json").symlink_to(folder / "20261214T100000Z-0123abcd.json")
    assert [r["id"] for r in control.list_requests(folder)] == ["20261214T100000Z-0123abcd"]


def test_two_starts_at_once_leave_one_request(site: Portal, monkeypatch: pytest.MonkeyPatch) -> None:
    """The checks and the write under the folder's lock: a second start that comes while the
    first is being written waits for it, then finds it waiting."""
    sleeping(site)
    real = control.write_request
    second: list[str] = []

    def writing(*args: Any) -> str:
        if not second:
            second.append("")
            # Another start meanwhile, from another thread: it must wait for the lock.
            thread = threading.Thread(
                target=lambda: second.append(site.post("/server/start", family("maciej")).headers["location"])
            )
            thread.start()
            thread.join(0.5)
            assert thread.is_alive()
            result = real(*args)
            second.append(str(thread))
            return result
        return real(*args)

    monkeypatch.setattr(control, "write_request", writing)
    assert site.post("/server/start", family()).headers["location"] == "/server?m=start_asked"
    for _ in range(100):
        if "/server?m=start_waiting" in second:
            break
        time.sleep(0.05)
    assert "/server?m=start_waiting" in second
    assert len(requests(site)) == 1


@pytest.mark.parametrize("user", ["a" * 65, "anna smith", "ä"])
def test_a_person_whose_name_cannot_be_written_asks_nothing(site: Portal, user: str) -> None:
    sleeping(site)
    response = site.post("/server/start", family(user))
    assert response.status == 403 and "Your account name cannot be used here" in text(response)
    assert not requests(site)


def test_a_status_with_no_such_day_or_odd_locks_is_read_as_far_as_it_is_right(site: Portal) -> None:
    status(site, {"updated": "2026-02-31T12:00:00Z"}, settings={"locked": [{}, ["x"], "pvp"]})
    shown = page(site, maintainer())
    assert "has not been updated since" in shown
    assert '<select name="pvp" disabled>' in shown


def test_a_request_names_its_server_and_only_a_known_one(site: Portal) -> None:
    sleeping(site)
    response = site.post("/server/start", family(), server="other")
    assert response.headers["location"] == "/server?m=server_unknown"
    assert site.get("/server?server=other", family()).status == 404
    assert 'name="server" value="main"' in page(site, family())
    assert not requests(site)


def test_each_server_has_its_own_status_and_starts(tmp_path: pathlib.Path) -> None:
    """Several servers (SERVERS): the status and the start's rules per server, one folder."""
    for folder in ("control", "control-status", "backups", "branding"):
        (tmp_path / folder).mkdir()
    entry: dict[str, Any] = {"state": "sleeping", "players": [], "updated": STAMP}
    (tmp_path / "control-status" / "status.json").write_text(
        json.dumps({"servers": {"main": {"server": entry}, "two": {"server": entry | {"state": "online"}}}})
    )
    view = portal.create_app(make_config(tmp_path, "view", servers=("main", "two")))
    writer = portal.create_app(make_config(tmp_path, "control", servers=("main", "two")))
    assert "Wake it up below" in text(handle(view, "GET", "/server", family()))
    assert "The server runs" in text(handle(view, "GET", "/server?server=two", family()))
    assert 'name="server" value="two"' in text(handle(view, "GET", "/server?server=two", maintainer()))
    form = {"token": make_token(SECRET, "start", "anna", NOW), "server": "two"}
    headers = family() | {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin"}
    body = urllib.parse.urlencode(form).encode()
    assert handle(writer, "POST", "/server/start", headers, body).headers["location"] == (
        "/server?m=server_running&server=two"
    )
    body = urllib.parse.urlencode(form | {"server": "main"}).encode()
    assert handle(writer, "POST", "/server/start", headers, body).headers["location"] == "/server?m=start_asked"
    assert [r["server"] for r in control.list_requests(tmp_path / "control")] == ["main"]
