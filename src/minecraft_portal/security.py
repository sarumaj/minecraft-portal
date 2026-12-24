"""The checks every request goes through: the person's groups (from the proxy), the forms'
tokens, the refusal of another site's POST, and files read with a size cap."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import stat
import threading
import unicodedata
import urllib.parse
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, cast

# A form's token holds this many hours.
TOKEN_HOURS = 12
# A person's name as the portal uses it (the tokens, the files the host reads: minecraft-whitelist
# and minecraft-control refuse a whole file with another).
USER = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
# A header value's optional whitespace (RFC 9110, 5.6.3) and a display name's length at most.
OWS = " \t"
DISPLAY_MAX = 64


class Limit:  # pylint: disable=too-few-public-methods  # one check
    """At most `most` requests for each key in a window of `seconds` (a fixed window, every key
    forgotten when it ends). At most `keys` keys a window (memory stays bounded): once they are
    there, every new key shares one count (OVERFLOW), and a key already limited stays so."""

    OVERFLOW = "*"

    def __init__(self, most: int, seconds: float, keys: int = 10_000) -> None:
        self.most, self.seconds, self.keys = most, seconds, keys
        self.start = 0.0
        self.counts: dict[str, int] = {}
        self.lock = threading.Lock()

    def allow(self, key: str, now: float) -> bool:
        """Counts a request for key at now; whether it is within the limit."""
        with self.lock:
            if not self.start <= now < self.start + self.seconds:
                self.start, self.counts = now, {}
            if key not in self.counts and len(self.counts) >= self.keys:
                key = self.OVERFLOW
            count = self.counts[key] = self.counts.get(key, 0) + 1
            return count <= self.most


class Unreadable(Exception):
    """A file that is not what it should be: a link, no regular file, too large, broken."""


def groups_of(header: str) -> set[str]:
    """Authelia's Remote-Groups (comma-separated) as a set."""
    return {group.strip() for group in header.split(",") if group.strip()}


def in_group(headers: Mapping[str, str], group: str) -> bool:
    """Whether the person the proxy names (Remote-User) is in the group (Remote-Groups)."""
    return bool(headers.get("remote-user") and group and group in groups_of(headers.get("remote-groups", "")))


def single(values: Sequence[str]) -> str | None:
    """A header's one value from what arrived: gunicorn joins a header sent more than once with
    commas (Werkzeug's test client keeps the copies apart). The parts, without their optional
    whitespace, when they are all alike; "" without the header; None when the copies differ."""
    parts = [part.strip(OWS) for value in values for part in value.split(",")]
    if not parts:
        return ""
    return parts[0] if all(part == parts[0] for part in parts) else None


def remote_user(values: Sequence[str], domain: str = "") -> str | None:
    """The person's name from the proxy's Remote-User copies: "" when there is none, None when it
    cannot be used (copies that differ, an empty one, or a name outside USER). A login of the form
    <name>@<domain> (Authelia's, when its users are mail addresses) is <name> for the configured
    domain alone; any other address is refused."""
    if not values:
        return ""
    value = single(values)
    if not value:
        return None
    if domain and value.lower().endswith("@" + domain.lower()):
        value = value[: -len(domain) - 1]
    return value if USER.fullmatch(value) else None


def describe(values: Sequence[str]) -> str:
    """What a refused Remote-User looks like, for the log, without the value itself (a person's
    name or address): the copies the WSGI server kept apart, the comma-separated parts (gunicorn
    joins copies so), the length, the kinds of characters, a comma, space or @."""
    joined = ",".join(values)
    parts = len(joined.split(",")) if values else 0
    kinds = {
        "lower": any(c.isascii() and c.islower() for c in joined),
        "upper": any(c.isascii() and c.isupper() for c in joined),
        "digit": any(c.isascii() and c.isdigit() for c in joined),
        "dot_dash_underscore": any(c in "._-" for c in joined),
        "other_ascii": any(c.isascii() and c.isprintable() and not c.isalnum() and c not in "._-" for c in joined),
        "non_ascii": any(not c.isascii() for c in joined),
        "control": any(not c.isprintable() for c in joined),
    }
    present = ",".join(key for key, found in kinds.items() if found) or "none"
    return (
        f"copies={len(values)} parts={parts} length={len(joined)} classes={present} comma={',' in joined} "
        f"space={' ' in joined or chr(9) in joined} at={'@' in joined}"
    )


def display_name(values: Sequence[str], user: str) -> str:
    """The name to show for the person: the proxy's Remote-Name (optional; UTF-8 in the header,
    which WSGI hands over as Latin-1), at most DISPLAY_MAX printable characters, one copy of it
    when it came more than once; else user."""
    value = single(values)
    if value is None:  # copies that differ, or a name with a comma in it: shown as it came
        value = ",".join(values).strip(OWS)
    try:
        value = value.encode("latin-1").decode("utf-8")
    except UnicodeError:
        return user
    if not 0 < len(value) <= DISPLAY_MAX or any(unicodedata.category(c).startswith("C") for c in value):
        return user
    return value


def make_token(secret: bytes, purpose: str, user: str, now: float) -> str:
    """A form's token: the hour it was made and an HMAC of what the form is for, the person and
    that hour."""
    hour = int(now // 3600)
    mac = hmac.new(secret, f"{purpose}|{user}|{hour}".encode(), hashlib.sha256).hexdigest()
    return f"{hour}.{mac}"


def token_valid(secret: bytes, purpose: str, user: str, token: str, now: float) -> bool:
    """Whether the token is this person's for this form, made within the last TOKEN_HOURS."""
    hour_text, _, mac = token.partition(".")
    if not (hour_text.isascii() and hour_text.isdigit()) or len(hour_text) > 12:
        return False
    hour = int(hour_text)
    if not 0 <= int(now // 3600) - hour < TOKEN_HOURS:
        return False
    wanted = hmac.new(secret, f"{purpose}|{user}|{hour}".encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(wanted.encode(), mac.encode("utf-8", "replace"))


def same_site(headers: Mapping[str, str]) -> bool:
    """Whether a POST comes from the page itself: the browser's Sec-Fetch-Site, else Origin
    against Host (a request with neither, from no browser, passes on its token alone)."""
    site = headers.get("sec-fetch-site", "")
    if site:
        return site in ("same-origin", "none")
    origin = headers.get("origin", "")
    if origin:
        return origin != "null" and urllib.parse.urlsplit(origin).netloc == headers.get("host", "")
    return True


def read_object(path: Path, limit: int) -> dict[str, Any] | None:
    """A JSON object of a file read with read_capped; None when it is missing, unreadable or no
    object."""
    try:
        data: Any = json.loads(read_capped(path, limit) or b"null")
    except Unreadable, ValueError, RecursionError:
        return None
    return cast(dict[str, Any], data) if isinstance(data, dict) else None


def read_capped(path: Path, limit: int, dir_fd: int | None = None) -> bytes | None:
    """A file's content, None while it is missing; Unreadable when it is a link, no regular
    file or larger than limit."""
    try:
        handle = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=dir_fd)
    except FileNotFoundError:
        return None
    except OSError as error:
        raise Unreadable(f"{path}: {error.strerror}") from error
    try:
        if not stat.S_ISREG(os.fstat(handle).st_mode):
            raise Unreadable(f"{path} is no regular file")
        with os.fdopen(handle, "rb", closefd=False) as file:
            data = file.read(limit + 1)
    finally:
        os.close(handle)
    if len(data) > limit:
        raise Unreadable(f"{path} is larger than {limit} bytes")
    return data
