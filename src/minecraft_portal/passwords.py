"""Passwords for the portal's own accounts: the policy a new password must meet, and its hash.

The hash is argon2id (argon2-cffi, the reference implementation's bindings; its PasswordHasher's
defaults, RFC 9106's second recommended option: 64 MiB, 3 passes, 4 lanes, a 16-byte salt). A hash
made with other parameters is made again at the next sign-in (needs_rehash). At most HASHES_AT_ONCE
hashes are computed at a time (each takes its memory: a burst of sign-ins waits).

The policy (checked when a password is set or changed, never later): at least PASSWORD_MIN
characters (12 at least, configurable), at most MAX_LENGTH; not one of the 10,000 most common
passwords (common_passwords.txt, bundled: no lookup leaves the portal), in any case, nor such a
password with digits or symbols around it; not containing the account's login name, its name's
words, nor the site's name (four letters or more each, in any case); not one character or a short
run repeated.
"""

from __future__ import annotations

import re
import threading
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MIN_LENGTH = 12
MAX_LENGTH = 128
HASHES_AT_ONCE = 2
HASHER = PasswordHasher()
GATE = threading.BoundedSemaphore(HASHES_AT_ONCE)
COMMON = frozenset(
    line.strip().casefold()
    for line in (Path(__file__).parent / "common_passwords.txt").read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.startswith("#")
)
# A hash to check a password against when there is no account: the answer takes as long.
DUMMY = HASHER.hash("no account has this password")


class PasswordRefused(Exception):
    """A new password the policy turns down; the message is a message key (ui.MESSAGES)."""


def problem(password: str, minimum: int, names: tuple[str, ...]) -> str:
    """Why a new password is refused (a message key), "" when it may be used. names: the account's
    login name, its name and the site's name."""
    if len(password) < minimum:
        return "password_short"
    if len(password) > MAX_LENGTH or any(not char.isprintable() for char in password):
        return "password_long"
    folded = password.casefold()
    core = re.sub(r"^[\W\d_]+|[\W\d_]+$", "", folded)
    if folded in COMMON or core in COMMON:
        return "password_common"
    words = {word for name in names for word in re.findall(r"\w+", name.casefold()) if len(word) >= 4}
    if any(word in folded for word in words):
        return "password_name"
    if len(set(folded)) <= 3 or re.fullmatch(r"(.{1,4})\1+", folded):
        return "password_simple"
    return ""


def make(password: str) -> str:
    """A password's argon2id hash."""
    with GATE:
        return HASHER.hash(password)


def check(stored: str, password: str) -> bool:
    """Whether the password is the stored hash's (an empty stored hash: checked against DUMMY, and
    never)."""
    with GATE:
        try:
            return HASHER.verify(stored or DUMMY, password) and bool(stored)
        except VerificationError, InvalidHashError:
            return False


def needs_rehash(stored: str) -> bool:
    """Whether the hash was made with other parameters than the hasher's now."""
    try:
        return HASHER.check_needs_rehash(stored)
    except InvalidHashError:
        return True
