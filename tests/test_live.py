"""Live updates (slice 17 of the Aternos roadmap): the live mode's /live stream of Server-Sent
Events, fed by inotify on the host's folders (live.Watcher), the log's new lines from the host's
append-only tail (logs.live_since: rotation, resume by Last-Event-ID), its sign-in and the
person's rights checked, at most so many streams at once and a person, heartbeats; and the pages
of view that open it (LIVE=1) while their polling stays."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import concurrent.futures
import json
import os
import pathlib
import time
from collections.abc import Iterable, Iterator
from typing import Any, cast

import pytest
from conftest import INSTANCES, NOW, Portal, family, make_config, maintainer, people, stranger, text
from flask import Flask

from minecraft_portal import app as portal
from minecraft_portal import live, logs, server
from minecraft_portal.imports import stamp

LOG = f"live-{INSTANCES['creative']}.log"
POOL = concurrent.futures.ThreadPoolExecutor(max_workers=8)


@pytest.fixture(name="streaming")
def fixture_streaming(site: Portal, monkeypatch: pytest.MonkeyPatch) -> Flask:
    """The live mode on the site's folders (with the logs and the usage), a heartbeat of half a
    second and streams of ten seconds at most."""
    monkeypatch.setattr(portal, "LIVE_HEARTBEAT", 0.5)
    monkeypatch.setattr(portal, "LIVE_DEBOUNCE", 0.02)
    for folder in ("server-logs", "server-stats"):
        for server_id in INSTANCES:
            (site.root / folder / server_id).mkdir(parents=True)
    return portal.create_app(
        make_config(
            site.root,
            "live",
            server_logs_dir=site.root / "server-logs",
            server_stats_dir=site.root / "server-stats",
            live_seconds=10,
            live_connections=4,
            live_per_person=2,
        )
    )


class Opened:
    """A stream as a browser holds it: its status, headers, and its events as they come."""

    def __init__(self, app: Flask, target: str, headers: dict[str, str]) -> None:
        self.response = app.test_client(use_cookies=False).get(target, headers=headers, buffered=False)
        self.status = self.response.status_code
        self.chunks: Iterator[bytes] = iter(cast(Iterable[bytes], self.response.response))

    def next(self, seconds: float = 3.0) -> str:
        """The next event's text (a ping: ": ping"), at most seconds from now."""
        return POOL.submit(lambda: next(self.chunks).decode()).result(timeout=seconds)

    def until(self, name: str, seconds: float = 3.0) -> dict[str, Any]:
        """The next event of a name (pings and others passed over) as its fields, data parsed."""
        deadline = time.monotonic() + seconds
        while True:
            fields = parse(self.next(max(0.05, deadline - time.monotonic())))
            if fields.get("event") == name:
                return fields

    def close(self) -> None:
        self.response.close()


def parse(chunk: str) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for line in chunk.strip().split("\n"):
        key, _, value = line.partition(": ")
        fields[key] = json.loads(value) if key == "data" and value else value
    return fields


def open_stream(app: Flask, target: str, headers: dict[str, str] | None = None) -> Opened:
    return Opened(app, target, maintainer() if headers is None else headers)


def test_a_change_of_the_control_status_is_pushed_at_once(streaming: Flask, site: Portal) -> None:
    stream = open_stream(streaming, "/live?s=creative&on=progress")
    assert stream.status == 200 and stream.response.headers["content-type"].startswith("text/event-stream")
    assert stream.response.headers["cache-control"] == "no-store"
    hello = stream.until("hello")
    assert hello["data"] == {"topics": ["progress"]} and hello["retry"] == "3000"
    began = time.monotonic()
    (site.root / "control-status" / "status.json").write_text(json.dumps({"servers": {}}))
    assert stream.until("progress", 2.0)["data"] == {}
    assert time.monotonic() - began < 1.5
    stream.close()


def test_usage_and_console_changes_name_their_topic(streaming: Flask, site: Portal) -> None:
    stream = open_stream(streaming, "/live?s=creative&on=usage,console")
    assert stream.until("hello")["data"] == {"topics": ["usage", "console"]}
    (site.root / "server-stats" / "creative" / "stats.json").write_text("{}")
    assert stream.until("usage")["data"] == {}
    (site.root / "control-status" / "status.json").write_text("{}")
    assert stream.until("console")["data"] == {}
    stream.close()


def test_heartbeats_keep_the_stream_and_it_ends_by_itself(
    streaming: Flask, monkeypatch: pytest.MonkeyPatch, site: Portal
) -> None:
    stream = open_stream(streaming, "/live?on=progress")
    stream.until("hello")
    assert stream.next(2.0) == ": ping\n\n"
    routes = streaming.extensions["portal"]
    monkeypatch.setattr(routes, "config", routes.config.__class__(**{**routes.config.__dict__, "live_seconds": 1}))
    short = open_stream(streaming, "/live?on=progress")
    short.until("hello")
    assert short.until("end", 3.0)["data"] == {}
    with pytest.raises(StopIteration):
        next(short.chunks)
    stream.close()
    assert site.root


