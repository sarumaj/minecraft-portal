"""Waiting without guessing: a form sent once (a second restart, backup or restore refused while
the first is not finished), a control request shown as sent until the host lists it, the
backups page's row for a backup being made, the access and deleted pages refreshed until the
host answers, and the states /progress reports so that a change made anywhere shows (the
host's list of requests, the players, the backups)."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import pathlib
from typing import Any

import pytest
from conftest import NOW, Portal, family, maintainer, servers_status, text

from minecraft_portal import texts
from minecraft_portal.imports import stamp

STAMP = stamp(NOW)
SCRIPT = pathlib.Path(texts.__file__).parent / "static" / "portal.js"


def status(site: Portal, server: dict[str, Any] | None = None, **parts: Any) -> None:
    entry: dict[str, Any] = {"state": "online", "players": ["Alex_1"], "max_players": 20, "updated": STAMP}
    content = {"servers": {"main": {"server": entry | (server or {})} | parts}}
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))


def asked_id(location: str) -> str:
    assert "&c=" in location, location
    return location.split("&c=")[1]


def watched(page: str) -> dict[str, str]:
    return dict(pair.split("=", 1) for pair in page.split('data-watch="')[1].split('"')[0].split())


def progress_states(site: Portal, headers: dict[str, str]) -> dict[str, str]:
    return json.loads(site.get("/progress", headers).body)["states"]


# A form sent once.


@pytest.mark.parametrize(
    ("path", "backup"),
    [
        ("/server/restart", ""),
        ("/server/stop", ""),
        ("/backups/create", ""),
        ("/backups/restore", "2026-12-13T100000Z-manual.tar.gz"),
    ],
)
def test_a_second_request_of_the_same_action_waits_for_the_first(site: Portal, path: str, backup: str) -> None:
    status(site)
    first = site.post(path, maintainer(), backup=backup).headers["location"]
    assert "_asked&c=" in first
    second = site.post(path, maintainer(), now=NOW + 1, backup=backup).headers["location"]
    assert second.endswith("?m=action_waiting") and "&c=" not in second
    assert len(list((site.root / "control").glob("*.json"))) == 1
    # Once the host has done it, it may be asked for again.
    action = {"/backups/create": "backup", "/backups/restore": "restore"}.get(path, path.rsplit("/", 1)[1])
    status(site, requests={asked_id(first): {"action": action, "by": "oscar", "state": "done"}})
    assert "_asked&c=" in site.post(path, maintainer(), now=NOW + 2, backup=backup).headers["location"]


def test_other_actions_and_other_servers_are_not_held_back(site: Portal) -> None:
    status(site)
    assert "restart_asked" in site.post("/server/restart", maintainer()).headers["location"]
    assert "backup_asked" in site.post("/backups/create", maintainer(), now=NOW + 1).headers["location"]
    assert (
        "player_asked" in site.post("/server/players", maintainer(), action="kick", player="Alex_1").headers["location"]
    )
    assert (
        "player_asked"
        in site.post("/server/players", maintainer(), now=NOW + 2, action="kick", player="Alex_1").headers["location"]
    )
    assert "restart_asked" in site.post("/server/restart", maintainer(), server="creative").headers["location"]


def test_the_script_marks_a_sent_form_and_drops_a_second_submit() -> None:
    script = SCRIPT.read_text()
    assert 'document.addEventListener("submit", sending)' in script
    assert "event.submitter" in script and "form.dataset.sending" in script and "event.preventDefault()" in script
    # The button is not disabled: it would no longer send its name and value.
    handler = script.split("function sending")[1].split("function sent(")[0]
    assert "aria-disabled" in handler and ".disabled" not in handler


def test_every_page_carries_the_sending_text(site: Portal) -> None:
    status(site)
    assert '<main id="main" data-sending="Sending…"' in text(site.get("/s/main/", family()))


# A request shown as sent until the host lists it.


def test_a_request_just_sent_shows_as_sent_and_keeps_the_page_polling(site: Portal) -> None:
    status(site)
    location = site.post("/server/restart", maintainer()).headers["location"]
    request_id = asked_id(location)
    page = text(site.get(location, maintainer()))
    assert f'data-op="sent-{request_id}"' in page and "Sent: waiting for the server to take it." in page
    assert "data-busy" in page and '<noscript><meta http-equiv="refresh" content="15"></noscript>' in page
    # Its key is no watched one (/progress never reports it): the host's list ends it.
    assert f"sent-{request_id}" not in watched(page) and watched(page)["requests-main"] == "none"
    status(site, requests={request_id: {"action": "restart", "by": "oscar", "state": "queued", "created": STAMP}})
    listed = text(site.get(location, maintainer()))
    assert "sent-" not in listed and 'data-op="server-main"' in listed
    assert watched(listed)["requests-main"] != "none"
    assert watched(listed)["requests-main"] == progress_states(site, maintainer())["requests-main"]


def test_a_sent_request_waits_behind_the_job_under_way_and_says_when_it_is_late(site: Portal) -> None:
    status(site, {"state": "busy"})
    location = site.post("/server/restart", maintainer()).headers["location"]
    page = text(site.get(location, maintainer()))
    assert "Sent: it waits until the job under way has ended." in page
    late = text(site.get(location, maintainer(), now=NOW + 600))
    assert "Sent at 2026-12-14 10:00 UTC and not taken yet" in late and 'class="op stale"' in late
    # An old link shows nothing; neither does an id of no request.
    assert "sent-" not in text(site.get(location, maintainer(), now=NOW + 4000))
    assert "sent-" not in text(site.get("/s/main/?m=restart_asked&c=nonsense", maintainer()))


def test_the_players_and_the_requests_are_watched_so_changes_elsewhere_show(site: Portal) -> None:
    status(site)
    page = text(site.get("/s/main/", family()))
    assert watched(page)["players-main"] == "1"
    # Nothing under way: the page watches (the script looks again every minute) without polling.
    assert "data-poll" not in page
    status(site, {"players": ["Alex_1", "Bob_2"]})
    assert progress_states(site, family())["players-main"] == "2"
    assert "Bob_2" not in site.get("/progress", family()).body.decode()


def test_the_script_slows_down_instead_of_stopping_and_never_reloads_over_work() -> None:
    script = SCRIPT.read_text()
    assert "SLOWEST_MS = 60000" in script and "round < (main.hasAttribute" not in script
    assert "function busyHere()" in script and "details.confirm[open]" in script
    assert "if (busyHere()) {" in script and "showNews(" in script
    assert "answer.status === 401 || answer.status === 403" in script and "signedOut = true" in script


def test_the_news_line_is_on_the_pages_that_watch(site: Portal) -> None:
    status(site)
    page = text(site.get("/s/main/", family()))
    assert 'class="callout news" aria-live="polite" data-news' in page and "This page has news." in page
    assert "Your sign-in has ended" in page and " hidden>" in page.split("data-news")[1].split("</p>")[0]


# The backups page.


def test_a_backup_being_made_has_a_row_and_its_file_reloads_the_page(site: Portal) -> None:
    status(site)
    location = site.post("/backups/create", maintainer()).headers["location"]
    page = text(site.get(location, maintainer()))
    assert "A new backup is being made" in page and watched(page)["backups-main"] == "0"
    assert progress_states(site, maintainer())["backups-main"] == "0"
    (site.folder("backups") / "2026-12-14T100100Z-manual.tar.gz").write_bytes(b"x")
    assert progress_states(site, maintainer())["backups-main"] == "1"
    assert "backups-main" not in progress_states(site, family())
    request_id = asked_id(location)
    status(site, requests={request_id: {"action": "backup", "by": "oscar", "state": "done", "created": STAMP}})
    done = text(site.get(location, maintainer()))
    assert "A new backup is being made" not in done and watched(done)["backups-main"] == "1"


def test_a_restore_leads_to_the_server_page_which_shows_it(site: Portal) -> None:
    status(site)
    location = site.post("/backups/restore", maintainer(), backup="2026-12-13T100000Z-manual.tar.gz").headers[
        "location"
    ]
    assert location.startswith("/s/main/?m=restore_asked&c=")
    page = text(site.get(location, maintainer()))
    assert "this page shows how it goes" in page and "Sent: waiting for the server to take it." in page


# The access and deleted pages.


def lifecycle_request(site: Portal, state: str, action: str = "title", server: str = "creative") -> str:
    asked = "20261214T095000Z-0123abcd"
    content = servers_status(site.root)
    content["requests"] = {asked: {"action": action, "server": server, "by": "oscar", "state": state}}
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))
    return asked


def test_the_access_page_polls_until_the_host_answers(site: Portal) -> None:
    asked = "20261214T095000Z-0123abcd"
    page = text(site.get(f"/s/creative/access?m=title_asked&r={asked}", maintainer()))
    assert "data-poll" in page and "data-busy" in page and watched(page)[f"lifecycle-{asked}"] == ""
    assert "this page shows its answer when it comes" in page and "reload this page" not in page
    lifecycle_request(site, "queued")
    assert progress_states(site, maintainer())[f"lifecycle-{asked}"] == "queued"
    # A manager of the server sees its requests' states too (a title is theirs to change).
    assert progress_states(site, family("milo"))[f"lifecycle-{asked}"] == "queued"
    assert f"lifecycle-{asked}" not in progress_states(site, family())
    lifecycle_request(site, "done")
    done = text(site.get(f"/s/creative/access?m=title_asked&r={asked}", maintainer()))
    assert watched(done)[f"lifecycle-{asked}"] == "done" and "data-busy" not in done


def test_the_deleted_page_polls_until_the_host_answers(site: Portal) -> None:
    asked = lifecycle_request(site, "running", "undelete", "old")
    page = text(site.get(f"/deleted?m=undelete_asked&r={asked}", maintainer()))
    assert "data-busy" in page and watched(page)[f"lifecycle-{asked}"] == "running"
    assert "The host is doing it now." in page


def test_a_sent_request_is_made_again_when_it_becomes_late_and_when_too_old(site: Portal) -> None:
    status(site)
    location = site.post("/server/restart", maintainer()).headers["location"]
    assert 'data-refresh="301"' in text(site.get(location, maintainer()))
    assert 'data-refresh="3001"' in text(site.get(location, maintainer(), now=NOW + 600))
    assert "[data-refresh]" in SCRIPT.read_text()


def test_another_servers_request_is_not_watched_on_an_access_page(site: Portal) -> None:
    asked = lifecycle_request(site, "queued", server="main")
    page = text(site.get(f"/s/creative/access?m=title_asked&r={asked}", family("milo")))
    assert f"lifecycle-{asked}" not in page and "The host has not taken the request yet" in page


def test_the_servers_page_watches_the_players_and_an_unlisted_request_by_its_state(site: Portal) -> None:
    status(site)
    page = text(site.get("/servers?m=create_asked&r=20261214T095000Z-0123abcd", maintainer()))
    assert watched(page)["players-main"] == "1" and watched(page)["lifecycle-20261214T095000Z-0123abcd"] == ""
    assert "request-20261214T095000Z-0123abcd" not in watched(page)


def test_the_script_backs_off_after_failed_asks_and_ignores_old_answers() -> None:
    script = SCRIPT.read_text()
    assert "failures += 1" in script and "Math.pow(SLOWER, failures)" in script and "failures = 0" in script
    answer = script.split(".then(function (answer) {")[1]
    assert answer.index("mine !== generation") < answer.index("signedOut = true")
