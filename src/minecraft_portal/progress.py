"""The progress of a long operation as the host reports it: an optional "progress" object in its
status files (an import's entry in import-status, a server's "server" entry in control-status, a
lifecycle request's entry in servers-status):

    {"stage": "<key>", "percent": 0-100 | null, "started_at": "<UTC time>", "message": "<key>",
     "step": 1, "steps": 6, "done": 12, "total": 40, "unit": "<key>", "eta": <seconds>,
     "updated": "<UTC time>", "step_max": <seconds>, "ends_at": "<UTC time>"}

Every field but the stage is optional: the step among the operation's steps (step of steps), the
units of the step done of their total (done of total unit, also its percent when the host gives
none) and the host's estimate of the seconds left (eta: from its earlier runs or the steps' sizes).
updated is when the host last wrote it (at least every minute while it works): when it is older
than the step's longest expected time (step_max, else STALE_SECONDS) the pages say there has been
no news since then instead of a bar that moves for ever. ends_at: when a step ends by itself (the
players' countdown before a stop or restart), shown as the seconds left.

An operation that ended keeps its outcome beside it ("result", read_result): its kind, done or
failed, the stage it failed in, the reason's key, a finer cause (detail) with the mod it names,
the pack it went back to and when it ended.
Only fixed texts are shown: a stage the pages know by its key (STAGES), another one as a generic
"working" text, a message key of MESSAGES or none, a unit of UNITS (else the units are not shown).
A host that reports no progress (one before it), or only some of the fields, leaves the pages as
they were but for what it reports.
"""

from __future__ import annotations

import dataclasses
import datetime
import re
from typing import Any, cast

# A stage's key as the host may write it, and those the pages have a text for (stage_<key>), in
# the order each operation goes through them (README.md, File contracts).
KEY = re.compile(r"^[a-z][a-z_]{0,31}$")
STAGES = frozenset(
    {
        # A world import.
        "check",
        "unpack",
        "backup",
        "place",
        "start",
        # A start, a wake-up, a restart, a modpack switch.
        "stopping",
        "pack",
        "install",
        "mods",
        "container",
        "loading",
        "spawn",
        # A creation, an undeletion, a deletion.
        "prepare",
        "files",
        "network",
        "panel",
        "proxy",
        "jobs",
        "drain",
        "move",
        "remove",
    }
)
# The details a stage may name (progress_message_<key>).
MESSAGES = frozenset({"downloading", "waiting_lock", "slow"})
# What a step's done and total count (progress_unit_<key>).
UNITS = frozenset({"files", "mods", "mb", "chunks"})
# A step, a count and an estimate at most (anything larger is not believed).
STEPS_MAX = 100
COUNT_MAX = 10_000_000
ETA_MAX = 86_400
# No word from the host for this long (or the step's step_max) in a step: no news since then.
STALE_SECONDS = 600
# An operation's outcome (a result): its kinds, states and the reasons the pages have a text for
# (result_reason_<key>; another one: a generic text), and how long a failure is shown.
# crash: the server stopped by itself while it ran (no job of the portal's).
RESULT_KINDS = frozenset({"pack", "start", "restart", "backup", "restore", "mods", "import", "crash"})
RESULT_STATES = frozenset({"done", "failed"})
REASONS = frozenset(
    {
        "version_mismatch",
        "loader_mismatch",
        "download_failed",
        "unhealthy",
        "backup_failed",
        "copy_failed",
        "no_space",
        "stop_failed",
        "timeout",
        "error",
    }
)
# A failed result's finer cause (result_detail_<key>; another one: nothing more said), and the
# mod it names (a Fabric mod id as the server's log has it).
DETAILS = frozenset(
    {
        "oom",
        "java_version",
        "missing_dependency",
        "incompatible_mod",
        # A modpack or vanilla for an older Minecraft than the world last ran (never loaded).
        "downgrade",
        # The maintainers' choice (vanilla's VANILLA.json) is none the host understands.
        "bad_choice",
        # A Minecraft version the proxy (or the host's table) does not support.
        "unsupported_version",
        # The server's port is taken by another program.
        "port_in_use",
        # The world's files are damaged (level.dat or a region the server cannot read).
        "world_corrupt",
        # A mod crashed the running server (the crash report names it: mod).
        "mod_crash",
        # The server hung (a tick took too long: Minecraft's watchdog stopped it).
        "watchdog",
    }
)
# The details that name a mod (mod), each with its own text then (result_detail_<key>_mod).
MOD_DETAILS = frozenset({"missing_dependency", "incompatible_mod", "mod_crash"})
MOD_ID = re.compile(r"^[a-z0-9_.-]{1,64}$")
RESULT_SHOWN = 86_400
PACK_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,95}$")
TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


@dataclasses.dataclass(frozen=True)
class Progress:  # pylint: disable=too-many-instance-attributes  # the contract's fields, one each
    """An operation's progress: its stage (a key of STAGES, else "" for a generic text), how far
    in percent (None: not known, an indeterminate bar), when it began ("" not known), a detail's
    key ("" none), the step of steps (None: not known), done of total units of unit ("" none) and
    the seconds left (None: not known)."""

    stage: str = ""
    percent: int | None = None
    started_at: str = ""
    message: str = ""
    step: int | None = None
    steps: int | None = None
    done: int | None = None
    total: int | None = None
    unit: str = ""
    eta: int | None = None
    updated: str = ""
    step_max: int | None = None
    # When the step ends by itself (a stop's or restart's countdown for the players: drain).
    ends_at: str = ""

    def stale_since(self, now: float) -> float | None:
        """When the host last wrote it, if that is longer ago than the step may take (step_max,
        else STALE_SECONDS); None while it is fresh or its time is not known."""
        if not self.updated:
            return None
        written = stamp_time(self.updated)
        return written if now - written > (self.step_max or STALE_SECONDS) else None


