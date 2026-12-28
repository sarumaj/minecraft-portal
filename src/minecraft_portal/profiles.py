"""The people's own Minecraft names, from their profile page: PROFILES_DIR/profiles.json, written
by the view mode alone (under a lock, renamed into place), read by view and control; the
optional lookup of a new name at Mojang's public profile API (MOJANG_CHECK); and who asked for a
mail when a server crashes (PROFILES_DIR/notifications.json, the host's monitor reads it).

A name here only counts where the host's people.json names none for the person (the host's file
wins), and only for what people.json's names do: it lets its person start a server on whose
whitelist it already is. It never puts a name on a whitelist (that is a sign-up's approval), and
no name is held by two people.
"""

from __future__ import annotations

import dataclasses
import http.client
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, cast

from . import __version__, signup
from .security import USER, Unreadable

FILE = "profiles.json"
# Who asked for crash mails, and for which servers: owned (those they own) or managed (also those
# they manage); the address the mails go to (the sign-in's when they asked), and when.
NOTIFY_FILE = "notifications.json"
CRASH_MAILS = ("owned", "managed")
EMAIL = re.compile(r"^[^@\s\x00-\x1f\x7f]{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,24}$")
# A Minecraft name (online mode: Mojang's accounts) and how many a person may give.
NAME = re.compile(r"^[A-Za-z0-9_]{3,16}$")
NAMES_MAX = 5
# Mojang's public profile lookup: 200 with {"id", "name"} for a name that exists, 404 (formerly
# 204) for one that does not; at most CHECK_SECONDS, an answer of at most ANSWER_MAX bytes.
MOJANG_URL = "https://api.mojang.com/users/profiles/minecraft/"
CHECK_SECONDS = 3.0
ANSWER_MAX = 4096
# How long a lookup's answer is kept: a name found a day, one not found ten minutes (it may be
# registered meanwhile); at most CACHE_MAX names (then the oldest answers go first).
FOUND_SECONDS = 86400.0
MISSING_SECONDS = 600.0
CACHE_MAX = 1000


class ProfileRefused(Exception):
    """A profile change turned down; the message is a message key (ui.MESSAGES)."""


class CheckFailed(Exception):
    """Mojang's lookup gave no usable answer (no network, a timeout, a refusal, a rate limit)."""


def read_entries(path: Path) -> list[signup.Json]:
    """The profiles, each checked (a person once, a person's name, at most NAMES_MAX Minecraft
    names, the time it was saved); none while the file is missing. Unreadable for a file that is
    not as it should be."""
    entries = signup.read_list(path)
    seen: set[str] = set()
    for entry in entries:
        found: Any = entry.get("minecraft")
        names = cast(list[Any], found) if isinstance(found, list) else None
        if not (
            signup.matches(USER, entry.get("user"))
            and names is not None
            and len(names) <= NAMES_MAX
            and all(signup.matches(NAME, name) for name in names)
            and signup.matches(signup.STAMP, entry.get("updated"))
            and entry["user"] not in seen
        ):
            raise Unreadable(f"{path} has an entry that is no profile")
        seen.add(str(entry["user"]))
    return entries


def read_profiles(folder: Path | None) -> dict[str, tuple[str, ...]]:
    """Each person's own Minecraft names (none without PROFILES_DIR); Unreadable as read_entries."""
    if folder is None:
        return {}
    return {str(entry["user"]): tuple(entry["minecraft"]) for entry in read_entries(folder / FILE)}


@dataclasses.dataclass(frozen=True)
class Notice:
    """A person's crash mails: for which servers (CRASH_MAILS), to which address, since when."""

    crash_mails: str
    email: str
    updated: str


def read_notice_entries(path: Path) -> list[signup.Json]:
    """The crash mails' entries, each checked (a person once, a choice of CRASH_MAILS, an address,
    the time it was saved); none while the file is missing. Unreadable for a file that is not as
    it should be."""
    entries = signup.read_list(path)
    seen: set[str] = set()
    for entry in entries:
        if not (
            signup.matches(USER, entry.get("user"))
            and entry.get("crash_mails") in CRASH_MAILS
            and signup.matches(EMAIL, entry.get("email"))
            and signup.matches(signup.STAMP, entry.get("updated"))
            and entry["user"] not in seen
        ):
            raise Unreadable(f"{path} has an entry that is no notice")
        seen.add(str(entry["user"]))
    return entries


def read_notices(folder: Path | None) -> dict[str, Notice]:
    """Each person's crash mails (none without PROFILES_DIR or the file); Unreadable as
    read_notice_entries."""
    if folder is None:
        return {}
    return {
        str(entry["user"]): Notice(str(entry["crash_mails"]), str(entry["email"]), str(entry["updated"]))
        for entry in read_notice_entries(folder / NOTIFY_FILE)
    }


def save_notice(folder: Path, user: str, crash_mails: str, email: str, now: float) -> None:
    """The person's crash mails saved (crash_mails one of CRASH_MAILS, to email), or taken back
    (crash_mails ""), under the file's lock; ProfileRefused("profile_full") when the file would
    grow too large. The caller checks the choice and the address."""
    try:
        with signup.Store(folder / NOTIFY_FILE, read_notice_entries).changing() as entries:
            entries[:] = [entry for entry in entries if entry["user"] != user]
            if crash_mails:
                entries.append({"user": user, "crash_mails": crash_mails, "email": email, "updated": signup.stamp(now)})
    except signup.Refused as error:
        raise ProfileRefused("profile_full") from error


