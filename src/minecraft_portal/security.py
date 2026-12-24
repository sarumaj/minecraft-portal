"""The checks every request goes through: the person's groups (from the proxy), the forms'
tokens, the refusal of another site's POST, and files read with a size cap."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import stat
import urllib.parse
from collections.abc import Mapping
from pathlib import Path
from typing import Any, cast

# A form's token holds this many hours.
TOKEN_HOURS = 12


class Unreadable(Exception):
    """A file that is not what it should be: a link, no regular file, too large, broken."""


def groups_of(header: str) -> set[str]:
    """Authelia's Remote-Groups (comma-separated) as a set."""
    return {group.strip() for group in header.split(",") if group.strip()}


def in_group(headers: Mapping[str, str], group: str) -> bool:
    """Whether the person the proxy names (Remote-User) is in the group (Remote-Groups)."""
    return bool(headers.get("remote-user") and group and group in groups_of(headers.get("remote-groups", "")))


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
