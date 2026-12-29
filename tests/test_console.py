"""The live console (slice 5 of the Aternos roadmap, console.py): server.console for a server's
admins, owner and managers; admins and owners any command, managers console_allowlist.txt's;
one line, checked, rate limited, audited, left for the host as a control request (action
command) whose answer (state, message, output) the log page shows; players and viewers never."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from typing import Any

import pytest
from conftest import INSTANCES, NOW, SECRET, Portal, family, handle, make_config, maintainer, text

from minecraft_portal import app as portal
from minecraft_portal import console, control, policy
from minecraft_portal.imports import stamp
from minecraft_portal.security import make_token

REQUEST_ID = "20261214T095800Z-0123abcd"


@pytest.fixture(name="logged")
def fixture_logged(site: Portal) -> Portal:
    for server in INSTANCES:
        (site.root / "server-logs" / server).mkdir(parents=True)
    site.view = portal.create_app(make_config(site.root, "view", server_logs_dir=site.root / "server-logs"))
    running(site)
    return site


def running(site: Portal, state: str = "online", requests: dict[str, Any] | None = None) -> None:
    servers: dict[str, Any] = {}
    for server, instance in INSTANCES.items():
        entry: dict[str, Any] = {"state": state, "players": list[str](), "updated": stamp(NOW)}
        servers[server] = {"instance": instance, "server": entry, "requests": requests or {}}
    (site.root / "control-status" / "status.json").write_text(json.dumps({"servers": servers}))


def manager() -> dict[str, str]:
    return family("milo")


def send(site: Portal, command: str, headers: dict[str, str] | None = None, server: str = "main") -> str:
    answer = site.post("/server/console", headers or maintainer(), server=server, command=command)
    assert answer.status == 303
    # Back at the console card, its answer and the form in view.
    location = answer.headers["Location"]
    assert location.endswith("#h-console"), location
    return location.removesuffix("#h-console")


def written(site: Portal) -> list[dict[str, Any]]:
    folder = site.root / "control"
    return [json.loads(path.read_text()) for path in sorted(folder.glob("*.json"))]


# Who may send what.


def test_an_admin_sends_any_command_and_it_is_audited(logged: Portal, capfd: pytest.CaptureFixture[str]) -> None:
    location = send(logged, "/op Steve")
    assert location.startswith("/s/main/log?m=command_asked&c=")
    (request,) = written(logged)
    assert request["action"] == "command" and request["command"] == "op Steve" and request["role"] in console.FULL_ROLES
    assert request["by"] == "oscar" and request["server"] == "main" and request["instance"] == INSTANCES["main"]
    assert f"console: oscar ({request['role']}) on main: sent: 'op Steve'" in capfd.readouterr().err


def test_a_manager_sends_the_listed_commands_alone(logged: Portal) -> None:
    assert "command_asked" in send(logged, "say hello there", manager(), "creative")
    assert "command_asked" in send(logged, "minecraft:time set day", manager(), "creative")
    assert send(logged, "op Alex", manager(), "creative").endswith("?m=console_not_allowed")
    assert send(logged, "stop", manager(), "creative").endswith("?m=console_not_allowed")
    assert sorted(item["command"] for item in written(logged)) == ["minecraft:time set day", "say hello there"]
    assert {item["role"] for item in written(logged)} == {"manager"}


def test_players_viewers_and_another_servers_manager_send_nothing(logged: Portal) -> None:
    assert logged.post("/server/console", family("alice"), command="say hi").status == 403
    assert logged.post("/server/console", manager(), command="say hi").status == 403
    assert (
        logged.post("/server/console", {"remote-user": "eve", "remote-groups": "guests"}, command="list").status == 403
    )
    assert not written(logged)
    assert policy.SERVER_PERMISSIONS["server.console"] == policy.MANAGER


@pytest.mark.parametrize(
    ("command", "key"),
    [
        ("", "console_empty"),
        ("   /  ", "console_empty"),
        ("say " + "x" * 300, "console_long"),
        ("say hi\nstop", "console_bad"),
        ("say hi\rop Eve", "console_bad"),
        ("say \x1b[31m", "console_bad"),
        ("say a op Eve", "console_bad"),
        ("?? what", "console_bad"),
        ("say hi\n", "console_bad"),
        ("\tsay hi", "console_bad"),
        ("op\u00a0Eve", "console_bad"),
    ],
)
def test_a_command_not_as_described_is_refused(logged: Portal, command: str, key: str) -> None:
    assert send(logged, command).endswith(f"?m={key}")
    assert not written(logged)


def test_a_command_needs_the_server_running(logged: Portal) -> None:
    running(logged, "sleeping")
    assert send(logged, "list").endswith("?m=console_not_running")
    assert not written(logged)


def test_commands_are_rate_limited_per_person_and_server(logged: Portal) -> None:
    for number in range(console.PER_MINUTE):
        assert "command_asked" in send(logged, f"say {number}")
        # The host takes each one: the waiting cap (control.WAITING_MAX) is not what stops them.
        states = {item["id"]: {"action": "command", "state": "done"} for item in written(logged)}
        running(logged, requests=states)
    assert send(logged, "say one more").endswith("?m=console_rate")
    assert "command_asked" in send(logged, "say from milo", manager(), "creative")


def test_the_hourly_limit_counts_older_commands() -> None:
    requests = [
        {"id": control.new_id(NOW - 120 - number), "action": "command", "by": "oscar", "server": "main"}
        for number in range(console.PER_HOUR)
    ]
    with pytest.raises(control.ControlRefused):
        console.check_rate(requests, "oscar", "main", NOW)
    console.check_rate(requests, "oscar", "creative", NOW)
    console.check_rate(requests, "milo", "main", NOW)


def test_the_allowlist_is_the_owners_and_well_formed() -> None:
    names = console.manager_commands()
    assert {"say", "tell", "msg", "list", "kick", "tp", "gamemode", "time", "weather"} <= names
    assert {"difficulty", "gamerule", "give", "effect", "save-all"} <= names
    assert not {"op", "deop", "stop", "whitelist", "ban", "ban-ip", "pardon"} & names
    assert all(console.NAME.fullmatch(name) for name in names)


# The log page's console.


def test_the_console_shows_for_admins_with_any_command(logged: Portal) -> None:
    page = text(logged.get("/s/main/log", maintainer()))
    assert '<form method="post" action="/server/console"' in page and "Send any command" in page
    assert "As a manager you may send" not in page
    assert 'data-live="/s/main/console"' in page


def test_the_console_lists_a_managers_commands(logged: Portal) -> None:
    page = text(logged.get("/s/creative/log", manager()))
    assert "As a manager you may send: difficulty, effect" in page


def test_the_console_answers_show(logged: Portal) -> None:
    requests = {
        REQUEST_ID: {
            "action": "command",
            "by": "oscar",
            "created": stamp(NOW - 120),
            "state": "done",
            "message": "done",
            "command": "list",
            "output": ["There are 1 of a max of 20 players online: Alex_1", "from 203.0.113.7"],
        },
        "20261214T095700Z-0123abce": {"action": "command", "state": "failed", "message": "timeout", "command": "a\nb"},
        "20261214T095600Z-0123abcf": {"action": "stop", "state": "done"},
    }
    running(logged, requests=requests)
    part = logged.get("/s/main/console", maintainer())
    assert part.status == 200 and part.headers["X-Portal-Fragment"] == "live"
    body = text(part)
    assert '<code class="command">/list</code>' in body and "Alex_1" in body and "from &lt;ip&gt;" in body
    assert '<code class="command">/?</code>' in body and "did not answer in time" in body
    assert body.count('<li><span class="what">') == 2


def test_a_command_just_sent_shows_as_sent(logged: Portal) -> None:
    location = send(logged, "list")
    request_id = location.split("&c=")[1]
    page = text(logged.get(location, maintainer()))
    assert "Sent to the server&#39;s console" in page and "Sent: waiting for the server to take it." in page
    assert f'data-live="/s/main/console?c={request_id}"' in page


def test_the_console_s_answer_shows_in_its_card_below_the_log(logged: Portal) -> None:
    page = text(logged.get(send(logged, "list"), maintainer()))
    assert page.index('id="h-log"') < page.index('id="h-console"') < page.index("Sent to the server&#39;s console")
    assert 'class="card msg"' not in page and "The server&#39;s output" in page
    refused = text(logged.get(send(logged, "op\xa0Eve"), maintainer()))
    assert 'class="card msg"' not in refused and refused.index('id="h-console"') < refused.index('role="status"')


def test_no_console_for_a_player_or_without_the_permission(logged: Portal) -> None:
    assert logged.get("/s/main/console", family("alice")).status == 403
    assert logged.get("/s/creative/console", manager()).status == 200


def test_a_form_of_another_site_or_without_its_token_is_refused(logged: Portal) -> None:
    body = f"server=main&instance={INSTANCES['main']}&command=list&token=" + make_token(SECRET, "server", "oscar", NOW)
    answer = handle(
        logged.control,
        "POST",
        "/server/console",
        maintainer() | {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin"},
        body.encode(),
    )
    assert answer.status == 303 and answer.headers["Location"].endswith("?m=token")
    assert not written(logged)


def test_a_refusal_is_audited_too(logged: Portal, capfd: pytest.CaptureFixture[str]) -> None:
    send(logged, "op Alex", manager(), "creative")
    assert "console: milo (manager) on creative: refused console_not_allowed: 'op Alex'" in capfd.readouterr().err
    running(logged, "stopped")
    send(logged, "list")
    assert "refused console_not_running: 'list'" in capfd.readouterr().err


@pytest.mark.parametrize(
    ("command", "allowed"),
    [
        ("give Alex diamond 3", True),
        ("give @a minecraft:bread 16", True),
        ("give Alex command_block", False),
        ("give Alex minecraft:Repeating_Command_Block", False),
        ("give Alex debug_stick", False),
        ("give Alex diamond_sword[enchantments={levels:{sharpness:255}}]", False),
        ("give Alex stone{display:{}}", False),
        ("minecraft:give Alex jigsaw", False),
        ("tp @a[distance=..5] 0 64 0", True),
    ],
)
def test_a_manager_gives_plain_items_alone(command: str, allowed: bool) -> None:
    if allowed:
        assert console.checked(command, "manager") == command
    else:
        with pytest.raises(control.ControlRefused, match="console_not_allowed"):
            console.checked(command, "manager")
    assert console.checked(command, "owner") == command


def test_the_command_and_its_answer_are_escaped(logged: Portal) -> None:
    requests = {
        REQUEST_ID: {
            "action": "command",
            "state": "done",
            "command": "say <b>hi</b>",
            "output": ["<script>alert(1)</script>"],
        }
    }
    running(logged, requests=requests)
    body = text(logged.get("/s/main/console", maintainer()))
    assert "<b>hi" not in body and "/say &lt;b&gt;hi&lt;/b&gt;" in body
    assert "<script>" not in body and "&lt;script&gt;" in body


def test_an_owner_sends_any_command_but_not_on_a_host_managed_server() -> None:
    assert console.checked("op Alex", "owner") == "op Alex"
    host_managed = {role for role in policy.ROLES if role in ("owner", "manager")}
    assert host_managed <= policy.MANAGING_ROLES
