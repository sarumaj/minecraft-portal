"""A server's usage as the host samples it (SERVER_STATS_DIR, read only): CPU, memory and the
game's ticks per second, with a short history for the sparklines.

``<id>/stats.json`` (the host's, at most FILE_MAX):
``{"v": 1, "instance": "<32 hex>", "updated": "<UTC time>", "interval": 10, "cpu_percent": 37.5,
"cpu_cores": 2.0, "mem_bytes": 2147483648, "mem_limit": 4294967296, "tps": 19.9, "mspt": 12.4,
"history": [{"at": "<UTC time>", "cpu_percent": 35.0, "mem_bytes": 2100000000, "tps": 20.0}]}``

Every field is checked alone (a number of its range, else left out); a file of another instance,
or one older than STALE_INTERVALS intervals, counts as none: the page then shows no numbers
rather than old ones.
"""

from __future__ import annotations

import dataclasses
import json
import math
from pathlib import Path
from typing import Any, cast

from .progress import stamp_time, valid_time
from .security import Unreadable, read_capped

STATS = "stats.json"
FILE_MAX = 64 * 1024
HISTORY_MAX = 90
INTERVAL_DEFAULT = 10
# The page refreshes no faster than this; a sample older than this many intervals is stale.
REFRESH_MIN = 10
STALE_INTERVALS = 3
# TPS at least this is smooth, at least LAGGY_TPS a little slow, below it laggy.
SMOOTH_TPS = 19.5
LAGGY_TPS = 15.0
# The sparklines' box (an SVG viewBox of WIDTH x HEIGHT).
WIDTH, HEIGHT = 100, 24


@dataclasses.dataclass(frozen=True)
class Sample:
    """One sample of the history: when, and what was known then (None: not known)."""

    at: str
    cpu_percent: float | None = None
    mem_bytes: int | None = None
    tps: float | None = None


@dataclasses.dataclass(frozen=True)
class Usage:  # pylint: disable=too-many-instance-attributes  # the contract's fields, one each
    """A server's usage now (None: not known), its sampling interval and history, oldest first."""

    updated: str
    interval: int = INTERVAL_DEFAULT
    cpu_percent: float | None = None
    cpu_cores: float | None = None
    mem_bytes: int | None = None
    mem_limit: int | None = None
    tps: float | None = None
    mspt: float | None = None
    history: tuple[Sample, ...] = ()

    @property
    def refresh(self) -> int:
        """How often the page asks again, in seconds."""
        return max(REFRESH_MIN, self.interval)

    @property
    def mem_percent(self) -> int | None:
        """Memory used of the limit in percent (0 to 100), None without both."""
        if self.mem_bytes is None or not self.mem_limit:
            return None
        return min(100, round(100 * self.mem_bytes / self.mem_limit))

    @property
    def cpu_share(self) -> int | None:
        """CPU used of what the server may use in percent (0 to 100): of its cores when known,
        else of one core."""
        if self.cpu_percent is None:
            return None
        return min(100, round(self.cpu_percent / (self.cpu_cores or 1)))

    @property
    def tps_class(self) -> str:
        """How smooth the game runs: smooth, slow, laggy, "" not known."""
        if self.tps is None:
            return ""
        return "smooth" if self.tps >= SMOOTH_TPS else "slow" if self.tps >= LAGGY_TPS else "laggy"

    def line(self, field: str, most: float | None = None) -> str:
        """A sparkline's points ("x,y x,y …" in WIDTH x HEIGHT) of a history field, "" for fewer
        than two known values; most: the top of the scale (else the largest value)."""
        values = [(index, getattr(sample, field)) for index, sample in enumerate(self.history)]
        known = [(index, float(value)) for index, value in values if value is not None]
        if len(known) < 2:
            return ""
        top = most if most else max(value for _, value in known) or 1.0
        span = max(len(self.history) - 1, 1)
        return " ".join(
            f"{index * WIDTH / span:.1f},{HEIGHT - min(value, top) * HEIGHT / top:.1f}" for index, value in known
        )


def number(value: Any, least: float, most: float) -> float | None:
    """A finite number within least and most (no bool), else None."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, int) and not least <= value <= most:
        return None
    found = float(value)
    return found if math.isfinite(found) and least <= found <= most else None


def whole(value: Any, least: int, most: int) -> int | None:
    """An int within least and most (no bool), else None."""
    return value if isinstance(value, int) and not isinstance(value, bool) and least <= value <= most else None


def sample_of(value: Any) -> Sample | None:
    """A history entry, None without a valid time."""
    if not isinstance(value, dict):
        return None
    fields = cast(dict[str, Any], value)
    if not valid_time(fields.get("at")):
        return None
    return Sample(
        str(fields["at"]),
        number(fields.get("cpu_percent"), 0, 6400),
        whole(fields.get("mem_bytes"), 0, 1 << 40),
        number(fields.get("tps"), 0, 20),
    )


def read_usage(folder: Path | None, instance: str, now: float) -> Usage | None:
    """The server's usage the host reports, None when there is none that holds now (no folder or
    file, another instance, too old, not as described)."""
    if folder is None:
        return None
    try:
        data = read_capped(folder / STATS, FILE_MAX)
        found: Any = json.loads(data) if data is not None else None
    except Unreadable, ValueError, RecursionError:
        return None
    if not isinstance(found, dict):
        return None
    fields = cast(dict[str, Any], found)
    updated = fields.get("updated")
    if whole(fields.get("v"), 1, 1) is None or fields.get("instance") != instance or not valid_time(updated):
        return None
    interval = whole(fields.get("interval"), 5, 300) or INTERVAL_DEFAULT
    age = now - stamp_time(str(updated))
    if age > STALE_INTERVALS * interval or age < -60:
        return None
    history: Any = fields.get("history")
    samples = [sample_of(item) for item in cast(list[Any], history if isinstance(history, list) else [])]
    return Usage(
        updated=str(updated),
        interval=interval,
        cpu_percent=number(fields.get("cpu_percent"), 0, 6400),
        cpu_cores=number(fields.get("cpu_cores"), 0.1, 64),
        mem_bytes=whole(fields.get("mem_bytes"), 0, 1 << 40),
        mem_limit=whole(fields.get("mem_limit"), 1, 1 << 40),
        tps=number(fields.get("tps"), 0, 20),
        mspt=number(fields.get("mspt"), 0, 60_000),
        history=tuple(sample for sample in samples if sample is not None)[-HISTORY_MAX:],
    )
