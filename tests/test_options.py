"""The options page (slice 7 of the Aternos roadmap, /s/<id>/options): server.properties'
settings beyond the server page's for a server's managers and the maintainers, shown as the
server's own server.properties has them (the host's settings.properties) with what was asked for
that applies at the next start; sent as the settings request the host already takes (only what
was changed), the free texts checked (the message of the day, the resource pack); command blocks
switched on by owners and admins alone."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import html
import json
import re
from typing import Any

import pytest
from conftest import INSTANCES, NOW, Portal, family, maintainer, text

from minecraft_portal import control
from minecraft_portal.imports import stamp

PROPERTIES = {
    "hardcore": "false",
    "force-gamemode": "false",
    "enable-command-block": "false",
    "allow-flight": "false",
    "spawn-protection": "16",
    "allow-nether": "true",
    "spawn-monsters": "true",
    "motd": "§aHello§r there\\n§lsecond",
    "resource-pack": "",
    "resource-pack-sha1": "",
    "require-resource-pack": "false",
    "difficulty": "easy",
}


def status(site: Portal, server: str = "main", **settings: Any) -> None:
    """The host's status of the server (stopped), with its settings part."""
    entry: dict[str, Any] = {"state": "stopped", "players": list[str](), "updated": stamp(NOW)}
    content = {"servers": {server: {"instance": INSTANCES[server], "server": entry, "settings": settings}}}
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))


def written(site: Portal) -> list[dict[str, Any]]:
    return [json.loads(path.read_text()) for path in sorted((site.root / "control").glob("*.json"))]


def manager() -> dict[str, str]:
    return family("milo")


def send(site: Portal, headers: dict[str, str] | None = None, server: str = "main", **form: Any) -> str:
    answer = site.post("/server/settings?page=options", headers or maintainer(), server=server, **form)
    assert answer.status == 303
    return answer.headers["Location"]


# The page.


def test_the_page_shows_what_the_servers_own_properties_say_and_what_applies_next(site: Portal) -> None:
    status(
        site, properties=PROPERTIES, properties_read=stamp(NOW), values={"hardcore": "true", "allow_flight": "false"}
    )
    shown = text(site.get("/s/main/options", maintainer()))
    # The form starts from what was asked for (sent again, it stays); the server's own is named.
    assert '<input type="hidden" name="shown_hardcore" value="true">' in shown
    assert '<input type="hidden" name="shown_spawn_protection" value="16">' in shown
    assert "Changed; applies at the next start (the server has no now)." in shown
    # allow_flight asked as it is: nothing pending.
    assert shown.count("Changed; applies") == 1
    # The version has no spawn-animals or spawn-npcs (1.21.2+): no switch.
    assert 'name="spawn_animals"' not in shown and 'name="spawn_npcs"' not in shown
    assert '<span class="mc-a">Hello</span><span> there</span>' in shown
    assert '<span class="mc-l">second</span>' in shown
    assert "§aHello§r there\n§lsecond</textarea>" in shown


def test_without_the_properties_the_values_asked_for_are_shown_and_every_option(site: Portal) -> None:
    status(site, values={"spawn_protection": "4", "motd": "Hi"})
    shown = text(site.get("/s/main/options", maintainer()))
    assert "server.properties is not known yet" in shown
    assert '<input type="hidden" name="shown_spawn_protection" value="4">' in shown
    assert 'name="spawn_animals"' in shown and "Changed; applies" not in shown


def test_a_value_outside_the_choices_is_shown_as_the_server_has_it(site: Portal) -> None:
    status(site, properties=PROPERTIES | {"spawn-protection": "200"})
    assert '<option value="200" selected>200</option>' in text(site.get("/s/main/options", maintainer()))


def test_the_options_are_for_managers_and_maintainers(site: Portal) -> None:
    status(site, properties=PROPERTIES)
    assert site.get("/s/main/options", family()).status == 403
    assert site.get("/s/creative/options", manager()).status == 200
    assert 'href="/s/main/options"' in text(site.get("/s/main/", maintainer()))
    assert 'href="/s/main/options"' not in text(site.get("/s/main/", family()))


# What is sent.


