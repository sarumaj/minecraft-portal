"""Local times: every time a page shows is a <time> with its UTC datetime, which portal.js shows in
the browser's zone; its text (UTC) stays for a browser without the script. The texts sent as
text (an operation's, /progress) keep the UTC text without HTML."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from typing import Any

from conftest import INSTANCES, NOW, Portal, family, maintainer, text

from minecraft_portal import ui
from minecraft_portal.imports import stamp


def test_a_time_is_a_time_tag_with_its_utc_text() -> None:
    assert ui.time_tag("2026-12-24T10:05:59Z") == (
        '<time datetime="2026-12-24T10:05:59Z" data-time="date">2026-12-24 10:05 UTC</time>'
    )
    assert ui.time_tag(0.0, short=True) == '<time datetime="1970-01-01T00:00:00Z" data-time="clock">00:00 UTC</time>'


def test_what_is_no_time_stays_its_text_escaped() -> None:
    assert ui.time_tag("garbage<") == "garbage&lt;"
    # The plain texts keep their form.
    assert ui.when("2026-12-24T10:05:59Z") == "2026-12-24 10:05 UTC"


def online_and_empty(site: Portal, **server: Any) -> None:
    entry: dict[str, Any] = {
        "state": "online",
        "players": list[str](),
        "sleep_minutes": 15,
        "updated": stamp(NOW),
    } | server
    content = {"servers": {"main": {"instance": INSTANCES["main"], "server": entry}}}
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))


def test_the_server_page_s_times_are_time_tags(site: Portal) -> None:
    online_and_empty(site, sleeps_at=stamp(NOW + 12 * 60), awake_until=stamp(NOW + 20 * 60))
    shown = text(site.get("/s/main/", family()))
    # "As of …" and the sleep's clock times, each in a <time>.
    assert f'<time datetime="{stamp(NOW)}" data-time="date">' in shown
    assert f'<time datetime="{stamp(NOW + 12 * 60)}" data-time="clock">' in shown
    assert f'<time datetime="{stamp(NOW + 20 * 60)}" data-time="clock">' in shown


def test_the_backups_times_are_time_tags(site: Portal) -> None:
    (site.folder("backups") / "2026-12-13T100000Z-manual.tar.gz").write_bytes(b"x")
    shown = text(site.get("/s/main/backups", maintainer()))
    assert (
        '<strong><time datetime="2026-12-13T10:00:00Z" data-time="date">2026-12-13 10:00 UTC</time></strong>' in shown
    )


def test_the_texts_sent_as_text_keep_no_html(site: Portal) -> None:
    # A failed start's time is an operation's detail: /progress sends it as text.
    result = {"kind": "start", "state": "failed", "reason": "unhealthy", "finished_at": stamp(NOW - 300)}
    entry: dict[str, Any] = {
        "instance": INSTANCES["main"],
        "server": {"state": "failed", "updated": stamp(NOW), "result": result},
    }
    (site.root / "control-status" / "status.json").write_text(json.dumps({"servers": {"main": entry}}))
    answered = text(site.get("/progress", maintainer()))
    assert ui.when(NOW - 300) in answered and "<time" not in answered


def test_portal_js_shows_the_times_in_the_browser_s_zone(site: Portal) -> None:
    script = text(site.get("/static/portal.js", family()))
    assert 'querySelectorAll("time[data-time][datetime]:not([data-local])")' in script
    # Also in the parts put in place after the page (the live parts, Modrinth's results).
    assert script.count("localTimes(box);") == 2 and "localTimes(document);" in script
