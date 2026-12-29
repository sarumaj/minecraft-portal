"""A server's usage (stats.py, slice 3 of the Aternos roadmap): the host's samples of CPU, memory
and ticks per second (SERVER_STATS_DIR, <id>/stats.json) on the server page while it runs, for
those who hold server.stats (players and above, not viewers), refreshed through /s/<id>/usage;
every field checked alone, an old or another instance's file shown as none."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from typing import Any

import pytest
from conftest import INSTANCES, NOW, Portal, family, make_config, maintainer, text, with_roles

from minecraft_portal import app as portal
from minecraft_portal import policy, stats
from minecraft_portal.imports import stamp


@pytest.fixture(name="sampled")
def fixture_sampled(site: Portal) -> Portal:
    """The site with SERVER_STATS_DIR for view, main online."""
    for server in INSTANCES:
        (site.root / "server-stats" / server).mkdir(parents=True)
    site.view = portal.create_app(make_config(site.root, "view", server_stats_dir=site.root / "server-stats"))
    running(site)
    return site


def running(site: Portal, state: str = "online") -> None:
    entry: dict[str, Any] = {"state": state, "players": list[str](), "max_players": 20, "updated": stamp(NOW)}
    content: dict[str, Any] = {"servers": {"main": {"instance": INSTANCES["main"], "server": entry}}}
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))


def sample(site: Portal, **fields: Any) -> None:
    content: dict[str, Any] = {
        "v": 1,
        "instance": INSTANCES["main"],
        "updated": stamp(NOW - 5),
        "interval": 10,
        "cpu_percent": 150.0,
        "cpu_cores": 2.0,
        "mem_bytes": 3 * 1024**3,
        "mem_limit": 4 * 1024**3,
        "tps": 19.9,
        "mspt": 12.4,
        "history": [
            {"at": stamp(NOW - 25), "cpu_percent": 100.0, "mem_bytes": 2 * 1024**3, "tps": 20.0},
            {"at": stamp(NOW - 15), "cpu_percent": 120.0, "mem_bytes": 3 * 1024**3, "tps": 18.0},
            {"at": stamp(NOW - 5), "cpu_percent": 150.0, "mem_bytes": 3 * 1024**3, "tps": 19.9},
        ],
    }
    content.update(fields)
    (site.root / "server-stats" / "main" / "stats.json").write_text(json.dumps(content))


def card(site: Portal, headers: dict[str, str] | None = None) -> str:
    page = text(site.get("/s/main/", headers or maintainer()))
    assert 'aria-labelledby="h-usage"' in page
    return page.split('aria-labelledby="h-usage"')[1].split("</section>")[0]


def test_the_usage_shows_cpu_memory_and_tps_with_sparklines(sampled: Portal) -> None:
    sample(sampled)
    found = card(sampled)
    assert "75 %" in found and "of 2 cores" in found
    assert "3.0 GiB" in found and "of 4.0 GiB (75 %)" in found
    assert '<meter min="0" max="100" low="75" high="90" optimum="0" value="75">' in found
    assert "19.9" in found and "smooth" in found and "12.4 ms a tick" in found
    assert found.count('<svg class="spark"') == 3
    assert 'data-live="/s/main/usage" data-every="10"' in found


def test_laggy_and_slow_ticks_are_marked(sampled: Portal) -> None:
    sample(sampled, tps=12.0)
    assert 'class="gauge tps-laggy"' in card(sampled)
    sample(sampled, tps=17.0)
    assert 'class="gauge tps-slow"' in card(sampled)


def test_a_host_that_samples_no_tps_shows_the_rest(sampled: Portal) -> None:
    sample(sampled, tps=None, mspt=None, cpu_cores=None, history=[])
    found = card(sampled)
    assert "not known (Minecraft 1.20.3 and later)" in found and "of one core" in found
    assert "150 %" not in found and "100 %" in found
    assert 'class="spark"' not in found


@pytest.mark.parametrize(
    "change",
    [
        {"instance": "f" * 32},
        {"updated": stamp(NOW - 120)},
        {"updated": "soon"},
        {"v": 2},
    ],
)
def test_an_old_or_foreign_sample_shows_no_numbers(sampled: Portal, change: dict[str, Any]) -> None:
    sample(sampled, **change)
    assert "No numbers from the server yet" in card(sampled)


@pytest.mark.parametrize("content", [b"", b"[]", b"{", b"x" * 70_000])
def test_a_file_not_as_described_shows_no_numbers(sampled: Portal, content: bytes) -> None:
    (sampled.root / "server-stats" / "main" / "stats.json").write_bytes(content)
    assert "No numbers from the server yet" in card(sampled)


def test_values_out_of_range_are_left_out_alone(sampled: Portal) -> None:
    sample(sampled, cpu_percent=-1, mem_bytes=True, tps=25.0, mspt="12", mem_limit=0)
    found = card(sampled)
    assert "<strong>–</strong>" in found and "<meter" not in found
    usage = stats.read_usage(sampled.root / "server-stats" / "main", INSTANCES["main"], NOW)
    assert usage is not None and usage.cpu_percent is None and usage.tps is None and usage.mspt is None


def test_a_stopped_server_shows_no_usage_card(sampled: Portal) -> None:
    sample(sampled)
    running(sampled, "sleeping")
    # Nothing to show: the card is left out (its part, asked by the script, still says why).
    assert 'aria-labelledby="h-usage"' not in text(sampled.get("/s/main/", maintainer()))
    assert "The server does not run" in text(sampled.get("/s/main/usage", maintainer()))


def test_without_the_folder_there_is_no_card(site: Portal) -> None:
    running(site)
    assert 'aria-labelledby="h-usage"' not in text(site.get("/s/main/", maintainer()))
    assert site.get("/s/main/usage", maintainer()).status == 404


def test_the_part_alone_for_the_script(sampled: Portal) -> None:
    sample(sampled, interval=30)
    answer = sampled.get("/s/main/usage", maintainer())
    assert answer.status == 200
    assert answer.headers["X-Portal-Fragment"] == "live" and answer.headers["X-Portal-Every"] == "30"
    assert answer.headers["Cache-Control"] == "no-store"
    body = text(answer)
    assert "<html" not in body and "75 %" in body


def test_a_player_sees_the_usage_a_viewer_does_not(sampled: Portal) -> None:
    sample(sampled)
    assert "75 %" in card(sampled, family())
    assert policy.SERVER_PERMISSIONS["server.stats"] == policy.PLAYER
    assert "server.stats" not in policy.ROLE_PERMISSIONS["viewer"]


def test_a_stranger_gets_no_part(sampled: Portal) -> None:
    sample(sampled)
    answer = sampled.get("/s/main/usage", {"remote-user": "eve", "remote-groups": "guests"})
    assert answer.status == 403 and b"75 %" not in answer.body


def test_a_sparkline_needs_two_values_and_keeps_its_scale() -> None:
    usage = stats.Usage(
        updated=stamp(NOW),
        history=(stats.Sample(stamp(NOW), tps=20.0), stats.Sample(stamp(NOW), tps=10.0)),
    )
    assert usage.line("tps", 20) == "0.0,0.0 100.0,12.0"
    assert stats.Usage(updated=stamp(NOW), history=(stats.Sample(stamp(NOW), tps=20.0),)).line("tps", 20) == ""
    assert usage.line("cpu_percent") == ""


def test_the_history_is_kept_to_its_last_samples(sampled: Portal) -> None:
    sample(sampled, history=[{"at": stamp(NOW - n), "tps": 20.0} for n in range(200, 0, -1)] + [{"at": "x"}, 5])
    usage = stats.read_usage(sampled.root / "server-stats" / "main", INSTANCES["main"], NOW)
    assert usage is not None and len(usage.history) == stats.HISTORY_MAX
    assert usage.history[-1].at == stamp(NOW - 1)


def test_a_viewer_gets_no_card_and_no_part(site: Portal) -> None:
    with_roles(site)
    (site.root / "server-stats" / "main").mkdir(parents=True)
    (site.root / "policy" / "grants.csv").write_text(policy.render([policy.Grant("vera", "viewer")]))
    extra: dict[str, Any] = {"policy_file": site.root / "policy" / "grants.csv"}
    site.view = portal.create_app(make_config(site.root, "view", server_stats_dir=site.root / "server-stats", **extra))
    running(site)
    sample(site)
    vera = {"remote-user": "vera", "remote-groups": "guests", "host": "mc.example.org"}
    page = site.get("/s/main/", vera)
    assert page.status == 200 and 'aria-labelledby="h-usage"' not in text(page)
    assert site.get("/s/main/usage", vera).status == 403
    assert 'aria-labelledby="h-usage"' in text(site.get("/s/main/", family()))


@pytest.mark.parametrize(
    "change",
    [
        {"cpu_percent": 10**400, "tps": 10**400, "history": [{"at": stamp(NOW), "cpu_percent": 10**400}]},
        {"mem_bytes": None},
    ],
)
def test_huge_numbers_and_a_missing_memory_do_not_break_the_card(sampled: Portal, change: dict[str, Any]) -> None:
    sample(sampled, **change)
    found = card(sampled)
    assert "None" not in found
    if change.get("mem_bytes", 0) is None:
        assert "limit 4.0 GiB" in found


@pytest.mark.parametrize("version", [True, 1.0, "1"])
def test_a_version_that_is_no_whole_one_is_refused(sampled: Portal, version: Any) -> None:
    sample(sampled, v=version)
    assert "No numbers from the server yet" in card(sampled)


def test_a_sample_older_than_three_intervals_is_stale(sampled: Portal) -> None:
    sample(sampled, interval=5, updated=stamp(NOW - 16))
    assert "No numbers from the server yet" in card(sampled)
    sample(sampled, interval=5, updated=stamp(NOW - 14))
    assert "75 %" in card(sampled)