def test_the_stream_needs_a_person_and_their_rights(streaming: Flask) -> None:
    assert open_stream(streaming, "/live?on=progress", {}).status == 403
    assert open_stream(streaming, "/live?on=progress", stranger()).status == 403
    assert open_stream(streaming, "/live?s=nowhere&on=progress").status == 404
    # alice plays on creative: no log, no console there, so nothing she may follow but progress.
    assert open_stream(streaming, "/live?s=creative&on=log,console", family()).status == 404
    mixed = open_stream(streaming, "/live?s=creative&on=log,progress,usage", family())
    assert mixed.until("hello")["data"] == {"topics": ["progress", "usage"]}
    mixed.close()


def test_streams_are_limited_per_person_and_in_all(streaming: Flask) -> None:
    first = open_stream(streaming, "/live?on=progress")
    second = open_stream(streaming, "/live?on=progress")
    third = open_stream(streaming, "/live?on=progress")
    assert (first.status, second.status, third.status) == (200, 200, 429)
    assert third.response.headers["retry-after"] == "60"
    first.until("hello")
    first.close()
    again = open_stream(streaming, "/live?on=progress")
    assert again.status == 200
    others = [open_stream(streaming, "/live?on=progress", family(name)) for name in ("alice", "milo")]
    assert [item.status for item in others] == [200, 200]
    assert open_stream(streaming, "/live?on=progress", family("nina")).status == 503
    for item in (second, again, *others):
        item.close()
    assert open_stream(streaming, "/live?on=progress", family("nina")).status == 200


def write_log(site: Portal, *lines: str, name: str = LOG) -> None:
    with open(site.root / "server-logs" / "creative" / name, "a", encoding="utf-8") as file:
        file.write("".join(f"{line}\n" for line in lines))


def test_new_log_lines_are_streamed_redacted_and_resumed(streaming: Flask, site: Portal) -> None:
    write_log(site, "[10:00:01] [Server thread/INFO]: Starting")
    stream = open_stream(streaming, "/live?s=creative&on=log")
    stream.until("hello")
    write_log(site, "[10:00:02] [Server thread/INFO]: Alex_1[/203.0.113.7:51234] logged in", "[10:00:03] ERROR: boom")
    found = stream.until("log", 2.0)
    assert found["data"] == {
        "lines": [
            {"t": "[10:00:02] [Server thread/INFO]: Alex_1[/<ip>:51234] logged in", "l": ""},
            {"t": "[10:00:03] ERROR: boom", "l": "error"},
        ],
        "reset": False,
    }
    position = found["id"]
    stream.close()
    # A line half written is not sent before its end.
    with open(site.root / "server-logs" / "creative" / LOG, "a", encoding="utf-8") as file:
        file.write("[10:00:04] half")
    write_log(site, " a line", "[10:00:05] next")
    resumed = open_stream(streaming, "/live?s=creative&on=log", maintainer() | {"Last-Event-ID": position})
    resumed.until("hello")
    caught = resumed.until("log")
    assert [line["t"] for line in caught["data"]["lines"]] == ["[10:00:04] half a line", "[10:00:05] next"]
    resumed.close()


def test_a_rotated_log_is_read_on_from_the_old_file(streaming: Flask, site: Portal) -> None:
    write_log(site, "one")
    folder = site.root / "server-logs" / "creative"
    position = logs.live_tail(folder, INSTANCES["creative"])
    assert position is not None
    write_log(site, "two")
    os.rename(folder / LOG, folder / f"{LOG}.1")
    write_log(site, "three")
    found = logs.live_since(folder, INSTANCES["creative"], position[1])
    assert found is not None
    assert [line.text for line in found[0]] == ["two", "three"] and found[2] is False
    # A position of neither file: the last lines anew, the reader told to begin again.
    lost = logs.live_since(folder, INSTANCES["creative"], logs.Position(1, 5))
    assert lost is not None and [line.text for line in lost[0]] == ["three"] and lost[2] is True
    stream = open_stream(streaming, "/live?s=creative&on=log&last=1.5")
    stream.until("hello")
    assert stream.until("log")["data"]["reset"] is True
    stream.close()


def test_a_lost_right_ends_the_stream(streaming: Flask, site: Portal, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(portal, "LIVE_RECHECK", 0.0)
    stream = open_stream(streaming, "/live?s=creative&on=log", family("milo"))
    stream.until("hello")
    content = json.loads((site.root / "servers-status" / "status.json").read_text())
    content["servers"]["creative"]["managers"] = []
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))
    assert stream.until("end", 3.0)["data"] == {}


