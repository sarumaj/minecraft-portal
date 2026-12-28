"""The live console (server.console: a server's admins, owner and managers): a command a person
types, checked here and again by the host, which runs it through RCON and reports its output in
the control status (control.Request.output).

- **Who may send what** (the owner's decision, 2026-12-27): admins and owners any command, also
  those the panel has its own forms for (the panel reads the server's state back); managers the
  commands of console_allowlist.txt beside rbac_policy.csv. A host-managed server has no owner or
  manager in the portal: admins alone.
- **The command:** one line of at most COMMAND_MAX characters, no control characters, a leading
  slash dropped; its first word (minecraft: dropped) is its name, NAME's.
- **Rate:** at most PER_MINUTE commands a minute and PER_HOUR an hour per person and server (the
  control folder's requests, which carry who asked and when), besides control.WAITING_MAX.
- **Audit:** every command sent is a request file (who, server, instance, command, role, time),
  logged on the portal's stderr too, and the host keeps its own journal line with the result.
"""

from __future__ import annotations

import functools
import re
from pathlib import Path
from typing import Any

from .control import COMMAND_MAX, UNSAFE, ControlRefused, request_time

ALLOWLIST = Path(__file__).parent / "console_allowlist.txt"
NAME = re.compile(r"^[a-z0-9_.-]{1,32}$")
PER_MINUTE = 10
PER_HOUR = 100
# The roles that may send any command.
FULL_ROLES = frozenset({"admin", "owner"})


@functools.cache
def manager_commands() -> frozenset[str]:
    """The commands a manager may send: console_allowlist.txt's names (comments and blank lines
    left out; a line not a NAME is an error of the package, caught by its test)."""
    names: set[str] = set()
    for line in ALLOWLIST.read_text(encoding="utf-8").splitlines():
        word = line.split("#", 1)[0].strip()
        if word:
            names.add(word)
    return frozenset(names)


def name_of(command: str) -> str:
    """A command's name: its first word in lower case, minecraft: dropped."""
    word = command.split(" ", 1)[0].lower()
    return word.removeprefix("minecraft:")


def checked(text: str, role: str) -> str:
    """The command to send for a person of the role, else ControlRefused with its message key:
    console_empty, console_long, console_bad (control characters, no command name),
    console_not_allowed (a manager's command not on the list)."""
    command = text.strip()
    command = command.removeprefix("/").strip()
    if not command:
        raise ControlRefused("console_empty")
    if len(command) > COMMAND_MAX:
        raise ControlRefused("console_long")
    if UNSAFE.search(command) or not NAME.fullmatch(name_of(command)):
        raise ControlRefused("console_bad")
    if role not in FULL_ROLES and name_of(command) not in manager_commands():
        raise ControlRefused("console_not_allowed")
    return command


def check_rate(requests: list[dict[str, Any]], user: str, server: str, now: float) -> None:
    """ControlRefused("console_rate") when the person sent PER_MINUTE commands to the server in
    the last minute, or PER_HOUR in the last hour (the requests' ids carry their time)."""
    times = [
        request_time(str(item.get("id", "")))
        for item in requests
        if item.get("action") == "command" and item.get("by") == user and item.get("server") == server
    ]
    if sum(1 for made in times if 0 <= now - made < 60) >= PER_MINUTE:
        raise ControlRefused("console_rate")
    if sum(1 for made in times if 0 <= now - made < 3600) >= PER_HOUR:
        raise ControlRefused("console_rate")