@dataclasses.dataclass(frozen=True)
class Result:  # pylint: disable=too-many-instance-attributes  # the contract's fields, one each
    """How an operation ended (a status entry's "result"): its kind, done or failed, the stage it
    failed in ("" not known), the reason's key ("" none; one the pages do not know: "error"), the
    pack it went back to ("" none) and when it ended; a finer cause (detail, a key of DETAILS, ""
    none or not known) and the mod it names ("" none)."""

    kind: str
    state: str
    stage: str = ""
    reason: str = ""
    rolled_back_to: str = ""
    finished_at: str = ""
    detail: str = ""
    mod: str = ""


def stamp_time(value: str) -> float:
    """A time of TIME's form as seconds (one valid_time accepted)."""
    return datetime.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.UTC).timestamp()


def valid_time(value: Any) -> bool:
    """Whether a value is a time of TIME's form that is a real one (no 31 February)."""
    if not (isinstance(value, str) and TIME.fullmatch(value)):
        return False
    try:
        stamp_time(value)
    except ValueError:
        return False
    return True


def read_result(value: Any) -> Result | None:
    """The result object of a status entry, every field checked; None when there is none or it is
    not one (no kind or state of the contract, no time it ended)."""
    if not isinstance(value, dict):
        return None
    fields = cast(dict[str, Any], value)
    kind, state, finished = fields.get("kind"), fields.get("state"), fields.get("finished_at")
    if not (isinstance(kind, str) and kind in RESULT_KINDS and isinstance(state, str) and state in RESULT_STATES):
        return None
    if not valid_time(finished):
        return None
    stage, reason, back = fields.get("stage"), fields.get("reason"), fields.get("rolled_back_to")
    detail, mod = fields.get("detail"), fields.get("mod")
    return Result(
        kind=str(kind),
        state=str(state),
        stage=stage if isinstance(stage, str) and stage in STAGES else "",
        reason=(reason if reason in REASONS else "error") if isinstance(reason, str) and reason else "",
        rolled_back_to=back if isinstance(back, str) and PACK_NAME.fullmatch(back) else "",
        finished_at=str(finished),
        detail=detail if isinstance(detail, str) and detail in DETAILS else "",
        mod=mod if isinstance(mod, str) and MOD_ID.fullmatch(mod) else "",
    )


def number(value: Any, least: int, most: int) -> int | None:
    """An integer of the contract within least and most, else None (a bool is none)."""
    return value if isinstance(value, int) and not isinstance(value, bool) and least <= value <= most else None


def read_progress(value: Any) -> Progress | None:
    """The progress object of a status entry, every field checked; None when there is none (or it
    is no object, or names no stage)."""
    if not isinstance(value, dict):
        return None
    fields = cast(dict[str, Any], value)
    stage, percent = fields.get("stage"), fields.get("percent")
    if not (isinstance(stage, str) and KEY.fullmatch(stage)):
        return None
    started, message, unit = fields.get("started_at"), fields.get("message"), fields.get("unit")
    updated = fields.get("updated")
    steps = number(fields.get("steps"), 1, STEPS_MAX)
    step = number(fields.get("step"), 1, steps) if steps else None
    total = number(fields.get("total"), 1, COUNT_MAX)
    done = number(fields.get("done"), 0, total) if total else None
    shown = number(percent, 0, 100)
    if shown is None and total and done is not None:
        shown = done * 100 // total
    return Progress(
        stage=stage if stage in STAGES else "",
        percent=shown,
        started_at=str(started) if valid_time(started) else "",
        message=message if isinstance(message, str) and message in MESSAGES else "",
        step=step,
        steps=steps if step else None,
        done=done,
        total=total if done is not None else None,
        unit=unit if isinstance(unit, str) and unit in UNITS and done is not None else "",
        eta=number(fields.get("eta"), 0, ETA_MAX),
        updated=str(updated) if valid_time(updated) else "",
        step_max=number(fields.get("step_max"), 1, ETA_MAX),
        ends_at=str(fields.get("ends_at")) if valid_time(fields.get("ends_at")) else "",
    )


# What the host reports about a server's resource pack file (resourcepacks.py, control-status
# server.resource_pack): its states and the reasons of a refusal (another reason reads as "error").
PACK_STATES = ("checking", "ready", "applied", "refused")
PACK_REASONS = ("bad_request", "not_allowed", "not_cdn", "too_big", "api", "download", "hash", "locked")


@dataclasses.dataclass(frozen=True)
class ResourcePackReport:
    """The host's word on a server's resource pack file (resourcepacks.py; control-status
    server.resource_pack): the file's updated it is about, its state (PACK_STATES), a refusal's
    reason, when it checked and when the server started with it ("" not reported)."""

    updated: str = ""
    state: str = ""
    reason: str = ""
    checked: str = ""
    applied: str = ""


def resource_pack_report(value: Any) -> ResourcePackReport | None:
    """The status's resource_pack part, each field checked; None without one (or without a
    known state)."""
    if not isinstance(value, dict):
        return None
    part = cast(dict[str, Any], value)
    state = part.get("state")
    if state not in PACK_STATES:
        return None
    reason = part.get("reason", "")
    return ResourcePackReport(
        updated=str(part.get("updated")) if valid_time(part.get("updated")) else "",
        state=str(state),
        reason=(str(reason) if reason in PACK_REASONS else "error") if reason else "",
        checked=str(part.get("checked")) if valid_time(part.get("checked")) else "",
        applied=str(part.get("applied")) if valid_time(part.get("applied")) else "",
    )