def own_names(host: tuple[str, ...], profile: tuple[str, ...]) -> tuple[tuple[str, ...], bool]:
    """A person's Minecraft names and whether they are the host's: people.json's when it names
    any for them (the host's file wins), else their profile's."""
    return (host, True) if host else (profile, False)


def parse_names(text: str) -> tuple[str, ...]:
    """The names a profile's form gives (separated by commas or spaces), each once (in any case),
    in their order; ProfileRefused for one that is no Minecraft name or more than NAMES_MAX."""
    found: list[str] = []
    for name in text.replace(",", " ").split():
        if not NAME.fullmatch(name):
            raise ProfileRefused("profile_name")
        if name.casefold() not in {item.casefold() for item in found}:
            found.append(name)
    if len(found) > NAMES_MAX:
        raise ProfileRefused("profile_many")
    return tuple(found)


def save(  # pylint: disable=too-many-arguments  # what a profile's change is made of
    folder: Path,
    user: str,
    names: tuple[str, ...],
    *,
    taken: Callable[[], Mapping[str, tuple[str, ...]]],
    now: float,
) -> None:
    """The person's names saved (none: their profile removed), under the file's lock;
    ProfileRefused when another person holds one of them (taken: everyone's names besides the
    profiles, people.json's, read under the lock) or the file would grow too large."""
    try:
        with signup.Store(folder / FILE, read_entries).changing() as entries:
            others = {
                name.casefold()
                for person, held in [*taken().items(), *((str(e["user"]), tuple(e["minecraft"])) for e in entries)]
                if person != user
                for name in held
            }
            if any(name.casefold() in others for name in names):
                raise ProfileRefused("profile_taken")
            entries[:] = [entry for entry in entries if entry["user"] != user]
            if names:
                entries.append({"user": user, "minecraft": list(names), "updated": signup.stamp(now)})
    except signup.Refused as error:
        raise ProfileRefused("profile_full") from error


def mojang_lookup(name: str) -> bool:
    """Whether Mojang knows the Minecraft name (its public profile API, at most CHECK_SECONDS);
    CheckFailed without a usable answer."""
    url = MOJANG_URL + urllib.parse.quote(name, safe="")
    headers = {"Accept": "application/json", "User-Agent": f"minecraft-portal/{__version__}"}
    if not LOOKUPS.acquire(timeout=CHECK_SECONDS):  # pylint: disable=consider-using-with  # released below
        raise CheckFailed("too many lookups at once")
    try:
        with OPENER.open(urllib.request.Request(url, headers=headers), timeout=CHECK_SECONDS) as answer:
            status, body = answer.status, answer.read(ANSWER_MAX + 1)
    except urllib.error.HTTPError as error:
        if error.code in (400, 404):
            return False
        raise CheckFailed(f"Mojang answered {error.code}") from error
    except (OSError, ValueError, http.client.HTTPException) as error:
        raise CheckFailed(f"Mojang cannot be reached: {type(error).__name__}") from error
    finally:
        LOOKUPS.release()
    if status == 204:
        return False
    if status != 200 or len(body) > ANSWER_MAX:
        raise CheckFailed(f"Mojang answered {status}")
    try:
        data: Any = json.loads(body)
    except ValueError as error:
        raise CheckFailed("Mojang's answer is no JSON") from error
    found: Any = cast(dict[str, Any], data).get("name") if isinstance(data, dict) else None
    return isinstance(found, str) and found.casefold() == name.casefold()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """No redirect followed: the lookup asks Mojang's address alone (a 3xx is no answer)."""

    def redirect_request(self, *_: Any, **__: Any) -> None:
        """None: urllib raises the 3xx as an HTTPError."""
        return None


# The lookup's opener: no redirects; HTTPS_PROXY and the like as the environment names them.
OPENER = urllib.request.build_opener(NoRedirect())
# Lookups at once at most (a request beyond waits at most CHECK_SECONDS, then gets no answer).
LOOKUPS_AT_ONCE = 2
LOOKUPS = threading.BoundedSemaphore(LOOKUPS_AT_ONCE)


class NameCheck:  # pylint: disable=too-few-public-methods  # one check, its cache
    """Whether a Minecraft name exists (lookup: Mojang's by default), each answer kept
    FOUND_SECONDS or MISSING_SECONDS, at most CACHE_MAX names."""

    def __init__(self, lookup: Callable[[str], bool] = mojang_lookup, clock: Callable[[], float] = time.monotonic):
        self.lookup = lookup
        self.clock = clock
        self.cache: dict[str, tuple[bool, float]] = {}
        self.lock = threading.Lock()

    def exists(self, name: str) -> bool:
        """Whether the name exists (kept, else looked up); CheckFailed as the lookup."""
        key, now = name.casefold(), self.clock()
        with self.lock:
            kept = self.cache.get(key)
        if kept is not None and now < kept[1]:
            return kept[0]
        found = self.lookup(name)
        with self.lock:
            self.cache.pop(key, None)
            while len(self.cache) >= CACHE_MAX:
                self.cache.pop(next(iter(self.cache)))
            self.cache[key] = (found, now + (FOUND_SECONDS if found else MISSING_SECONDS))
        return found
