"""Named backups and the backups at a stop (slice 12 of the Aternos roadmap): a manual backup may
take a name (label, checked here and by the host, kept in the archive's name), shown on the
backups page; the host's backups made when the server stopped or went to sleep say so."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from typing import Any

import pytest
from conftest import INSTANCES, NOW, Portal, maintainer, text

from minecraft_portal import control
from minecraft_portal.imports import stamp


def status(site: Portal) -> None:
    entry: dict[str, Any] = {"state": "online", "players": [], "updated": stamp(NOW)}
    content: dict[str, Any] = {"servers": {"main": {"instance": INSTANCES["main"], "server": entry}}}
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))


def written(site: Portal) -> list[dict[str, Any]]:
    return [json.loads(path.read_text()) for path in sorted((site.root / "control").glob("*.json"))]


def test_a_backup_takes_a_name(site: Portal) -> None:
    status(site)
    assert 'name="label"' in text(site.get("/s/main/backups", maintainer()))
    answer = site.post("/backups/create", maintainer(), label=" before the dragon (2) ")
    assert answer.headers["Location"].split("&c=")[0] == "/s/main/backups?m=backup_asked"
    [request] = written(site)
    assert request["action"] == "backup" and request["label"] == "before the dragon (2)"


def test_a_backup_without_a_name_sends_none(site: Portal) -> None:
    status(site)
    site.post("/backups/create", maintainer(), label="  ")
    assert "label" not in written(site)[0]


@pytest.mark.parametrize("label", ["a/b", "../x", "a..b", "v1.", "x" * 41, "§a", "a\nb", "naïve", "a$b", "a_b"])
def test_a_name_a_backup_cannot_have_is_refused(site: Portal, label: str) -> None:
    status(site)
    answer = site.post("/backups/create", maintainer(), label=label)
    assert answer.headers["Location"] == "/s/main/backups?m=backup_label"
    assert not written(site)


def test_names_and_the_hosts_stop_and_sleep_backups_are_listed(site: Portal) -> None:
    status(site)
    folder = site.root / "backups" / "main"
    for name in (
        "2026-12-14T095900Z-manual-before_the_dragon.tar.gz",
        "2026-12-14T080000Z-stop.tar.gz",
        "2026-12-14T070000Z-sleep.tar.gz",
        "2026-12-14T060000Z-manual.tar.gz",
    ):
        (folder / name).write_bytes(b"x")
    shown = text(site.get("/s/main/backups", maintainer()))
    assert "<strong>before the dragon</strong> · backed up by hand" in shown
    assert "made when the server stopped" in shown and "made when the server went to sleep" in shown
    assert [b.label for b in control.list_backups(folder)] == ["before the dragon", "", "", ""]
    assert [b.reason for b in control.list_backups(folder)] == ["manual", "stop", "sleep", "manual"]


def test_back_up_and_download_keeps_the_name(site: Portal) -> None:
    status(site)
    site.post("/backups/create", maintainer(), label="for Anna", download="1")
    [request] = written(site)
    assert request["label"] == "for Anna" and request["download"] is True


@pytest.mark.parametrize("label", ["final", "sleep", "a.b (2)+c d-e", "x" * 40])
def test_every_name_allowed_makes_an_archive_the_page_lists_and_serves(site: Portal, label: str) -> None:
    status(site)
    site.post("/backups/create", maintainer(), label=label)
    [request] = written(site)
    name = f"2026-12-14T095900Z-manual-{request['label'].replace(' ', '_')}.tar.gz"
    (site.root / "backups" / "main" / name).write_bytes(b"x")
    [listed] = control.list_backups(site.root / "backups" / "main")
    assert (listed.name, listed.reason, listed.label) == (name, "manual", label)
    assert site.get(f"/s/main/backups/{name}", maintainer()).status == 200
