"""The progress of a long operation as the host reports it: an optional "progress" object in its
status files (an import's entry in import-status, a server's "server" entry in control-status, a
lifecycle request's entry in servers-status):

    {"stage": "<key>", "percent": 0-100 | null, "started_at": "<UTC time>", "message": "<key>"}

Only fixed texts are shown: a stage the pages know by its key (STAGES), another one as a generic
"working" text, a message key of MESSAGES or none. A host that reports no progress (one before
it) leaves the pages as they were.
"""

from __future__ import annotations

import dataclasses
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
TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


@dataclasses.dataclass(frozen=True)
class Progress:
    """An operation's progress: its stage (a key of STAGES, else "" for a generic text), how far
    in percent (None: not known, an indeterminate bar), when it began ("" not known) and a
    detail's key ("" none)."""

    stage: str = ""
    percent: int | None = None
    started_at: str = ""
    message: str = ""


def read_progress(value: Any) -> Progress | None:
    """The progress object of a status entry, every field checked; None when there is none (or it
    is no object, or names no stage)."""
    if not isinstance(value, dict):
        return None
    fields = cast(dict[str, Any], value)
    stage, percent = fields.get("stage"), fields.get("percent")
    if not (isinstance(stage, str) and KEY.fullmatch(stage)):
        return None
    started, message = fields.get("started_at"), fields.get("message")
    return Progress(
        stage=stage if stage in STAGES else "",
        percent=percent if isinstance(percent, int) and not isinstance(percent, bool) and 0 <= percent <= 100 else None,
        started_at=started if isinstance(started, str) and TIME.fullmatch(started) else "",
        message=message if isinstance(message, str) and message in MESSAGES else "",
    )