def test_only_the_changed_options_are_sent_back_to_the_options_page(site: Portal) -> None:
    status(site, properties=PROPERTIES)
    location = send(
        site,
        hardcore="true", shown_hardcore="false", allow_nether="true", shown_allow_nether="true",
        motd="§aHello§r there\r\n§lsecond", shown_motd="§aHello§r there\\n§lsecond",
        resource_pack="https://example.org/pack.zip", shown_resource_pack="",
        resource_pack_sha1="ABCDEF0123456789ABCDEF0123456789ABCDEF01", shown_resource_pack_sha1="",
    )  # fmt: skip
    assert location.startswith("/s/main/options?m=options_asked&c=")
    [request] = written(site)
    assert request["action"] == "settings"
    assert request["settings"] == {
        "hardcore": "true",
        "resource_pack": "https://example.org/pack.zip",
        "resource_pack_sha1": "abcdef0123456789abcdef0123456789abcdef01",
    }


def test_a_new_motd_is_sent_with_its_line_break_and_an_emptied_text_as_none(site: Portal) -> None:
    status(site, properties=PROPERTIES | {"resource-pack": "https://example.org/a.zip"})
    send(
        site,
        motd="§6Our server\r\nwelcome\r\n",
        shown_motd="old",
        resource_pack="",
        shown_resource_pack="https://example.org/a.zip",
    )
    assert written(site)[0]["settings"] == {"motd": "§6Our server\\nwelcome", "resource_pack": ""}


@pytest.mark.parametrize(
    "fields",
    [
        {"spawn_protection": "65"},
        {"hardcore": "maybe"},
        {"motd": "one\ntwo\nthree"},
        {"motd": "x" * 60},
        {"motd": 'say "hi"'},
        {"motd": "costs $5"},
        {"motd": "back\\slash"},
        {"motd": "§zbad code"},
        {"motd": "tab\there"},
        {"resource_pack": "http://example.org/pack.zip"},
        {"resource_pack": "https://example.org/a pack.zip"},
        {"resource_pack": "https://example.org/$(id).zip"},
        {"resource_pack_sha1": "abc"},
    ],
)
def test_options_not_allowed_are_refused(site: Portal, fields: dict[str, Any]) -> None:
    status(site, properties=PROPERTIES)
    assert send(site, **fields) == "/s/main/options?m=settings_invalid"
    assert not written(site)


def test_a_full_motd_line_counts_its_text_without_the_codes(site: Portal) -> None:
    status(site, properties=PROPERTIES)
    send(site, motd="§c§l" + "x" * 59 + "\n" + "y" * 59)
    assert written(site)[0]["settings"]["motd"] == "§c§l" + "x" * 59 + "\\n" + "y" * 59


def test_options_the_deployment_sets_are_not_sent(site: Portal) -> None:
    status(site, properties=PROPERTIES, locked=["motd", "hardcore"])
    assert send(site, motd="new", shown_motd="old", hardcore="true", shown_hardcore="false") == (
        "/s/main/options?m=settings_none"
    )
    assert "disabled" in text(site.get("/s/main/options", maintainer())).split('id="opt-hardcore"')[1][:40]


# Command blocks: switched on by owners and admins alone (owner decision 2026-12-28).


def test_a_manager_cannot_switch_command_blocks_on(site: Portal) -> None:
    status(site, "creative", properties=PROPERTIES)
    location = send(site, manager(), "creative", enable_command_block="true", shown_enable_command_block="false")
    assert location == "/s/creative/options?m=settings_command_blocks"
    assert not written(site)
    shown = text(site.get("/s/creative/options", manager()))
    assert '<option value="true"' not in shown.split('id="opt-enable_command_block"')[1].split("</select>")[0]
    assert "Only the server&#39;s owner and the administrators can switch them on." in shown


def test_a_manager_switches_command_blocks_off(site: Portal) -> None:
    status(site, "creative", properties=PROPERTIES | {"enable-command-block": "true"})
    send(site, manager(), "creative", enable_command_block="false", shown_enable_command_block="true")
    assert written(site)[0]["settings"] == {"enable_command_block": "false"}


def test_the_owner_switches_command_blocks_on(site: Portal) -> None:
    status(site, "creative", properties=PROPERTIES)
    send(site, maintainer(), "creative", enable_command_block="true", shown_enable_command_block="false")
    assert written(site)[0]["settings"] == {"enable_command_block": "true"}


