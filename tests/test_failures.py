"""Why a job or the running server failed, and what to do (slice 2 of the Aternos roadmap): the
host's result with its finer causes (a crash, a downgrade, a mod that crashed, …) in plain words,
advice per reason, and for those who may read the server's log (server.log: admins, owners,
managers) the host's redacted lines around it (logs.py), never anybody else."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import json
from typing import Any

import pytest
from conftest import INSTANCES, NOW, Portal, family, make_config, maintainer, text

from minecraft_portal import app as portal
from minecraft_portal import logs, policy
from minecraft_portal.imports import stamp

ENDED = stamp(NOW - 300)
KEY = "failed-{server}-" + ENDED.translate(str.maketrans("", "", "-:"))


@pytest.fixture(name="logged")
def fixture_logged(site: Portal) -> Portal:
    """The site with SERVER_LOGS_DIR for view."""
    for server in INSTANCES:
        (site.root / "server-logs" / server).mkdir(parents=True)
    site.view = portal.create_app(make_config(site.root, "view", server_logs_dir=site.root / "server-logs"))
    return site


def failed(site: Portal, server: str = "main", **result: Any) -> None:
    fields = {"kind": "start", "state": "failed", "reason": "unhealthy", "finished_at": ENDED} | result
    entry = {"instance": INSTANCES[server], "server": {"state": "failed", "updated": stamp(NOW), "result": fields}}
    (site.root / "control-status" / "status.json").write_text(json.dumps({"servers": {server: entry}}))


def excerpt(site: Portal, lines: list[Any], server: str = "main", **fields: Any) -> None:
    content = {"v": 1, "finished_at": ENDED, "source": "log", "lines": lines} | fields
    (site.root / "server-logs" / server / "failure.json").write_text(json.dumps(content))


def card(site: Portal, headers: dict[str, str], server: str = "main") -> str:
    page = text(site.get(f"/s/{server}/", headers))
    marker = f'data-failure="{KEY.format(server=server)}"'
    assert marker in page
    return page.split(marker)[1].split("</section>")[0]


def manager() -> dict[str, str]:
    return family("milo")


# The causes and what to do.


def test_a_crash_says_the_server_crashed_and_what_to_do(site: Portal) -> None:
    failed(site, kind="crash", reason="")
    found = card(site, family())
    assert "The server stopped by itself: it crashed." in found
    assert "Start it again. If it crashes again soon" in found


def test_a_mod_that_crashed_the_server_is_named(site: Portal) -> None:
    failed(site, kind="crash", reason="", detail="mod_crash", mod="create")
    found = card(site, family())
    assert "The mod create crashed the server" in found
    assert "Start it again." not in found


@pytest.mark.parametrize(
    ("detail", "words"),
    [
        ("downgrade", "Minecraft cannot load a world backwards"),
        ("bad_choice", "The choice of software could not be read"),
        ("unsupported_version", "This Minecraft version is not supported here yet"),
        ("port_in_use", "Another program holds the server&#39;s port"),
        ("world_corrupt", "The world&#39;s files are damaged"),
        ("watchdog", "The server hung"),
        ("mod_crash", "A mod crashed the server"),
    ],
)
def test_each_new_detail_has_its_words(site: Portal, detail: str, words: str) -> None:
    failed(site, kind="pack", reason="version_mismatch", detail=detail)
    assert words in card(site, family())


@pytest.mark.parametrize(
    ("reason", "words"),
    [
        ("version_mismatch", "Use a modpack made for the server&#39;s Minecraft version"),
        ("loader_mismatch", "Use a Fabric modpack that includes Fabric API"),
        ("download_failed", "Often a short outage at Modrinth"),
        ("unhealthy", "Remove the mod added or changed last"),
        ("backup_failed", "Nothing was changed."),
        ("copy_failed", "Upload the modpack again"),
        ("no_space", "Delete backups or modpacks no longer needed"),
        ("stop_failed", "Wait a few minutes and try again"),
        ("timeout", "A large modpack takes long on its first start"),
        ("error", "Try again in a few minutes"),
        ("cosmic_rays", "Try again in a few minutes"),
    ],
)
def test_each_reason_says_what_to_do(site: Portal, reason: str, words: str) -> None:
    failed(site, reason=reason)
    found = card(site, family())
    assert words in found and "Upload a fixed modpack" not in found


# The log's lines around it.


def test_the_log_lines_show_for_an_admin_with_errors_marked(logged: Portal) -> None:
    excerpt(
        logged,
        [
            "[10:15:30] [main/INFO]: Loading 42 mods",
            "[10:15:31] [main/WARN]: Mod sodium uses a deprecated API",
            "[10:15:32] [main/ERROR]: Mod create requires flywheel 1.0",
            "\tat net.fabricmc.loader.impl.FabricLoaderImpl.load(FabricLoaderImpl.java:1)",
        ],
    )
    failed(logged)
    found = card(logged, maintainer())
    assert '<details class="excerpt"><summary>The server&#39;s log around it (4 lines)</summary>' in found
    assert (
        '<li data-n="2" class="warn"><code>[10:15:31] [main/WARN]: Mod sodium uses a deprecated API</code></li>'
        in found
    )
    assert (
        '<li data-n="3" class="error"><code>[10:15:32] [main/ERROR]: Mod create requires flywheel 1.0</code></li>'
        in found
    )
    assert '<li data-n="4" class="error"><code>    at net.fabricmc' in found
    assert '<li data-n="1"><code>[10:15:30] [main/INFO]: Loading 42 mods</code></li>' in found


def test_a_manager_reads_the_lines_and_a_player_does_not(logged: Portal) -> None:
    excerpt(logged, ["[10:15:32] [main/ERROR]: boom"], server="creative")
    failed(logged, server="creative")
    assert "boom" in card(logged, manager(), "creative")
    assert "boom" not in card(logged, family("alice"), "creative")
    assert 'class="excerpt"' not in card(logged, family("alice"), "creative")


def test_the_lines_of_another_failure_are_not_shown(logged: Portal) -> None:
    excerpt(logged, ["old"], finished_at=stamp(NOW - 9000))
    failed(logged)
    assert 'class="excerpt"' not in card(logged, maintainer())


@pytest.mark.parametrize(
    "content",
    [b"", b"[]", b"{", b'{"v": 2, "lines": ["x"]}', b'{"v": 1, "finished_at": "soon", "lines": ["x"]}'],
)
def test_a_file_not_as_described_shows_no_lines(logged: Portal, content: bytes) -> None:
    (logged.root / "server-logs" / "main" / "failure.json").write_bytes(content)
    failed(logged)
    assert 'class="excerpt"' not in card(logged, maintainer())


def test_without_a_logs_folder_no_lines_are_shown(site: Portal) -> None:
    failed(site)
    assert 'class="excerpt"' not in card(site, maintainer())


def test_the_lines_are_escaped_cut_and_counted(logged: Portal) -> None:
    excerpt(logged, ["<script>alert(1)</script>", 7, "x." * 450, *(["y"] * 300)], source="crash_report")
    failed(logged)
    found = card(logged, maintainer())
    assert "<script>alert" not in found and "&lt;script&gt;" in found
    assert "The crash report (200 lines)" in found
    assert "x." * 250 + "</code>" in found


# The redaction (the host's is the rule; this is a second net).


@pytest.mark.parametrize(
    ("line", "shown"),
    [
        ("Alex_1[/203.0.113.7:51234] logged in", "Alex_1[/<ip>:51234] logged in"),
        ("from 2001:db8::1 port 5", "from <ip> port 5"),
        ("from fe80:0:0:0:1:2:3:4 now", "from <ip> now"),
        ("mail admin@example.org now", "mail <email> now"),
        ("rcon.password=hunter2 set", "rcon.password=<hidden> set"),
        ('token: "abc def" given', "token: <hidden> given"),
        ("Authorization: Bearer abcdefghijkl", "Authorization: <hidden> <hidden>"),
        ("Authorization: Bearer short", "Authorization: <hidden> <hidden>"),
        ("access_token=abc123 now", "access_token=<hidden> now"),
        ('{"token": "abc123", "x": 1}', '{"token": <hidden>, "x": 1}'),
        ('token="abc\\"xyz" end', "token=<hidden> end"),
        ("from 192.0.2.1.", "from <ip>."),
        ("mapped 0:0:0:0:0:ffff:192.0.2.1 here", "mapped <ip> here"),
        ("at [2001:db8::7]:25565 now", "at <ip>:25565 now"),
        ("Packet net.minecraft.network.protocol.game.ClientboundUpdateAttributesPacket", None),
        ("time 10:15:30 and 12:00", None),
        ("hash 3f2a" + "9" * 40, "hash <hidden>"),
        ("key " + "A1" * 20, "key <hidden>"),
        ("key " + "A" * 40, None),
        ("[10:15:30] [Server thread/INFO]: Done (3.2s)!", "[10:15:30] [Server thread/INFO]: Done (3.2s)!"),
        ("UUID of player Alex_1 is 069a79f4-44e9-4726-a5be-fca90e38aaf5", None),
        ("Mod net.minecraft.server.MinecraftServer::tick failed", None),
        ("version 1.21.11 loaded", None),
    ],
)
def test_redaction(line: str, shown: str | None) -> None:
    assert logs.redact(line) == (line if shown is None else shown)


def test_a_long_hostile_line_is_redacted_quickly() -> None:
    for line in (":" * 2000, "a:" * 1000, "password=" * 300, "1." * 1000, '"' * 1000):
        logs.lines_of([line])


def test_a_lone_surrogate_does_not_break_the_page(logged: Portal) -> None:
    (logged.root / "server-logs" / "main" / "failure.json").write_text(
        '{"v": 1, "finished_at": "%s", "source": "log", "lines": ["bad \\ud800 line"]}' % ENDED
    )
    failed(logged)
    assert "bad ? line" in card(logged, maintainer())


def test_the_lines_are_never_in_progress(logged: Portal) -> None:
    excerpt(logged, ["SENTINEL-LINE"])
    failed(logged)
    answer = logged.get("/progress", maintainer())
    assert answer.status == 200 and b"SENTINEL-LINE" not in answer.body


def test_a_detail_gets_no_modpack_advice(site: Portal) -> None:
    failed(site, kind="crash", reason="", detail="watchdog")
    assert "Upload a fixed modpack" not in card(site, family())


def test_another_servers_manager_does_not_read_the_lines(logged: Portal) -> None:
    # milo manages creative but not main: main's lines stay hidden from him.
    excerpt(logged, ["main-only"])
    failed(logged)
    assert "main-only" not in text(logged.get("/s/main/", manager()))


def test_the_pack_page_shows_a_switchs_lines_to_a_manager(logged: Portal) -> None:
    excerpt(logged, ["switch-line"], server="creative")
    failed(logged, server="creative", kind="pack", reason="unhealthy")
    assert "switch-line" in text(logged.get("/s/creative/packs", manager()))
    assert "switch-line" not in text(logged.get("/s/creative/packs", family("alice")))


def test_control_characters_are_dropped() -> None:
    (line,) = logs.lines_of(["\x1b[31mred\x1b[0m\x00"])
    assert line.text == "[31mred[0m" and line.number == 1


def test_server_log_is_held_by_admins_owners_managers_and_moderators_alone() -> None:
    assert policy.SERVER_PERMISSIONS["server.log"] == policy.MODERATOR
    held = {role for role, permissions in policy.ROLE_PERMISSIONS.items() if "server.log" in permissions}
    assert held == {"admin", "owner", "manager", "moderator"}


def test_the_config_reads_server_logs_dir(site: Portal) -> None:
    config = make_config(site.root, "view")
    assert config.server_logs_dir is None
    assert dataclasses.replace(config, server_logs_dir=site.root).server_logs_dir == site.root