def test_an_admin_removed_from_people_json_loses_the_stream(
    streaming: Flask, site: Portal, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(portal, "LIVE_RECHECK", 0.0)
    stream = open_stream(streaming, "/live?s=creative&on=log")
    stream.until("hello")
    people(site.root, {"oscar": {"groups": ["family"]}})
    assert stream.until("end", 3.0)["data"] == {}


def test_more_lines_at_once_than_a_page_keeps_say_begin_anew(site: Portal) -> None:
    folder = site.root / "server-logs" / "creative"
    folder.mkdir(parents=True)
    write_log(site, "first")
    position = logs.live_tail(folder, INSTANCES["creative"])
    assert position is not None and logs.live_tail(folder, INSTANCES["creative"], 0) == ((), position[1])
    write_log(site, *(f"line {number}" for number in range(501)))
    found = logs.live_since(folder, INSTANCES["creative"], position[1])
    assert found is not None and found[2] is True and len(found[0]) == 500 and found[0][-1].text == "line 500"


def test_a_stream_gives_its_slot_back_once() -> None:
    given: list[str] = []
    never = live.Stream(iter([b"a"]), lambda: given.append("back"))
    never.close()
    never.close()
    assert given == ["back"]
    with pytest.raises(StopIteration):
        next(never)
    slots = live.Slots(2, 1)
    assert (slots.take("oscar"), slots.take("oscar"), slots.take("milo"), slots.take("nina")) == (
        "",
        "person",
        "",
        "busy",
    )
    slots.give_back("oscar")
    assert slots.take("nina") == ""


def test_the_log_part_says_where_its_lines_end(site: Portal) -> None:
    folder = site.root / "server-logs" / "creative"
    folder.mkdir(parents=True)
    tail: dict[str, Any] = {"v": 1, "instance": INSTANCES["creative"], "updated": stamp(NOW - 3), "lines": []}
    (folder / "latest.json").write_text(json.dumps(tail | {"running": True}))
    write_log(site, "one", "two")
    site.view = portal.create_app(make_config(site.root, "view", server_logs_dir=site.root / "server-logs"))
    answer = site.get("/s/creative/log/part", maintainer())
    assert answer.headers["x-portal-log-from"] == f"{(folder / LOG).stat().st_ino:x}.8"
    assert 'data-count="2"' in text(answer)


def test_the_watcher_without_inotify_looks_every_second(tmp_path: pathlib.Path) -> None:
    for use_inotify in (True, False):
        folder = tmp_path / f"later-{use_inotify}"
        watcher = live.Watcher(use_inotify)
        watcher.add([folder])
        seen = watcher.snapshot([folder])
        folder.mkdir()
        assert watcher.wait(seen, 3.0) == {folder}
        seen = watcher.snapshot([folder])
        (folder / "status.json").write_text("{}")
        assert watcher.wait(seen, 3.0) == {folder}
    watcher = live.Watcher()
    watcher.add([tmp_path])
    assert watcher.calls is not None  # Linux: inotify there


def test_view_opens_the_stream_with_live_on(site: Portal) -> None:
    folder = site.root / "server-logs" / "creative"
    folder.mkdir(parents=True)
    tail = {"v": 1, "instance": INSTANCES["creative"], "updated": stamp(NOW - 3), "running": True, "lines": ["old"]}
    (folder / "latest.json").write_text(json.dumps(tail))
    (folder / LOG).write_text("from the live tail\n")
    site.view = portal.create_app(make_config(site.root, "view", server_logs_dir=site.root / "server-logs"))
    page = text(site.get("/s/creative/log", maintainer()))
    assert "data-stream" not in page and "from the live tail" in page and ">old<" not in page
    site.view = portal.create_app(make_config(site.root, "view", server_logs_dir=site.root / "server-logs", live=True))
    page = text(site.get("/s/creative/log", maintainer()))
    assert 'data-stream="/live?s=creative&amp;on=progress,log,console"' in page
    inode = (folder / LOG).stat().st_ino
    assert f'data-topic="log" data-log-from="{inode:x}.19"' in page
    assert 'data-stream="/live?on=progress"' in text(site.get("/servers", maintainer()))


def test_the_live_mode_holds_its_streams_in_threads_of_its_own(site: Portal) -> None:
    settings = server.options(make_config(site.root, "live", live_connections=64))
    assert settings["threads"] == 64 + server.LIVE_SPARE and settings["worker_class"] == "gthread"
    assert server.options(make_config(site.root, "view"))["threads"] == 32
