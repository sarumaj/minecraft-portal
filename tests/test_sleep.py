"""Sleeping (slice 9 of the Aternos roadmap): when an empty server goes to sleep (the host's
sleeps_at, else empty_since plus sleep_minutes), "Keep it awake" for who may start it (a
keep_awake control request, limited per person), who started it (a person, or a player joining
in Minecraft: the host's wake on join) and the hint that joining wakes it."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from typing import Any

from conftest import INSTANCES, NOW, Portal, family, maintainer, servers_status, stranger, text, untimed

from minecraft_portal import control
from minecraft_portal.imports import stamp


def status(
    site: Portal, server: dict[str, Any] | None = None, requests: dict[str, Any] | None = None, name: str = "main"
) -> None:
    """The host's status of a server: online and empty, sleeping after 15 minutes, as of now."""
    entry: dict[str, Any] = {"state": "online", "players": [], "sleep_minutes": 15, "updated": stamp(NOW)}
    content: dict[str, Any] = {"servers": {name: {"instance": INSTANCES[name], "server": entry | (server or {})}}}
    if requests is not None:
        content["servers"][name]["requests"] = requests
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))


def page(site: Portal, headers: dict[str, str] | None = None) -> str:
    answer = site.get("/s/main/", headers or family())
    assert answer.status == 200
    return text(answer)


def written(site: Portal) -> list[dict[str, Any]]:
    return [json.loads(path.read_text()) for path in sorted((site.root / "control").glob("*.json"))]


def awake(site: Portal, headers: dict[str, str] | None = None, now: float = NOW) -> str:
    answer = site.post("/server/start", headers or family(), now=now, awake="1")
    assert answer.status == 303
    return answer.headers["Location"].split("&c=")[0]


# When it sleeps.


def test_the_page_says_when_an_empty_server_goes_to_sleep(site: Portal) -> None:
    status(site, {"sleeps_at": stamp(NOW + 12 * 60), "awake_until": stamp(NOW + 12 * 60)})
    shown = page(site)
    assert "it goes to sleep at" in shown and "(in 12 min)" in shown
    # Kept awake until the time it goes to sleep: the time is said once.
    assert "Kept awake until" not in shown
    status(site, {"sleeps_at": stamp(NOW + 12 * 60), "awake_until": stamp(NOW + 5 * 60)})
    assert "Kept awake until" in page(site)


def test_without_sleeps_at_the_time_comes_from_empty_since(site: Portal) -> None:
    status(site, {"empty_since": stamp(NOW - 5 * 60)})
    assert "(in 10 min)" in page(site)


def test_without_its_own_empty_since_the_servers_status_one_counts(site: Portal) -> None:
    content = servers_status(site.root)
    content["running"] = {"server": "main", "players": 0, "empty_since": stamp(NOW - 14 * 60)}
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))
    status(site)
    assert "(in 1 min)" in page(site)


def test_nothing_is_said_without_a_time_or_while_someone_plays(site: Portal) -> None:
    status(site)
    assert "goes to sleep at" not in page(site)
    status(site, {"players": ["Alex_1"], "sleeps_at": stamp(NOW + 60)})
    assert "goes to sleep at" not in page(site)
    status(site, {"state": "sleeping", "sleeps_at": stamp(NOW + 60)})
    assert "goes to sleep at" not in page(site)


# Keep it awake.


def test_who_may_start_it_keeps_it_awake(site: Portal) -> None:
    status(site, {"sleeps_at": stamp(NOW + 60)})
    assert 'name="awake" value="1"' in page(site)
    assert awake(site) == "/s/main/?m=awake_asked"
    [request] = written(site)
    assert request["action"] == "keep_awake" and request["by"] == "alice" and request["server"] == "main"


def test_no_keep_awake_without_the_hosts_sleep_time_or_while_it_does_not_run(site: Portal) -> None:
    status(site, {"empty_since": stamp(NOW)})
    assert 'name="awake"' not in page(site)
    assert awake(site) == "/s/main/?m=awake_not_online"
    status(site, {"state": "sleeping", "sleeps_at": stamp(NOW + 60)})
    assert awake(site) == "/s/main/?m=awake_not_online"
    assert not written(site)


def test_someone_not_on_the_whitelist_cannot_keep_it_awake(site: Portal) -> None:
    status(site, {"sleeps_at": stamp(NOW + 60)})
    assert site.get("/s/main/", stranger()).status == 403
    assert site.post("/server/start", stranger(), awake="1").status == 403
    # alice is on main's whitelist, not on creative's.
    status(site, {"sleeps_at": stamp(NOW + 60)}, name="creative")
    shown = text(site.get("/s/creative/", family()))
    assert "goes to sleep at" in shown and 'name="awake"' not in shown
    answer = site.post("/server/start", family(), server="creative", awake="1")
    assert answer.headers["Location"] == "/s/creative/?m=start_whitelist"
    assert not written(site)


