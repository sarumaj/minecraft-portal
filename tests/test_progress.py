"""The progress of long operations: the host's optional progress objects (an import's, a
server's start, a lifecycle request's) read and shown as bars, /progress for portal.js, the
refresh while something is under way, and pages as before when a host reports none."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from typing import Any

from conftest import NOW, Portal, family, maintainer, stranger, text

from minecraft_portal import progress, texts
from minecraft_portal.imports import stamp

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
    assert 'data-poll="/progress" data-watch="server-main=active/starting" data-busy>' in page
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
    assert "data-op=" not in page and "data-poll" not in page and "<script" not in page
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
    assert 'data-poll="/progress" data-watch="server-main=active/sleeping">' in page and "data-op=" not in page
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
    # Without an upload form (the family's pack page): no script.
    assert "<script" not in text(site.get("/s/main/packs", family()))


# The servers page: creation and deletion.


def test_a_server_being_made_shows_the_creations_progress(site: Portal) -> None:
    a_request(
        site,
        {"state": "running", "message": "running", "progress": {"stage": "network", "percent": 40}},
        server={},
    )
    page = text(site.get("/servers", maintainer()))
    assert 'data-op="server-fresh"' in page and f'data-op="request-{REQUEST_ID}"' in page
    assert page.count("Setting up its network") == 2
    assert f"request-{REQUEST_ID}=running" in page.split('data-watch="')[1].split('"')[0].split()


def test_a_request_just_made_is_watched_before_the_host_reports_it(site: Portal) -> None:
    page = text(site.get(f"/servers?m=create_asked&r={REQUEST_ID}", maintainer()))
    watch = page.split('data-watch="')[1].split('"')[0].split()
    # Not reported yet: its state shown as none, so the host's first word on it reloads the page.
    assert f"request-{REQUEST_ID}=" in watch and "server-main=active/" in watch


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
        },
        f"import-{IMPORT_ID}": {"stage": "Checking the archive", "percent": None, "elapsed": "", "detail": ""},
        f"request-{REQUEST_ID}": {
            "stage": "Waiting for the server to take it.",
            "percent": None,
            "elapsed": "",
            "detail": "",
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
    assert states(site, maintainer()) == {
        "server-main": "active/online",
        "server-creative": "active/",
        f"import-{IMPORT_ID}": "done",
        f"request-{REQUEST_ID}": "failed",
    }
    assert states(site, family()) == {"server-main": "active/online", "server-creative": "active/"}


def test_a_page_shows_the_states_progress_reports(site: Portal) -> None:
    # What a page shows as watched is what /progress reports while nothing changes: no reload.
    control_status(site, {"progress": {"stage": "spawn"}})
    page = text(site.get("/s/main/", family()))
    watched = dict(pair.split("=", 1) for pair in page.split('data-watch="')[1].split('"')[0].split())
    assert watched.items() <= states(site, family()).items()