def test_the_server_page_settings_go_back_to_the_server_page(site: Portal) -> None:
    status(site)
    answer = site.post("/server/settings", maintainer(), pvp="false", shown_pvp="true")
    assert answer.headers["Location"].startswith("/s/main/?m=settings_asked&c=")


# The host's report, read as untrusted.


def test_the_properties_are_read_as_untrusted() -> None:
    found = control.read_properties(
        {"motd": "a\x1b[31m", "hardcore": "true", "spawn-protection": 3, "level-seed": "1", "resource-pack": "x" * 513}
    )
    assert found == {"hardcore": "true"}
    assert control.read_properties(["hardcore"]) is None


def test_the_motd_preview_follows_the_codes() -> None:
    assert control.motd_parts("§lA§cB§nC§rD") == [[("mc-l", "A"), ("mc-c", "B"), ("mc-c mc-n", "C"), ("", "D")]]


# Codex review of slice 7.


def form_fields(shown: str) -> dict[str, Any]:
    """The options form's fields as a browser sends them (every enabled control)."""
    form = shown.split('action="/server/settings?page=options"')[1].split("</form>")[0]
    fields = dict(re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)">', form))
    fields |= dict(re.findall(r'<input type="text" id="[^"]+" name="([^"]+)" value="([^"]*)"', form))
    for name, options in re.findall(r'<select id="[^"]+" name="([^"]+)">(.*?)</select>', form, re.S):
        fields[name] = re.findall(r'<option value="([^"]*)"[^>]*selected', options)[0]
    fields["motd"] = html.unescape(re.findall(r'name="motd"[^>]*>\n(.*?)</textarea>', form, re.S)[0])
    return {key: html.unescape(value) for key, value in fields.items()}


def test_the_whole_rendered_form_is_taken_with_one_change(site: Portal) -> None:
    long_motd = "§a" + "é" * 59 + "\\n" + "ü" * 59
    status(site, properties=PROPERTIES | {"motd": long_motd, "resource-pack": "https://example.org/" + "a" * 480})
    fields = form_fields(text(site.get("/s/main/options", maintainer())))
    assert len(fields) > 16
    fields["hardcore"] = "true"
    assert send(site, **fields).startswith("/s/main/options?m=options_asked&c=")
    assert written(site)[0]["settings"] == {"hardcore": "true"}


def test_a_value_the_server_writes_otherwise_is_not_sent_again(site: Portal) -> None:
    status(site, properties=PROPERTIES | {"resource-pack-sha1": "ABCDEF0123456789ABCDEF0123456789ABCDEF01"})
    fields = form_fields(text(site.get("/s/main/options", maintainer())))
    fields["allow_flight"] = "true"
    send(site, **fields)
    assert written(site)[0]["settings"] == {"allow_flight": "true"}


def test_a_manager_takes_back_command_blocks_an_owner_asked_for(site: Portal) -> None:
    status(site, "creative", properties=PROPERTIES, values={"enable_command_block": "true"})
    shown = text(site.get("/s/creative/options", manager()))
    assert '<input type="hidden" name="shown_enable_command_block" value="true">' in shown
    send(site, manager(), "creative", enable_command_block="false", shown_enable_command_block="true")
    assert written(site)[0]["settings"] == {"enable_command_block": "false"}


def test_a_pending_clear_of_a_text_is_shown(site: Portal) -> None:
    status(site, properties=PROPERTIES | {"resource-pack": "https://example.org/a.zip"}, values={"resource_pack": ""})
    # (the resource pack's fields are on its own page)
    assert "the server has https://example.org/a.zip now" in text(site.get("/s/main/resourcepack", maintainer()))


@pytest.mark.parametrize(
    "address", ["https:///pack.zip", "https://?", "https://example.org:invalid/a.zip", "https://u@example.org/a.zip"]
)
def test_a_malformed_resource_pack_address_is_refused(site: Portal, address: str) -> None:
    status(site, properties=PROPERTIES)
    assert send(site, resource_pack=address) == "/s/main/options?m=settings_invalid"


def test_a_motd_of_codes_alone_is_capped(site: Portal) -> None:
    status(site, properties=PROPERTIES)
    assert send(site, motd="§a" * 200) == "/s/main/options?m=settings_invalid"


def test_an_old_token_goes_back_to_the_options_page(site: Portal) -> None:
    status(site, properties=PROPERTIES)
    assert send(site, token="old", hardcore="true") == "/s/main/options?m=token"