def test_an_old_status_neither_shows_the_time_nor_takes_a_keep_awake(site: Portal) -> None:
    status(site, {"sleeps_at": stamp(NOW + 600), "updated": stamp(NOW - 600)})
    assert "goes to sleep at" not in page(site)
    assert awake(site) == "/s/main/?m=awake_not_online"


def test_one_keep_awake_at_a_time_and_a_few_an_hour(site: Portal) -> None:
    status(site, {"sleeps_at": stamp(NOW + 60)})
    assert awake(site) == "/s/main/?m=awake_asked"
    assert awake(site, now=NOW + 1) == "/s/main/?m=awake_waiting"
    for minute in range(1, control.KEEP_AWAKE_PER_HOUR):
        done = {r["id"]: {"action": "keep_awake", "state": "done", "message": "done"} for r in written(site)}
        status(site, {"sleeps_at": stamp(NOW + 60)}, done)
        assert awake(site, now=NOW + minute * 40) == "/s/main/?m=awake_asked"
    done = {r["id"]: {"action": "keep_awake", "state": "done", "message": "done"} for r in written(site)}
    status(site, {"sleeps_at": stamp(NOW + 60)}, done)
    assert awake(site, now=NOW + 200) == "/s/main/?m=awake_limit"
    # Someone else may; and the person again an hour after their first.
    assert awake(site, maintainer(), now=NOW + 200) == "/s/main/?m=awake_asked"
    done = {r["id"]: {"action": "keep_awake", "state": "done", "message": "done"} for r in written(site)}
    status(site, {"sleeps_at": stamp(NOW + 3700), "updated": stamp(NOW + 3601)}, done)
    assert awake(site, now=NOW + 3601) == "/s/main/?m=awake_asked"


def test_the_hosts_answer_at_its_cap_is_shown(site: Portal) -> None:
    status(site, requests={"20261214T100000Z-0123abcd": {"action": "keep_awake", "by": "oscar",
                                                         "state": "failed", "message": "awake_max"}})  # fmt: skip
    shown = page(site, maintainer())
    assert "Kept awake" in shown and "longest time already" in shown


# Who woke it, and waking it by joining.


def test_the_page_says_who_started_it(site: Portal) -> None:
    started = {"action": "start", "by": "oscar", "state": "done", "message": "done", "created": stamp(NOW - 60)}
    status(site, requests={"20261214T100000Z-0123abcd": started})
    assert "Started by oscar" in page(site)


def test_a_restart_after_the_start_hides_who_started_it(site: Portal) -> None:
    started = {"action": "start", "by": "oscar", "state": "done", "message": "done", "created": stamp(NOW - 600)}
    restarted = {"action": "restart", "by": "milo", "state": "done", "message": "done", "created": stamp(NOW - 60)}
    status(site, requests={"20261214T100000Z-0123abcd": started, "20261214T100500Z-0123abcd": restarted})
    assert "Started by" not in page(site)


def test_the_page_is_shown_again_as_the_minutes_pass(site: Portal) -> None:
    status(site, {"sleeps_at": stamp(NOW + 12 * 60)})
    states = json.loads(site.get("/progress", family()).body)["states"]
    later = json.loads(site.get("/progress", family(), now=NOW + 61).body)["states"]
    assert states["sleep-main"] != later["sleep-main"]
    assert "sleep-main" in page(site)


def test_a_start_that_replaces_waits_for_the_hosts_sleep_time(site: Portal) -> None:
    content = servers_status(site.root)
    content["running"] = {"server": "main", "players": 0, "empty_since": stamp(NOW - 60)}
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))
    # Kept awake: the host's sleeps_at is later than empty_since plus 15 minutes.
    status(site, {"sleeps_at": stamp(NOW + 40 * 60)})
    shown = text(site.get("/s/creative/", family("milo")))
    assert f"at about {stamp(NOW + 40 * 60)[:10]} {stamp(NOW + 40 * 60)[11:16]} UTC" in untimed(shown)


def test_a_start_by_a_player_joining_names_the_player(site: Portal) -> None:
    started = {"action": "start", "by": "join", "via": "join", "player": "Steve", "state": "done",
               "message": "done", "created": stamp(NOW - 60)}  # fmt: skip
    status(site, requests={"20261214T100000Z-0123abcd": started})
    assert "Started by Steve joining in Minecraft" in page(site)
    assert "by Steve joining in Minecraft" in page(site, maintainer())
    # A name that is none is left out: the start shows as by join.
    status(site, requests={"20261214T100000Z-0123abcd": started | {"player": "<b>x</b>"}})
    assert "Started by join" in page(site) and "&lt;b&gt;" not in page(site)


def test_joining_wakes_it_when_the_host_says_so(site: Portal) -> None:
    status(site, {"state": "sleeping"})
    assert "Joining it in Minecraft wakes it up" not in page(site)
    servers_status(site.root, main={"wake_on_join": True})
    assert "Joining it in Minecraft wakes it up" in page(site)
    content = servers_status(site.root)
    content["wake_on_join"] = True
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))
    assert "Joining it in Minecraft wakes it up" in page(site)
