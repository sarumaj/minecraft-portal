"""The progress of long operations: the host's optional progress objects (an import's, a
server's start, a lifecycle request's) read and shown as bars, /progress for portal.js, the
refresh while something is under way, and pages as before when a host reports none."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import pathlib
import urllib.parse
from typing import Any

from conftest import INSTANCES, NOW, SECRET, Portal, family, handle, maintainer, stranger, text, with_roles

from minecraft_portal import progress, texts
from minecraft_portal.ui import when
from minecraft_portal.imports import stamp
from minecraft_portal.security import make_token

IMPORT_ID = "20261214T100000Z-0123abcd"
REQUEST_ID = "20261214T100500Z-89abcdef"
STARTED = stamp(NOW - 150)


def control_status(site: Portal, server: dict[str, Any], **parts: Any) -> None:
    players: list[str] = []
    entry: dict[str, Any] = {"state": "starting", "players": players, "max_players": 20, "updated": stamp(NOW)}
    entry |= server
    content: dict[str, Any] = {"servers": {"main": {"server": entry} | parts}}
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))


def an_import(site: Portal, entry: dict[str, Any] | None) -> None:
    folder = site.folder("imports")
    (folder / f"{IMPORT_ID}.zip").write_bytes(b"PK\x03\x04")
    request = {
        "id": IMPORT_ID,
        "server": "main",
        "instance": "0123456789abcdef0123456789abcdef",
        "archive": f"{IMPORT_ID}.zip",
        "format": "zip",
        "name": "Old world.zip",
        "size": 4,
        "parts": ["map"],
        "player": "",
        "by": "oscar",
        "created": stamp(NOW - 600),
    }
    (folder / f"{IMPORT_ID}.json").write_text(json.dumps(request))
    if entry is not None:
        content = {"imports": {IMPORT_ID: entry}}
        (site.folder("import-status") / "status.json").write_text(json.dumps(content))


def a_request(site: Portal, entry: dict[str, Any], server: dict[str, Any] | None = None) -> None:
    path = site.root / "servers-status" / "status.json"
    content = json.loads(path.read_text())
    content["requests"] = {REQUEST_ID: {"action": "create", "server": "fresh", "by": "oscar"} | entry}
    if server is not None:
        content["servers"]["fresh"] = {
            "instance": "ab" * 16,
            "title": "Fresh",
            "kind": "panel",
            "state": "creating",
            "owner": "oscar",
            "managers": [],
        } | server
    path.write_text(json.dumps(content))


def ops(site: Portal, headers: dict[str, str]) -> dict[str, Any]:
    response = site.get("/progress", headers)
    assert response.status == 200 and response.headers["content-type"] == "application/json"
    assert response.headers["cache-control"] == "no-store"
    return json.loads(response.body)["ops"]


def states(site: Portal, headers: dict[str, str]) -> dict[str, str]:
    return json.loads(site.get("/progress", headers).body)["states"]


# The progress object.


def test_a_progress_object_is_checked_field_by_field() -> None:
    found = progress.read_progress({"stage": "spawn", "percent": 37, "started_at": STARTED, "message": "slow"})
    assert found == progress.Progress("spawn", 37, STARTED, "slow")
    assert progress.read_progress({"stage": "spawn", "percent": 101}) == progress.Progress("spawn")
    assert progress.read_progress({"stage": "spawn", "percent": True}) == progress.Progress("spawn")
    assert progress.read_progress({"stage": "spawn", "started_at": "yesterday", "message": "<b>"}) == (
        progress.Progress("spawn")
    )
    # A stage the pages do not know: a generic text; no stage, or none of the key's form: none.
    assert progress.read_progress({"stage": "defrag_disks"}) == progress.Progress("")
    broken_ones: tuple[Any, ...] = (None, [], "spawn", {}, {"stage": "Spawn!"}, {"stage": 3}, {"percent": 10})
    for broken in broken_ones:
        assert progress.read_progress(broken) is None


def test_every_stage_and_message_has_its_text() -> None:
    for stage in progress.STAGES:
        assert f"stage_{stage}" in texts.TEXTS
    for message in progress.MESSAGES:
        assert f"progress_message_{message}" in texts.TEXTS


# The server page: a start, a wake-up.


def test_a_starting_server_shows_its_stage_percent_and_time(site: Portal) -> None:
    control_status(site, {"progress": {"stage": "spawn", "percent": 37, "started_at": STARTED}})
    page = text(site.get("/s/main/", family()))
    assert 'data-op="server-main"' in page and "Preparing the spawn area" in page
    assert '<progress max="100" value="37">37 %</progress>' in page and "for 2 min" in page
    watch = "server-main=active/starting failures-main=none requests-main=none players-main=0 sleep-main=none"
    assert f'data-poll="/progress" data-watch="{watch}" data-busy>' in page
    assert '<script src="/static/portal.js" defer></script>' in page
    assert '<noscript><meta http-equiv="refresh" content="15"></noscript>' in page


def test_a_starting_server_without_progress_has_an_indeterminate_bar(site: Portal) -> None:
    control_status(site, {})
    page = text(site.get("/s/main/", family()))
    assert 'data-op="server-main"' in page and "Starting." in page
    assert '<progress max="100"></progress>' in page


def test_progress_counts_only_while_the_server_starts_or_is_changed(site: Portal) -> None:
    control_status(site, {"state": "online", "progress": {"stage": "spawn", "percent": 100}})
    page = text(site.get("/s/main/", family()))
    assert "data-op=" not in page and "data-poll" not in page and "data-busy" not in page
    # The script still comes (the header's list of what is under way), with nothing listed.
    assert '<details class="running" data-running' in page and 'running-list"></ul>' in page
    assert "<noscript>" not in page


def test_a_request_the_host_has_not_finished_keeps_the_page_polling(site: Portal) -> None:
    control_status(
        site,
        {"state": "sleeping"},
        requests={REQUEST_ID: {"action": "start", "by": "alice", "state": "queued", "created": stamp(NOW)}},
    )
    page = text(site.get("/s/main/", family()))
    assert 'data-op="server-main"' in page and "Waiting for the server to take it." in page


def test_a_start_just_asked_for_polls_before_the_host_reports_it(site: Portal) -> None:
    control_status(site, {"state": "sleeping"})
    assert "data-poll" not in text(site.get("/s/main/", family()))
    page = text(site.get("/s/main/?m=start_asked", family()))
    assert (
        'data-poll="/progress" data-watch="server-main=active/sleeping failures-main=none requests-main=none'
        ' players-main=0 sleep-main=none">' in page
        and "data-op=" not in page
    )
    # Polled a short while by the script alone: no refresh without it (the message stays).
    assert "<noscript>" not in page


# The import page.


def test_a_running_import_shows_its_stage(site: Portal) -> None:
    an_import(site, {"state": "running", "message": "running", "progress": {"stage": "unpack", "percent": 61}})
    page = text(site.get("/s/main/import", maintainer()))
    assert f'data-op="import-{IMPORT_ID}"' in page and "Unpacking the world" in page
    assert 'value="61"' in page and f'data-watch="import-{IMPORT_ID}=running"' in page


def test_a_finished_import_drops_its_progress(site: Portal) -> None:
    an_import(site, {"state": "done", "message": "done", "progress": {"stage": "unpack", "percent": 61}})
    page = text(site.get("/s/main/import", maintainer()))
    assert "data-op=" not in page and "data-poll" not in page and "Unpacking" not in page


def test_an_import_the_host_has_not_seen_is_waiting(site: Portal) -> None:
    an_import(site, None)
    page = text(site.get("/s/main/import", maintainer()))
    assert f'data-op="import-{IMPORT_ID}"' in page and "Waiting for the server to take it." in page


def test_the_upload_forms_show_their_percent_with_the_script(site: Portal) -> None:
    for target in ("/s/main/import", "/s/main/packs"):
        page = text(site.get(target, maintainer()))
        assert 'enctype="multipart/form-data" data-upload>' in page, target
        assert 'class="op upload-progress" aria-live="polite" hidden' in page, target
        assert 'data-uploading="Uploading: {percent} %"' in page, target
        assert '<script src="/static/portal.js" defer></script>' in page, target
    # Without an upload form (the family's pack page): no upload box (the script for the header).
    assert "upload-progress" not in text(site.get("/s/main/packs", family()))


# The servers page: creation and deletion.


def test_a_server_being_made_shows_the_creations_progress(site: Portal) -> None:
    a_request(
        site,
        {"state": "running", "message": "running", "progress": {"stage": "network", "percent": 40}},
        server={},
    )
    page = text(site.get("/servers", maintainer()))
    assert 'data-op="server-fresh"' in page and f'data-op="request-{REQUEST_ID}"' in page
    # The server's card, the request's line, and both again in the header's list.
    assert page.count("Setting up its network") == 4
    assert f"request-{REQUEST_ID}=running" in page.split('data-watch="')[1].split('"')[0].split()


def test_a_request_just_made_is_watched_before_the_host_reports_it(site: Portal) -> None:
    page = text(site.get(f"/servers?m=create_asked&r={REQUEST_ID}", maintainer()))
    watch = page.split('data-watch="')[1].split('"')[0].split()
    # Not reported yet: its state shown as none, so the host's first word on it reloads the page.
    assert f"lifecycle-{REQUEST_ID}=" in watch and "server-main=active/" in watch


def test_a_finished_request_shows_no_bar(site: Portal) -> None:
    a_request(site, {"state": "done", "message": "done", "progress": {"stage": "network"}})
    page = text(site.get("/servers", maintainer()))
    assert "data-op=" not in page and "data-poll" not in page


# /progress.


def test_progress_reports_every_operation_the_person_may_see(site: Portal) -> None:
    control_status(site, {"progress": {"stage": "loading", "started_at": STARTED, "message": "downloading"}})
    an_import(site, {"state": "running", "message": "running", "progress": {"stage": "check"}})
    a_request(site, {"state": "queued"})
    found = ops(site, maintainer())
    assert found == {
        "server-main": {
            "stage": "Minecraft is loading",
            "percent": None,
            "elapsed": "for 2 min",
            "detail": "Downloading.",
            "label": "Minecraft",
            "href": "/s/main/",
            "stale": False,
            "failed": False,
            "paused": False,
            "ends": None,
        },
        f"import-{IMPORT_ID}": {
            "stage": "Checking the archive",
            "percent": None,
            "elapsed": "",
            "detail": "",
            "label": "Minecraft: world import",
            "href": "/s/main/import",
            "stale": False,
            "failed": False,
            "paused": False,
            "ends": None,
        },
        f"request-{REQUEST_ID}": {
            "stage": "Waiting for the server to take it.",
            "percent": None,
            "elapsed": "",
            "detail": "",
            "label": "Server fresh: change",
            "href": "/servers",
            "stale": False,
            "failed": False,
            "paused": False,
            "ends": None,
        },
    }
    # The family: the servers alone (the imports and requests are the maintainers').
    assert set(ops(site, family())) == {"server-main"}


def test_progress_names_nobody_and_needs_a_person(site: Portal) -> None:
    control_status(
        site,
        {},
        requests={REQUEST_ID: {"action": "start", "by": "alice", "state": "running", "created": stamp(NOW)}},
    )
    response = site.get("/progress", maintainer())
    assert b"alice" not in response.body and b"oscar" not in response.body
    assert site.get("/progress", stranger()).status == 403
    assert site.get("/progress").status == 403
    assert site.get("/static/portal.js", stranger()).status == 403


def test_progress_is_empty_with_nothing_under_way(site: Portal) -> None:
    assert not ops(site, maintainer())


def test_the_script_is_served_to_the_signed_in(site: Portal) -> None:
    response = site.get("/static/portal.js", family())
    assert response.status == 200 and response.headers["content-type"].startswith("text/javascript")
    assert b"eval(" not in response.body and b"innerHTML" not in response.body


def test_progress_reports_each_watched_things_state(site: Portal) -> None:
    control_status(site, {"state": "online"})
    an_import(site, {"state": "done", "message": "done"})
    a_request(site, {"state": "failed", "message": "name_taken"})
    every_server = {
        "server-main": "active/online",
        "server-creative": "active/",
        "failures-main": "none",
        "failures-creative": "none",
        "requests-main": "none",
        "requests-creative": "none",
        "players-main": "0",
        "players-creative": "0",
        "sleep-main": "none",
        "sleep-creative": "none",
        "join-main": "none",
        "join-creative": "none",
    }
    assert states(site, maintainer()) == every_server | {
        f"import-{IMPORT_ID}": "done",
        f"request-{REQUEST_ID}": "failed",
        f"lifecycle-{REQUEST_ID}": "failed",
        "backups-main": "0",
        "backups-creative": "0",
    }
    # The family: no imports, backups or lifecycle requests, and nobody's name anywhere.
    assert states(site, family()) == every_server


def test_a_page_shows_the_states_progress_reports(site: Portal) -> None:
    # What a page shows as watched is what /progress reports while nothing changes: no reload.
    control_status(site, {"progress": {"stage": "spawn"}})
    page = text(site.get("/s/main/", family()))
    watched = dict(pair.split("=", 1) for pair in page.split('data-watch="')[1].split('"')[0].split())
    assert watched.items() <= states(site, family()).items()


# The contract's optional fields: the step, the units done, the time left.


def test_the_steps_units_and_time_left_are_read_and_checked() -> None:
    read = progress.read_progress(
        {"stage": "pack", "step": 3, "steps": 6, "done": 12, "total": 40, "unit": "mods", "eta": 130}
    )
    # No percent of its own: the units' (12 of 40).
    assert read == progress.Progress("pack", 30, step=3, steps=6, done=12, total=40, unit="mods", eta=130)
    assert read is not None and progress.read_progress({"stage": "pack", "percent": 5, "done": 1, "total": 2}) == (
        progress.Progress("pack", 5, done=1, total=2)
    )
    # A step beyond the steps, more done than the total, an unknown unit, a negative or huge
    # estimate, booleans: none of them believed.
    assert progress.read_progress(
        {"stage": "pack", "step": 7, "steps": 6, "done": 41, "total": 40, "unit": "mods", "eta": -1}
    ) == progress.Progress("pack")
    assert progress.read_progress({"stage": "pack", "done": 3, "total": 9, "unit": "parsecs", "eta": 10**9}) == (
        progress.Progress("pack", 33, done=3, total=9)
    )
    assert progress.read_progress({"stage": "pack", "step": True, "steps": 2, "eta": False}) == progress.Progress(
        "pack"
    )


def test_every_unit_has_its_text() -> None:
    for unit in progress.UNITS:
        assert f"progress_unit_{unit}" in texts.TEXTS


def test_a_start_shows_its_step_its_units_and_the_time_left(site: Portal) -> None:
    control_status(
        site,
        {
            "progress": {
                "stage": "pack",
                "step": 2,
                "steps": 5,
                "done": 12,
                "total": 40,
                "unit": "mods",
                "eta": 130,
                "started_at": STARTED,
            }
        },
    )
    page = text(site.get("/s/main/", family()))
    assert "Step 2 of 5: Setting up the modpack" in page and 'value="30"' in page
    assert "12 of 40 mods. About 2 min left." in page
    assert ops(site, family())["server-main"]["detail"] == "12 of 40 mods. About 2 min left."
    control_status(site, {"progress": {"stage": "spawn", "percent": 98, "eta": 20}})
    assert ops(site, family())["server-main"]["detail"] == "Almost done."


def test_a_stages_text_is_escaped_once(site: Portal) -> None:
    control_status(site, {"progress": {"stage": "container"}})
    # Plain text for the script (it sets it as text), escaped once on the page.
    assert ops(site, family())["server-main"]["stage"] == "Starting the server's container"
    page = text(site.get("/s/main/", family()))
    assert "Starting the server&#39;s container" in page and "&amp;#39;" not in page


# The header's list: what is under way, on every page of the signed-in.


def test_every_page_lists_what_is_under_way_in_its_header(site: Portal) -> None:
    control_status(site, {"progress": {"stage": "spawn", "percent": 63}})
    an_import(site, {"state": "running", "message": "running", "progress": {"stage": "unpack"}})
    for target in ("/servers", "/s/main/join", "/s/main/packs", "/profile", "/s/creative/"):
        page = text(site.get(target, maintainer()))
        header = page.split('<details class="running"')[1].split("</details>")[0]
        assert "2 under way" in header and "hidden" not in header.split(">")[0], target
        assert (
            '<a href="/s/main/"><strong>Minecraft</strong> <span>Preparing the spawn area · 63 %</span></a>' in header
        )
        assert '<a href="/s/main/import"><strong>Minecraft: world import</strong>' in header, target
        assert '<script src="/static/portal.js" defer></script>' in page, target
    # The family sees the server's alone.
    page = text(site.get("/s/main/join", family()))
    assert "1 under way" in page and "world import" not in page


def test_the_header_lists_nothing_on_the_public_page_and_errors(site: Portal) -> None:
    control_status(site, {"progress": {"stage": "spawn", "percent": 63}})
    assert "data-running" not in text(site.get("/"))
    missing = site.get("/s/nowhere/", family())
    assert missing.status == 404 and "data-running" not in text(missing)
    assert "data-running" not in text(site.get("/servers", stranger()))


def test_a_backup_under_way_shows_on_the_backups_page(site: Portal) -> None:
    control_status(
        site,
        {"state": "online"},
        requests={REQUEST_ID: {"action": "backup", "by": "oscar", "state": "running", "created": stamp(NOW)}},
    )
    page = text(site.get("/s/main/backups", maintainer()))
    assert 'data-op="server-main"' in page and "Under way." in page
    assert 'data-watch="server-main=active/online requests-main=' in page and "backups-main=0" in page
    assert "data-busy" in page


def test_the_script_asks_again_when_its_tab_is_shown() -> None:
    script = (pathlib.Path(texts.__file__).parent / "static" / "portal.js").read_text()
    assert 'addEventListener("visibilitychange"' in script and "document.hidden" in script
    assert 'addEventListener("pageshow"' in script


# What ended badly, and a host that has gone quiet.


def test_a_step_without_news_says_since_when_instead_of_an_estimate(site: Portal) -> None:
    quiet = stamp(NOW - 700)
    control_status(site, {"progress": {"stage": "install", "updated": quiet, "eta": 300, "started_at": STARTED}})
    found = ops(site, family())["server-main"]
    assert found["stale"] is True and found["detail"].startswith(f"No news from the server since {when(quiet)}.")
    assert "left" not in found["detail"]
    page = text(site.get("/s/main/", family()))
    assert 'class="op stale" data-op="server-main"' in page
    # Its own longest time: a long step is no news only after it.
    control_status(site, {"progress": {"stage": "backup", "updated": quiet, "step_max": 1800}})
    assert ops(site, family())["server-main"]["stale"] is False
    control_status(site, {"progress": {"stage": "backup", "updated": stamp(NOW - 30)}})
    assert ops(site, family())["server-main"]["stale"] is False


def failed_switch(site: Portal, **result: Any) -> None:
    fields = {
        "kind": "pack",
        "state": "failed",
        "stage": "install",
        "reason": "download_failed",
        "rolled_back_to": "Family 1.0.mrpack",
        "finished_at": stamp(NOW - 300),
    } | result
    control_status(site, {"state": "online", "result": fields})


def test_a_failed_switch_is_shown_with_its_step_reason_and_the_pack_it_went_back_to(site: Portal) -> None:
    failed_switch(site)
    words = (
        "The modpack switch failed at: Downloading the modpack&#39;s files. A file of the modpack or a mod"
        " could not be downloaded. The server went back to Family 1.0.mrpack."
    )
    for target in ("/s/main/", "/s/main/packs"):
        page = text(site.get(target, family()))
        assert '<section class="card msg failure" role="alert" data-failure="failed-main-20261214T095500Z">' in page
        assert words in page and "Often a short outage at Modrinth" in page, target
        assert 'data-dismiss="failed-main-20261214T095500Z" hidden>Dismiss</button>' in page
        header = page.split('<details class="running')[1].split("</details>")[0]
        count = header.split('<span class="running-count">')[1].split("</span>")[0]
        assert count == "1 failed" and 'class="failed"' in header
    found = ops(site, family())["failed-main-20261214T095500Z"]
    assert found["failed"] is True and found["href"] == "/s/main/" and found["label"] == "Minecraft"
    # Watched as the server's failures: a failure that came between two polls reloads the server
    # page, which shows what /progress reports (no reload loop).
    assert states(site, family())["failures-main"] == "failed-main-20261214T095500Z"
    assert "failures-main=failed-main-20261214T095500Z" in text(site.get("/s/main/", family()))
    # The modpack page shows a modpack switch's result alone.
    failed_switch(site, kind="backup")
    assert "data-failure" not in text(site.get("/s/main/packs", family()))
    assert "data-failure" in text(site.get("/s/main/", family()))


def test_a_failure_is_shown_a_day_and_a_success_not_at_all(site: Portal) -> None:
    failed_switch(site, finished_at=stamp(NOW - 90_000))
    assert not ops(site, family()) and "data-failure" not in text(site.get("/s/main/", family()))
    failed_switch(site, state="done")
    assert not ops(site, family())
    # A reason the pages do not know: the generic one; an unknown kind or no time: no result.
    failed_switch(site, reason="cosmic_rays", stage="defrag")
    assert ops(site, family())["failed-main-20261214T095500Z"]["stage"] == (
        "The modpack switch failed. Something went wrong on the server. The server went back to Family 1.0.mrpack."
    )
    failed_switch(site, kind="reboot")
    assert not ops(site, family())
    failed_switch(site, finished_at="soon")
    assert not ops(site, family())
    # No such day, a kind or state of another type: no result, and no error.
    failed_switch(site, finished_at="2026-02-31T12:00:00Z")
    assert not ops(site, family())
    failed_switch(site, kind=["pack"], state={"failed": 1})
    assert not ops(site, family()) and site.get("/s/main/", family()).status == 200
    control_status(
        site, {"progress": {"stage": "pack", "started_at": "2026-02-31T12:00:00Z", "updated": "2026-13-01T00:00:00Z"}}
    )
    assert site.get("/s/main/", family()).status == 200


def test_the_pack_jobs_marker_is_shown_without_a_result(site: Portal) -> None:
    (site.folder("applied") / ".failed").write_text("Broken_Pack.mrpack\n")
    control_status(site, {"state": "online"})
    found = [op for key, op in ops(site, family()).items() if key.startswith("failed-main-pack-")]
    assert len(found) == 1 and found[0]["href"] == "/s/main/packs"
    assert found[0]["stage"].startswith("The modpack Broken_Pack.mrpack did not start")
    for target in ("/s/main/", "/s/main/packs"):
        page = text(site.get(target, family()))
        assert "The modpack Broken_Pack.mrpack did not start" in page and 'role="alert"' in page, target
    # With a result of a failed switch the marker says nothing more.
    failed_switch(site)
    assert [key for key in ops(site, family()) if key.startswith("failed-")] == ["failed-main-20261214T095500Z"]


def test_the_script_dismisses_failures_and_asks_only_while_something_runs() -> None:
    script = (pathlib.Path(texts.__file__).parent / "static" / "portal.js").read_text()
    assert "data-dismiss" in script and "localStorage" in script and "dataset.active" in script


def test_an_owner_who_sees_an_import_gets_its_progress_too(site: Portal) -> None:
    # The import page is the owner's too: /progress must report its import, else the page, which
    # shows it, would take it for ended and reload for ever.
    granted = with_roles(site)
    creative = {"server": "creative", "instance": INSTANCES["creative"]}
    headers = {"remote-user": "oscar", "remote-groups": "family,maintainers", "host": "mc.example.org"}
    headers |= {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin"}
    form = {"token": make_token(SECRET, "roles", "oscar", NOW), "person": "alice", "role": "owner"} | creative
    handle(granted.view, "POST", "/roles/grant", headers, urllib.parse.urlencode(form).encode())
    folder = granted.folder("imports", "creative")
    (folder / f"{IMPORT_ID}.zip").write_bytes(b"PK\x03\x04")
    request = {
        "id": IMPORT_ID,
        "server": "creative",
        "instance": INSTANCES["creative"],
        "archive": f"{IMPORT_ID}.zip",
        "format": "zip",
        "name": "Old world.zip",
        "size": 4,
        "parts": ["map"],
        "player": "",
        "by": "oscar",
        "created": stamp(NOW - 600),
    }
    (folder / f"{IMPORT_ID}.json").write_text(json.dumps(request))
    page = text(granted.get("/s/creative/import", family()))
    assert f'data-op="import-{IMPORT_ID}"' in page
    assert (
        f"import-{IMPORT_ID}" in ops(granted, family()) and states(granted, family())[f"import-{IMPORT_ID}"] == "queued"
    )


def test_every_lifecycle_request_under_way_is_listed_however_many_came_after(site: Portal) -> None:
    path = site.root / "servers-status" / "status.json"
    content = json.loads(path.read_text())
    content["requests"] = {
        f"20261214T10{minute:02d}00Z-89abcdef": {"action": "title", "server": "main", "by": "oscar", "state": "done"}
        for minute in range(1, 30)
    } | {"20261214T090000Z-89abcdef": {"action": "title", "server": "main", "by": "oscar", "state": "running"}}
    path.write_text(json.dumps(content))
    assert "request-20261214T090000Z-89abcdef" in ops(site, maintainer())
