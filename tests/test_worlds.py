"""Worlds (slice 10 of the Aternos roadmap): "Back up and download" (a backup request with
download, its archive linked once the host lists it done), the world as the host reads it, a new
world (seed, type, structures, or the same seed) and the Nether or the End reset by the owner and
the admins, the server's id typed; each a control request the host checks again."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from typing import Any

import pytest
from conftest import INSTANCES, NOW, Portal, family, maintainer, text

from minecraft_portal.imports import stamp

WORLD = {"seed": "-4172144997902289642", "level_type": "normal", "structures": True,
         "dimensions": ["overworld", "nether"], "read": stamp(NOW)}  # fmt: skip


def status(site: Portal, server: dict[str, Any] | None = None, requests: dict[str, Any] | None = None) -> None:
    entry: dict[str, Any] = {"state": "online", "players": [], "updated": stamp(NOW), **(server or {})}
    content: dict[str, Any] = {"servers": {"main": {"instance": INSTANCES["main"], "server": entry}}}
    if requests is not None:
        content["servers"]["main"]["requests"] = requests
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))


def written(site: Portal) -> list[dict[str, Any]]:
    return [json.loads(path.read_text()) for path in sorted((site.root / "control").glob("*.json"))]


def world(site: Portal, headers: dict[str, str] | None = None, **form: Any) -> str:
    answer = site.post("/server/world", headers or maintainer(), purpose="world", **form)
    assert answer.status == 303
    return answer.headers["Location"].split("&c=")[0]


def backup_file(site: Portal, name: str) -> None:
    (site.root / "backups" / "main" / name).write_bytes(b"x" * 10)


# Back up and download.


def test_back_up_and_download_writes_a_backup_with_download(site: Portal) -> None:
    status(site)
    shown = text(site.get("/s/main/backups", maintainer()))
    assert 'name="download" value="1"' in shown and "Back up and download" in shown
    answer = site.post("/backups/create", maintainer(), download="1")
    assert answer.headers["Location"].split("&c=")[0] == "/s/main/backups?m=download_asked"
    [request] = written(site)
    assert request["action"] == "backup" and request["download"] is True


def test_the_backup_the_host_names_is_offered_once_done(site: Portal) -> None:
    backup_file(site, "2026-12-14T095900Z-manual.tar.gz")
    backup_file(site, "2026-12-14T095800Z-manual.tar.gz")
    entry = {"action": "backup", "by": "oscar", "state": "done", "message": "done", "created": stamp(NOW - 120),
             "backup": "2026-12-14T095800Z-manual.tar.gz"}  # fmt: skip
    status(site, requests={"20261214T095800Z-0123abcd": entry})
    shown = text(site.get("/s/main/backups", maintainer()))
    assert (
        "Your copy of" in shown
        and 'href="/s/main/backups/2026-12-14T095800Z-manual.tar.gz"' in shown.split("Your copy of")[1].split("</p>")[0]
    )


def test_without_the_hosts_name_the_newest_backup_after_the_request_is_offered(site: Portal) -> None:
    backup_file(site, "2026-12-14T095900Z-manual.tar.gz")
    entry = {"action": "backup", "by": "oscar", "state": "done", "message": "done", "created": stamp(NOW - 120)}
    status(site, requests={"20261214T095800Z-0123abcd": entry})
    assert "Your copy of" in text(site.get("/s/main/backups", maintainer()))
    # Not someone else's, not one still under way, not an old one.
    status(site, requests={"20261214T095800Z-0123abcd": entry | {"by": "milo"}})
    assert "Your copy of" not in text(site.get("/s/main/backups", maintainer()))
    status(site, requests={"20261214T095800Z-0123abcd": entry | {"state": "running"}})
    assert "Your copy of" not in text(site.get("/s/main/backups", maintainer()))
    status(site, requests={"20261214T095800Z-0123abcd": entry | {"created": stamp(NOW - 7200)}})
    assert "Your copy of" not in text(site.get("/s/main/backups", maintainer()))


# The world.


def test_the_world_card_shows_only_with_the_hosts_world_part(site: Portal) -> None:
    status(site)
    assert 'action="/server/world"' not in text(site.get("/s/main/import", maintainer()))
    status(site, {"world": WORLD})
    shown = text(site.get("/s/main/import", maintainer()))
    assert "-4172144997902289642" in shown and "Overworld, Nether" in shown
    assert 'action="/server/world"' in shown and 'value="nether"' in shown and 'value="end"' in shown


def test_a_new_world_is_asked_for_with_the_name_typed(site: Portal) -> None:
    status(site, {"world": WORLD})
    assert world(site, action="new_world", seed="my seed", level_type="amplified", structures="false",
                 confirm="main") == "/s/main/?m=new_world_asked"  # fmt: skip
    [request] = written(site)
    assert request["action"] == "new_world" and request["seed"] == "my seed" and request["keep_seed"] is False
    assert request["level_type"] == "amplified" and request["structures"] is False and request["role"] == "owner"


def test_the_same_seed_sends_no_seed(site: Portal) -> None:
    status(site, {"world": WORLD})
    world(site, action="new_world", seed="ignored", keep_seed="1", level_type="normal", confirm="main")
    [request] = written(site)
    assert request["keep_seed"] is True and request["seed"] == ""


def test_a_dimension_is_reset(site: Portal) -> None:
    status(site, {"world": WORLD})
    assert world(site, action="reset_dimension", dimension="end", confirm="main") == "/s/main/?m=reset_dimension_asked"
    [request] = written(site)
    assert request["action"] == "reset_dimension" and request["dimension"] == "end"


@pytest.mark.parametrize(
    ("form", "message"),
    [
        ({"action": "new_world", "level_type": "normal", "confirm": "Main"}, "world_confirm"),
        ({"action": "new_world", "level_type": "normal"}, "world_confirm"),
        ({"action": "new_world", "level_type": "debug", "confirm": "main"}, "world_invalid"),
        ({"action": "new_world", "seed": "x'; rm -rf /", "confirm": "main"}, "world_invalid"),
        ({"action": "new_world", "seed": "a" * 33, "confirm": "main"}, "world_invalid"),
        ({"action": "new_world", "structures": "maybe", "confirm": "main"}, "world_invalid"),
        ({"action": "reset_dimension", "dimension": "overworld", "confirm": "main"}, "world_invalid"),
        ({"action": "delete_world", "confirm": "main"}, "world_invalid"),
        ({"action": "new_world", "seed": "a\nstop", "confirm": "main"}, "world_invalid"),
        ({"action": "new_world", "seed": "a\\b", "confirm": "main"}, "world_invalid"),
        ({"action": "new_world", "keep_seed": "yes", "confirm": "main"}, "world_invalid"),
    ],
)
def test_a_wrong_world_form_is_refused(site: Portal, form: dict[str, Any], message: str) -> None:
    status(site, {"world": WORLD})
    assert world(site, **form) == f"/s/main/import?m={message}"
    assert not written(site)


def test_no_world_action_without_the_hosts_world_part(site: Portal) -> None:
    status(site)
    assert world(site, action="reset_dimension", dimension="end", confirm="main") == "/s/main/?m=world_unsupported"
    assert not written(site)


def test_a_family_member_or_manager_may_not_touch_the_world(site: Portal) -> None:
    status(site, {"world": WORLD})
    assert site.post("/server/world", family(), purpose="world", action="reset_dimension", dimension="end",
                     confirm="main").status == 403  # fmt: skip
    answer = site.post("/server/world", family("milo"), purpose="world", server="creative",
                       action="reset_dimension", dimension="end", confirm="creative")  # fmt: skip
    assert answer.status == 403
    assert not written(site)


def test_a_second_world_action_waits_for_the_first(site: Portal) -> None:
    status(site, {"world": WORLD})
    world(site, action="reset_dimension", dimension="end", confirm="main")
    assert world(site, action="reset_dimension", dimension="nether", confirm="main") == "/s/main/?m=action_waiting"
    assert world(site, action="new_world", level_type="normal", confirm="main") == "/s/main/?m=action_waiting"


def test_a_world_part_not_as_it_should_be_is_read_field_by_field(site: Portal) -> None:
    bad = {"seed": "<script>", "level_type": "debug", "structures": "yes", "dimensions": ["nether", "moon", 3]}
    status(site, {"world": bad})
    card = text(site.get("/s/main/import", maintainer())).split('id="h-world"')[1]
    assert "script" not in card and "not known" in card and "Nether" in card and "moon" not in card
    facts = card.split("</dl>")[0]
    assert "World type" not in facts and "structures" not in facts


def test_another_backup_made_since_is_not_offered_as_yours(site: Portal) -> None:
    backup_file(site, "2026-12-14T095900Z-before-restore.tar.gz")
    entry = {"action": "backup", "by": "oscar", "state": "done", "message": "done", "created": stamp(NOW - 120)}
    status(site, requests={"20261214T095800Z-0123abcd": entry})
    assert "Your copy of" not in text(site.get("/s/main/backups", maintainer()))
