"""The game rules a server's managers may change on the options page: the list (GAMERULES), how
a rule as the server names it is matched (either spelling, the rules Minecraft 1.21.11 renamed),
and the host's report of them read rule by rule. control.py makes the request."""

from __future__ import annotations

import dataclasses
import re
from typing import Any, cast

BOOLEAN = ("true", "false")


class RuleRefused(ValueError):
    """A game rules form turned down; the message is a message key (ui.MESSAGES)."""


# The game rules a manager may change (gamerule_spec), by their names before Minecraft 1.21.11
# (camelCase); a server that names them in snake_case (keep_inventory) is matched by snake_of.
# Each is a switch (BOOL) or a whole number from least to most. Others (command feedback, chain
# lengths, debug rules) are left to the console.
BOOL = None
GAMERULES: dict[str, tuple[int, int] | None] = {
    "keepInventory": BOOL,
    "doDaylightCycle": BOOL,
    "doWeatherCycle": BOOL,
    "doMobSpawning": BOOL,
    "mobGriefing": BOOL,
    "doFireTick": BOOL,
    "doInsomnia": BOOL,
    "doImmediateRespawn": BOOL,
    "naturalRegeneration": BOOL,
    "showDeathMessages": BOOL,
    "announceAdvancements": BOOL,
    "doPatrolSpawning": BOOL,
    "doTraderSpawning": BOOL,
    "disableRaids": BOOL,
    "doEntityDrops": BOOL,
    "doTileDrops": BOOL,
    "fallDamage": BOOL,
    "fireDamage": BOOL,
    "drowningDamage": BOOL,
    "freezeDamage": BOOL,
    "forgiveDeadPlayers": BOOL,
    "universalAnger": BOOL,
    "doVinesSpread": BOOL,
    "playersSleepingPercentage": (0, 100),
    "randomTickSpeed": (0, 100),
    "spawnRadius": (0, 32),
    # Minecraft 1.21.11's raids (on: raids happen), in place of disableRaids (its opposite).
    "raids": BOOL,
}
# The rules Minecraft 1.21.11 (snapshot 25w44a) renamed beyond the spelling, to the names here.
# disableRaids became its opposite, raids (its own entry above). doFireTick has no successor here:
# 1.21.11 replaced it with fire_spread_radius_around_player (a radius, -1 for unlimited), left to
# the console.
RENAMED = {
    "advance_time": "doDaylightCycle",
    "advance_weather": "doWeatherCycle",
    "spawn_mobs": "doMobSpawning",
    "spawn_phantoms": "doInsomnia",
    "immediate_respawn": "doImmediateRespawn",
    "natural_health_regeneration": "naturalRegeneration",
    "show_advancement_messages": "announceAdvancements",
    "spawn_patrols": "doPatrolSpawning",
    "spawn_wandering_traders": "doTraderSpawning",
    "entity_drops": "doEntityDrops",
    "block_drops": "doTileDrops",
    "spread_vines": "doVinesSpread",
    "respawn_radius": "spawnRadius",
}
GAMERULES_MAX = 200
GAMERULE_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")


def snake_of(name: str) -> str:
    """A game rule's name in snake_case (keepInventory: keep_inventory)."""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


SNAKE_RULES = {snake_of(name): name for name in GAMERULES} | RENAMED


def gamerule_spec(name: str) -> tuple[bool, tuple[int, int] | None]:
    """Whether a rule as the server names it is one of GAMERULES (either spelling), and its range
    (None: a switch)."""
    known = name if name in GAMERULES else SNAKE_RULES.get(name, "")
    return (bool(known), GAMERULES.get(known)) if known else (False, None)


def gamerule_value(name: str, value: Any, read: bool = False) -> str:
    """A rule's value if it is one of its own ("true"/"false" or a whole number in its range;
    read: any whole number of up to 9 digits, as the server may have one set elsewhere), else ""."""
    known, span = gamerule_spec(name)
    if not known or not isinstance(value, str):
        return ""
    if span is None:
        return value if value in BOOLEAN else ""
    if not re.fullmatch(r"[0-9]{1,9}", value):
        return ""
    return value if read or span[0] <= int(value) <= span[1] else ""


def read_gamerules(value: Any) -> dict[str, str] | None:
    """The game rules the host read from the server (the rules of GAMERULES alone, by the
    server's own names, each with one of its values; others left out), None without the part."""
    if not isinstance(value, dict):
        return None
    found: dict[str, str] = {}
    for name, item in list(cast(dict[Any, Any], value).items())[:GAMERULES_MAX]:
        if isinstance(name, str) and GAMERULE_NAME.fullmatch(name) and gamerule_value(name, item, read=True):
            found[name] = str(item)
    return found


def gamerules_request(form: dict[str, str], reported: dict[str, str] | None) -> dict[str, str]:
    """The game rules the form changed (rule_<name> other than shown_rule_<name>), of those the
    host reported: ControlRefused("gamerules_unknown") without its report, ("settings_invalid")
    for a value that is none of the rule's, ("settings_none") for nothing changed."""
    if reported is None:
        raise RuleRefused("gamerules_unknown")
    chosen: dict[str, str] = {}
    for name in reported:
        value = form.get(f"rule_{name}", "").strip()
        if not value or value == form.get(f"shown_rule_{name}", "").strip():
            continue
        if not gamerule_value(name, value):
            raise RuleRefused("settings_invalid")
        chosen[name] = value
    if not chosen:
        raise RuleRefused("settings_none")
    return chosen


@dataclasses.dataclass(frozen=True)
class Rule:
    """A game rule as the options page shows it: the server's name for it, its name here
    (GAMERULES', for its text), its range (None: a switch) and its value."""

    name: str
    known: str
    span: tuple[int, int] | None
    value: str


def rules_of(reported: dict[str, str] | None) -> list[Rule]:
    """The game rules the host reported, in GAMERULES' order (switches first)."""
    found: list[Rule] = []
    for name, value in (reported or {}).items():
        known = name if name in GAMERULES else SNAKE_RULES[name]
        found.append(Rule(name, known, GAMERULES[known], value))
    order = list(GAMERULES)
    return sorted(found, key=lambda rule: (rule.span is not None, order.index(rule.known)))
