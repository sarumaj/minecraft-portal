"""The game rules editor (slice 11 of the Aternos roadmap): the common rules the host reads back
from the server (settings.gamerules, either spelling: keepInventory or keep_inventory), shown on
the options page with their values, and a gamerules control request with those changed (the host
applies them at once while it runs, else at its next start)."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from typing import Any

import pytest
from conftest import INSTANCES, NOW, Portal, family, maintainer, text

from minecraft_portal import gamerules, texts
from minecraft_portal.imports import stamp

RULES = {"keepInventory": "false", "doDaylightCycle": "true", "randomTickSpeed": "3", "commandBlockOutput": "true"}


def status(site: Portal, rules: Any = None) -> None:
    settings: dict[str, Any] = {"values": {}}
    if rules is not None:
        settings |= {"gamerules": rules, "gamerules_read": stamp(NOW)}
    entry: dict[str, Any] = {"state": "online", "players": [], "updated": stamp(NOW)}
    content: dict[str, Any] = {
        "servers": {"main": {"instance": INSTANCES["main"], "server": entry, "settings": settings}}
    }
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))


def written(site: Portal) -> list[dict[str, Any]]:
    return [json.loads(path.read_text()) for path in sorted((site.root / "control").glob("*.json"))]


def send(site: Portal, headers: dict[str, str] | None = None, **form: Any) -> str:
    answer = site.post("/server/settings?page=options", headers or maintainer(), kind="gamerules", **form)
    assert answer.status == 303
    return answer.headers["Location"].split("&c=")[0]


def test_every_rule_has_its_text() -> None:
    assert all(f"rule_{name}" in texts.TEXTS for name in gamerules.GAMERULES)


def test_the_rules_the_host_read_are_shown_those_not_offered_left_out(site: Portal) -> None:
    status(site, RULES)
    shown = text(site.get("/s/main/options", maintainer()))
    assert "Keep inventory after death" in shown and 'name="rule_randomTickSpeed" value="3"' in shown
    assert "commandBlockOutput" not in shown


def test_without_the_hosts_rules_there_is_no_editor(site: Portal) -> None:
    status(site)
    assert 'name="kind" value="gamerules"' not in text(site.get("/s/main/options", maintainer()))
    assert send(site, rule_keepInventory="true") == "/s/main/options?m=gamerules_unknown"
    assert not written(site)


def test_only_the_rules_changed_are_sent(site: Portal) -> None:
    status(site, RULES)
    answer = send(site, rule_keepInventory="true", shown_rule_keepInventory="false",
                  rule_doDaylightCycle="true", shown_rule_doDaylightCycle="true",
                  rule_randomTickSpeed="10", shown_rule_randomTickSpeed="3")  # fmt: skip
    assert answer == "/s/main/options?m=gamerules_asked"
    [request] = written(site)
    assert request["action"] == "gamerules" and request["gamerules"] == {
        "keepInventory": "true",
        "randomTickSpeed": "10",
    }


def test_snake_case_names_are_the_servers_own(site: Portal) -> None:
    status(site, {"keep_inventory": "false", "players_sleeping_percentage": "100"})
    shown = text(site.get("/s/main/options", maintainer()))
    assert "Keep inventory after death" in shown and "<code>keep_inventory</code>" in shown
    send(site, rule_keep_inventory="true", shown_rule_keep_inventory="false")
    assert written(site)[0]["gamerules"] == {"keep_inventory": "true"}


@pytest.mark.parametrize(
    "form",
    [
        {"rule_keepInventory": "yes", "shown_rule_keepInventory": "false"},
        {"rule_randomTickSpeed": "101", "shown_rule_randomTickSpeed": "3"},
        {"rule_randomTickSpeed": "-1", "shown_rule_randomTickSpeed": "3"},
        {"rule_randomTickSpeed": "3; op x", "shown_rule_randomTickSpeed": "3"},
    ],
)
def test_a_value_none_of_the_rules_is_refused(site: Portal, form: dict[str, Any]) -> None:
    status(site, RULES)
    assert send(site, **form) == "/s/main/options?m=settings_invalid"
    assert not written(site)


def test_a_rule_not_reported_or_not_offered_is_not_sent(site: Portal) -> None:
    status(site, RULES)
    assert send(site, rule_commandBlockOutput="false", rule_mobGriefing="false") == "/s/main/options?m=settings_none"
    assert not written(site)


def test_a_broken_report_is_read_rule_by_rule(site: Portal) -> None:
    status(site, {"keepInventory": "maybe", "randomTickSpeed": "-5", "<b>": "true", "fallDamage": True})
    assert gamerules.read_gamerules({"keepInventory": "maybe", "fallDamage": "false"}) == {"fallDamage": "false"}
    shown = text(site.get("/s/main/options", maintainer()))
    assert 'name="kind" value="gamerules"' not in shown and "none of the game rules" in shown


def test_a_family_member_may_not_change_rules(site: Portal) -> None:
    status(site, RULES)
    answer = site.post("/server/settings?page=options", family(), kind="gamerules", rule_keepInventory="true")
    assert answer.status == 403
    assert not written(site)


def test_every_rule_at_once_fits_the_form(site: Portal) -> None:
    every = {name: "false" if span is None else str(span[0]) for name, span in gamerules.GAMERULES.items()}
    status(site, every)
    form: dict[str, Any] = {
        f"rule_{name}": "true" if value == "false" else str(int(value) + 1) for name, value in every.items()
    }
    form |= {f"shown_rule_{name}": value for name, value in every.items()}
    assert send(site, **form) == "/s/main/options?m=gamerules_asked"
    assert written(site)[0]["gamerules"].keys() == every.keys()


def test_the_rules_renamed_in_1_21_11_are_offered_by_their_new_names(site: Portal) -> None:
    status(site, {"advance_time": "true", "spawn_mobs": "true", "raids": "false"})
    shown = text(site.get("/s/main/options", maintainer()))
    assert "Day and night pass" in shown and "Mobs spawn" in shown and "Raids happen" in shown
    send(site, rule_raids="true", shown_rule_raids="false")
    assert written(site)[0]["gamerules"] == {"raids": "true"}


# What Minecraft 1.21.11 calls each rule of the list (minecraft.wiki, Java Edition 25w44a, "Game
# rules": the rename list; the rest only changed to snake_case). doFireTick was removed.
NAMES_1_21_11 = {
    "keepInventory": "keep_inventory",
    "doDaylightCycle": "advance_time",
    "doWeatherCycle": "advance_weather",
    "doMobSpawning": "spawn_mobs",
    "mobGriefing": "mob_griefing",
    "doInsomnia": "spawn_phantoms",
    "doImmediateRespawn": "immediate_respawn",
    "naturalRegeneration": "natural_health_regeneration",
    "showDeathMessages": "show_death_messages",
    "announceAdvancements": "show_advancement_messages",
    "doPatrolSpawning": "spawn_patrols",
    "doTraderSpawning": "spawn_wandering_traders",
    "doEntityDrops": "entity_drops",
    "doTileDrops": "block_drops",
    "fallDamage": "fall_damage",
    "fireDamage": "fire_damage",
    "drowningDamage": "drowning_damage",
    "freezeDamage": "freeze_damage",
    "forgiveDeadPlayers": "forgive_dead_players",
    "universalAnger": "universal_anger",
    "doVinesSpread": "spread_vines",
    "playersSleepingPercentage": "players_sleeping_percentage",
    "randomTickSpeed": "random_tick_speed",
    "spawnRadius": "respawn_radius",
    "raids": "raids",
}


@pytest.mark.parametrize(("old", "new"), NAMES_1_21_11.items())
def test_every_rule_is_known_by_its_1_21_11_name(old: str, new: str) -> None:
    assert gamerules.gamerule_spec(new) == gamerules.gamerule_spec(old) == (True, gamerules.GAMERULES[old])


def test_a_1_21_11_server_has_an_editor_for_every_rule_of_the_list_but_fire_spread(site: Portal) -> None:
    status(site, {new: "true" if gamerules.GAMERULES[old] is None else "3" for old, new in NAMES_1_21_11.items()})
    shown = text(site.get("/s/main/options", maintainer()))
    assert all(f'name="rule_{new}"' in shown for new in NAMES_1_21_11.values())
    assert set(gamerules.GAMERULES) - set(NAMES_1_21_11) == {"doFireTick", "disableRaids"}


def test_a_value_set_elsewhere_beyond_the_range_is_shown_and_can_be_brought_back(site: Portal) -> None:
    status(site, {"randomTickSpeed": "200"})
    assert 'name="rule_randomTickSpeed" value="200"' in text(site.get("/s/main/options", maintainer()))
    assert send(site, rule_randomTickSpeed="3", shown_rule_randomTickSpeed="200") == "/s/main/options?m=gamerules_asked"


def test_digits_of_other_scripts_and_odd_names_are_refused(site: Portal) -> None:
    status(site, RULES | {"keepInventory;op x": "true", "fall\nDamage": "true"})
    assert (
        send(site, rule_randomTickSpeed="\u0663", shown_rule_randomTickSpeed="3")
        == "/s/main/options?m=settings_invalid"
    )
    assert "op x" not in text(site.get("/s/main/options", maintainer()))
    assert not written(site)


def test_a_manager_changes_rules_and_a_stale_form_keeps_anothers_change(site: Portal) -> None:
    status(site, {"keepInventory": "true", "mobGriefing": "true"})
    # The form showed keepInventory false (since changed by someone else) and changes mobGriefing alone.
    send(site, maintainer(), rule_keepInventory="false", shown_rule_keepInventory="false",
         rule_mobGriefing="false", shown_rule_mobGriefing="true")  # fmt: skip
    assert written(site)[0]["gamerules"] == {"mobGriefing": "false"}
