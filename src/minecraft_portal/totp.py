"""Time-based one-time passwords (RFC 6238 over RFC 4226: HMAC-SHA1, 30-second steps, 6 digits),
the second factor a local account may add to its password; standard library only. A code is
taken for the step before, the current one and the next (a clock a little off), and each step
counts once (the database keeps the last one taken)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import urllib.parse

STEP = 30
DIGITS = 6
WINDOW = 1


def new_secret() -> str:
    """A new secret: 160 random bits, base32 without padding (as authenticator apps take it)."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def code_at(secret: str, step: int) -> str:
    """The secret's code for a step (RFC 4226's dynamic truncation)."""
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(number % 10**DIGITS).zfill(DIGITS)


def verify(secret: str, code: str, now: float, last_step: int) -> int:
    """The step a code is the secret's for (within WINDOW steps of now, and later than last_step),
    0 when it is none."""
    code = code.replace(" ", "")
    if not (len(code) == DIGITS and code.isascii() and code.isdigit()):
        return 0
    current = int(now // STEP)
    for step in range(current - WINDOW, current + WINDOW + 1):
        if step > last_step and hmac.compare_digest(code_at(secret, step), code):
            return step
    return 0


def uri(secret: str, issuer: str, login: str) -> str:
    """The otpauth URI authenticator apps take (by a QR code or pasted)."""
    label = urllib.parse.quote(f"{issuer}:{login}")
    query = urllib.parse.urlencode({"secret": secret, "issuer": issuer, "digits": DIGITS, "period": STEP})
    return f"otpauth://totp/{label}?{query}"
