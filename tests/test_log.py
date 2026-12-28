"""A server's log page (slice 4 of the Aternos roadmap): the host's redacted tail of its output
(SERVER_LOGS_DIR, <id>/latest.json) for those who hold server.log (admins, owners, managers),
numbered with errors and warnings marked, the errors and warnings alone on asking, refreshed in
place (/s/<id>/log/part) and downloadable as text; masked once more by the portal."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from typing import Any

import pytest
from conftest import INSTANCES, NOW, Portal, family, make_config, maintainer, text

from minecraft_portal import app as portal
from minecraft_portal import logs
from minecraft_portal.imports import stamp

LINES = [
    "[10:00:01] [Server thread/INFO]: Starting minecraft server version 1.21.11",
    "[10:00:02] [Server thread/WARN]: Ambiguity between arguments",
    "[10:00:03] [Server thread/INFO]: Alex_1[/203.0.113.7:51234] logged in",
    "[10:00:04] [Server thread/ERROR]: Encountered an unexpected exception",
    "[10:00:05] [Server thread/INFO]: <Alex_1> hello",
]


@pytest.fixture(name="logged")
def fixture_logged(site: Portal) -> Portal:
    for server in INSTANCES:
        (site.root / "server-logs" / server).mkdir(parents=True)
    site.view = portal.create_app(make_config(site.root, "view", server_logs_dir=site.root / "server-logs"))
    return site


def tail(site: Portal, server: str = "main", **fields: Any) -> None:
    content: dict[str, Any] = {
        "v": 1,
        "instance": INSTANCES[server],
        "updated": stamp(NOW - 3),
        "running": True,
        "started": stamp(NOW - 600),
        "lines": LINES,
    }
    content.update(fields)
    (site.root / "server-logs" / server / "latest.json").write_text(json.dumps(content))


def manager() -> dict[str, str]:
    return family("milo")


def test_the_log_page_shows_the_lines_marked_and_masked(logged: Portal) -> None:
    tail(logged)
    page = text(logged.get("/s/main/log", maintainer()))
    assert (
        '<li data-n="2" class="warn"><code>[10:00:02] [Server thread/WARN]: Ambiguity between arguments</code></li>'
        in page
    )
    assert '<li data-n="4" class="error">' in page
    assert "Alex_1[/&lt;ip&gt;:51234] logged in" in page and "203.0.113.7" not in page
    assert "&lt;Alex_1&gt; hello" in page
    assert 'data-live="/s/main/log/part" data-every="5"' in page
    assert "The server runs: 5 lines" in page
    assert 'href="/s/main/log"' in page and "nav_log" not in page and ">Log</span>" in page


def test_the_errors_and_warnings_alone(logged: Portal) -> None:
    tail(logged)
    page = text(logged.get("/s/main/log?only=problems", maintainer()))
    assert 'data-n="2"' in page and 'data-n="4"' in page and 'data-n="1"' not in page
    assert 'data-live="/s/main/log/part?only=problems"' in page
    tail(logged, lines=[LINES[0]])
    assert "No errors or warnings in these lines." in text(logged.get("/s/main/log?only=problems", maintainer()))


def test_the_part_alone_for_the_script(logged: Portal) -> None:
    tail(logged, running=False)
    answer = logged.get("/s/main/log/part", maintainer())
    assert answer.status == 200 and answer.headers["X-Portal-Fragment"] == "live"
    assert answer.headers["X-Portal-Every"] == "30" and answer.headers["Cache-Control"] == "no-store"
    body = text(answer)
    assert "<html" not in body and "does not run: its last run" in body


def test_the_download_is_the_masked_text(logged: Portal) -> None:
    tail(logged)
    answer = logged.get("/s/main/log.txt", maintainer())
    assert answer.status == 200 and answer.headers["Content-Type"].startswith("text/plain")
    assert answer.headers["Content-Disposition"] == 'attachment; filename="main-log.txt"'
    assert answer.body.decode().splitlines()[2] == "[10:00:03] [Server thread/INFO]: Alex_1[/<ip>:51234] logged in"


def test_a_manager_reads_the_log_a_player_and_a_stranger_do_not(logged: Portal) -> None:
    tail(logged, server="creative")
    assert logged.get("/s/creative/log", manager()).status == 200
    for target in ("/s/creative/log", "/s/creative/log/part", "/s/creative/log.txt"):
        assert logged.get(target, family("alice")).status == 403, target
        assert logged.get(target, {"remote-user": "eve", "remote-groups": "guests"}).status == 403, target
    assert ">Log</span>" not in text(logged.get("/s/creative/", family("alice")))
    # milo manages creative alone: main's log is not his.
    assert logged.get("/s/main/log", manager()).status == 403


def test_without_the_folder_there_is_no_log(site: Portal) -> None:
    assert site.get("/s/main/log", maintainer()).status == 404
    assert ">Log</span>" not in text(site.get("/s/main/", maintainer()))


@pytest.mark.parametrize(
    "change",
    [{"instance": "f" * 32}, {"v": 2}, {"v": True}, {"v": 1.0}, {"updated": "soon"}],
)
def test_another_instances_or_a_broken_file_shows_none(logged: Portal, change: dict[str, Any]) -> None:
    tail(logged, **change)
    page = text(logged.get("/s/main/log", maintainer()))
    assert "The server shares no log yet" in page and "log.txt" not in page
    assert logged.get("/s/main/log.txt", maintainer()).status == 404


@pytest.mark.parametrize("content", [b"", b"[]", b"{", b"x" * 600_000])
def test_a_file_not_as_described_shows_none(logged: Portal, content: bytes) -> None:
    (logged.root / "server-logs" / "main" / "latest.json").write_bytes(content)
    assert "The server shares no log yet" in text(logged.get("/s/main/log", maintainer()))


def test_the_newest_500_lines_are_shown(logged: Portal) -> None:
    tail(logged, lines=[f"line {n}" for n in range(800)])
    found = logs.read_latest(logged.root / "server-logs" / "main", INSTANCES["main"])
    assert found is not None and len(found.lines) == 500
    assert found.lines[0].text == "line 300" and found.lines[-1].text == "line 799" and found.lines[-1].number == 500


def test_the_download_comes_with_the_lines(logged: Portal) -> None:
    assert "log.txt" not in text(logged.get("/s/main/log", maintainer()))
    tail(logged)
    assert 'href="/s/main/log.txt"' in text(logged.get("/s/main/log/part", maintainer()))
    assert logged.get("/s/main/log.txt", maintainer()).headers["Cache-Control"] == "no-store"


def test_a_missing_start_time_is_left_out(logged: Portal) -> None:
    tail(logged, started=7)
    found = logs.read_latest(logged.root / "server-logs" / "main", INSTANCES["main"])
    assert found is not None and found.started == "" and found.running
