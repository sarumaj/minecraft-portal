"""Passkeys (WebAuthn Level 2) for the portal's own accounts: a credential's registration and an
assertion's check, as a relying party that trusts an authenticator by the invite it was made
with, never by its make (attestation "none": the attestation statement is not used).

Only the standard library: a CBOR reader for the subset WebAuthn uses (RFC 8949: integers, byte
and text strings, arrays, maps, true, false, null; definite lengths alone), the COSE keys of the
two algorithms the portal asks for (ES256: ECDSA on P-256 with SHA-256; RS256: RSASSA-PKCS1-v1_5
with SHA-256, oidc.rsa_verify), and ECDSA's verification (FIPS 186-5, 6.4.2). Verification holds no
secret, so its arithmetic need not run in constant time.

What is checked (WebAuthn Level 2, 7.1 and 7.2): the client data's type, challenge (the one the
portal signed into the person's cookie), origin (the portal's own, PUBLIC_URL) and crossOrigin;
the authenticator data's RP ID hash (the PUBLIC_URL's host), user presence and user verification;
for a registration the attested credential's id and key (an algorithm asked for, a point on the
curve, an RSA key of at least 2048 bits); for an assertion the signature over the authenticator
data and the client data's hash by the stored key, and the signature counter (a clone's sign).
"""

from __future__ import annotations

import dataclasses
import hashlib
import hmac
import json
from typing import Any, cast

from .oidc import SignInFailed, b64decode, b64encode, rsa_verify

# The COSE algorithms the portal asks for, in its order of preference (-7 ES256, -257 RS256).
ES256, RS256 = -7, -257
ALGORITHMS = (ES256, RS256)
# A credential id at most (WebAuthn: 1023 bytes), the client data at most, the CBOR nesting at most.
CREDENTIAL_ID_MAX = 1023
CLIENT_DATA_MAX = 4096
CBOR_DEPTH = 8
# An RSA key's size and exponent at most (the work of each verification stays small).
RSA_BITS_MIN, RSA_BITS_MAX, RSA_EXPONENT_MAX = 2048, 4096, (1 << 32) - 1
# The authenticator data's flags (WebAuthn 6.1): user present, user verified, attested credential
# data, extension data.
UP, UV, AT, ED = 0x01, 0x04, 0x40, 0x80
# P-256 (SP 800-186 3.2.1.3): the field's prime, the curve's b (a = -3), the base point, its order.
P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
B = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
GX = 0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296
GY = 0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5
N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551


class PasskeyRefused(Exception):
    """A registration or an assertion that does not hold; the message is for the log alone."""


@dataclasses.dataclass(frozen=True)
class Credential:
    """A registered credential: its id, its public key as the database keeps it (a COSE algorithm
    and its parameters, base64url), and its signature counter."""

    id: bytes
    key: dict[str, Any]
    sign_count: int


# CBOR (RFC 8949), the subset WebAuthn's structures use.


def cbor_decode(data: bytes) -> tuple[Any, bytes]:
    """The first CBOR item of data and what follows it; PasskeyRefused for anything outside the
    subset (indefinite lengths, tags, floats, simple values but true, false and null)."""
    value, end = cbor_item(data, 0, 0)
    return value, data[end:]


def cbor_head(data: bytes, at: int) -> tuple[int, int, int]:
    """An item's major type, argument and where its content begins (definite lengths alone)."""
    if at >= len(data):
        raise PasskeyRefused("the CBOR ends early")
    major, info = data[at] >> 5, data[at] & 0x1F
    at += 1
    if info < 24:
        return major, info, at
    if info > 27:
        raise PasskeyRefused("an indefinite CBOR length is not taken")
    size = 1 << (info - 24)
    if at + size > len(data):
        raise PasskeyRefused("the CBOR ends early")
    return major, int.from_bytes(data[at : at + size], "big"), at + size


def cbor_item(data: bytes, at: int, depth: int) -> tuple[Any, int]:
    """The item at data[at:] and where it ends."""
    if depth > CBOR_DEPTH:
        raise PasskeyRefused("the CBOR is nested too deep")
    start = at
    major, argument, at = cbor_head(data, at)
    if major == 0:
        return argument, at
    if major == 1:
        return -1 - argument, at
    if major in (2, 3):
        if at + argument > len(data):
            raise PasskeyRefused("the CBOR ends early")
        raw = data[at : at + argument]
        try:
            return (raw if major == 2 else raw.decode("utf-8")), at + argument
        except UnicodeDecodeError as error:
            raise PasskeyRefused("a CBOR text is no UTF-8") from error
    if major in (4, 5):
        # Each item takes a byte at least: a count beyond what is left is no CBOR.
        if argument > len(data) - at:
            raise PasskeyRefused("the CBOR ends early")
        return cbor_container(data, at, depth, argument, major == 5)
    # false, true and null alone: one byte each (a float or a longer simple value is never one).
    if major == 7 and at == start + 1 and argument in (20, 21, 22):
        return {20: False, 21: True, 22: None}[argument], at
    raise PasskeyRefused("a CBOR tag, float or simple value is not taken")


def cbor_container(data: bytes, at: int, depth: int, count: int, mapping: bool) -> tuple[Any, int]:
    """An array's or a map's count items (a map's keys integers or texts, each once)."""
    if not mapping:
        items: list[Any] = []
        for _ in range(count):
            item, at = cbor_item(data, at, depth + 1)
            items.append(item)
        return items, at
    found: dict[Any, Any] = {}
    for _ in range(count):
        key, at = cbor_item(data, at, depth + 1)
        if not isinstance(key, (int, str)) or isinstance(key, bool) or key in found:
            raise PasskeyRefused("a CBOR map's key is no integer or text, or comes twice")
        found[key], at = cbor_item(data, at, depth + 1)
    return found, at


# ECDSA on P-256 (verification alone).

Point = tuple[int, int] | None


def on_curve(x: int, y: int) -> bool:
    """Whether (x, y) is a point of P-256 (not the point at infinity)."""
    return 0 <= x < P and 0 <= y < P and (y * y - (x * x * x - 3 * x + B)) % P == 0


def point_add(one: Point, other: Point) -> Point:
    """The sum of two points (affine coordinates; None is the point at infinity)."""
    if one is None:
        return other
    if other is None:
        return one
    (x1, y1), (x2, y2) = one, other
    if x1 == x2:
        if (y1 + y2) % P == 0:
            return None
        slope = (3 * x1 * x1 - 3) * pow(2 * y1, -1, P) % P
    else:
        slope = (y2 - y1) * pow(x2 - x1, -1, P) % P
    x3 = (slope * slope - x1 - x2) % P
    return x3, (slope * (x1 - x3) - y1) % P


def point_multiply(scalar: int, point: Point) -> Point:
    """scalar times point (double and add)."""
    result: Point = None
    addend = point
    while scalar:
        if scalar & 1:
            result = point_add(result, addend)
        addend = point_add(addend, addend)
        scalar >>= 1
    return result


def der_signature(signature: bytes) -> tuple[int, int]:
    """An ECDSA signature's (r, s) from its DER encoding (a SEQUENCE of two INTEGERs, each
    minimal and positive, nothing after it); PasskeyRefused for any other encoding."""

    def integer(at: int) -> tuple[int, int]:
        if at + 2 > len(signature) or signature[at] != 0x02:
            raise PasskeyRefused("the signature is no DER")
        size = signature[at + 1]
        body = signature[at + 2 : at + 2 + size]
        if not 0 < size <= 33 or len(body) != size or body[0] & 0x80:
            raise PasskeyRefused("the signature is no DER")
        if size > 1 and body[0] == 0 and not body[1] & 0x80:
            raise PasskeyRefused("the signature is no minimal DER")
        return int.from_bytes(body, "big"), at + 2 + size

    if len(signature) < 8 or signature[0] != 0x30 or signature[1] != len(signature) - 2:
        raise PasskeyRefused("the signature is no DER")
    r, at = integer(2)
    s, at = integer(at)
    if at != len(signature):
        raise PasskeyRefused("the signature is no DER")
    return r, s


def es256_verify(x: int, y: int, message: bytes, signature: bytes) -> bool:
    """Whether signature (DER) is an ECDSA P-256 SHA-256 signature of message by the key (x, y)."""
    try:
        r, s = der_signature(signature)
    except PasskeyRefused:
        return False
    if not (on_curve(x, y) and 0 < r < N and 0 < s < N):
        return False
    digest = int.from_bytes(hashlib.sha256(message).digest(), "big")
    inverse = pow(s, -1, N)
    point = point_add(point_multiply(digest * inverse % N, (GX, GY)), point_multiply(r * inverse % N, (x, y)))
    return point is not None and point[0] % N == r


# COSE keys (RFC 9053), as the database keeps them.


def cose_key(found: Any) -> dict[str, Any]:
    """A credential public key (a COSE_Key map) as the database keeps it: {"alg": -7, "x", "y"}
    (EC2, P-256, a point on the curve) or {"alg": -257, "n", "e"} (RSA, 2048 bits at least), the
    numbers base64url; PasskeyRefused for any other key."""
    if not isinstance(found, dict):
        raise PasskeyRefused("the credential's key is no COSE key")
    key = cast(dict[Any, Any], found)
    kty, alg = key.get(1), key.get(3)
    if kty == 2 and alg == ES256:
        x, y = key.get(-2), key.get(-3)
        if key.get(-1) != 1 or not (isinstance(x, bytes) and isinstance(y, bytes) and len(x) == len(y) == 32):
            raise PasskeyRefused("the credential's EC2 key is not P-256")
        if not on_curve(int.from_bytes(x, "big"), int.from_bytes(y, "big")):
            raise PasskeyRefused("the credential's EC2 key is no point on P-256")
        return {"alg": ES256, "x": b64encode(x), "y": b64encode(y)}
    if kty == 3 and alg == RS256:
        n, e = key.get(-1), key.get(-2)
        if not (isinstance(n, bytes) and isinstance(e, bytes) and n and e):
            raise PasskeyRefused("the credential's RSA key is not whole")
        modulus, exponent = int.from_bytes(n, "big"), int.from_bytes(e, "big")
        if not RSA_BITS_MIN <= modulus.bit_length() <= RSA_BITS_MAX:
            raise PasskeyRefused("the credential's RSA key is too small or too large")
        if not 3 <= exponent <= RSA_EXPONENT_MAX or exponent % 2 == 0:
            raise PasskeyRefused("the credential's RSA exponent is not taken")
        return {"alg": RS256, "n": b64encode(n), "e": b64encode(e)}
    raise PasskeyRefused(f"the credential's algorithm is not taken: kty {kty!r}, alg {alg!r}")


def signature_valid(key: dict[str, Any], message: bytes, signature: bytes) -> bool:
    """Whether signature is the key's over message."""
    try:
        if key.get("alg") == ES256:
            x = int.from_bytes(b64decode(str(key["x"])), "big")
            y = int.from_bytes(b64decode(str(key["y"])), "big")
            return es256_verify(x, y, message, signature)
        if key.get("alg") == RS256:
            n = int.from_bytes(b64decode(str(key["n"])), "big")
            e = int.from_bytes(b64decode(str(key["e"])), "big")
            return n.bit_length() <= RSA_BITS_MAX and e <= RSA_EXPONENT_MAX and rsa_verify(n, e, message, signature)
    except KeyError, SignInFailed:
        return False
    return False


# The ceremonies' checks.


@dataclasses.dataclass(frozen=True)
class Party:
    """The relying party: the origin the browser must report (PUBLIC_URL) and the RP ID (its host)."""

    origin: str
    rp_id: str

    @property
    def rp_id_hash(self) -> bytes:
        """The RP ID's SHA-256, as the authenticator data begins."""
        return hashlib.sha256(self.rp_id.encode("ascii")).digest()

    def client_data(self, raw: bytes, kind: str, challenge: str) -> None:
        """The client data's checks (WebAuthn 7.1 steps 7-10, 7.2 steps 11-14): JSON of the type
        kind, the challenge exactly, the portal's own origin, not cross-origin."""
        if len(raw) > CLIENT_DATA_MAX:
            raise PasskeyRefused("the client data is too large")
        try:
            data: Any = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError, RecursionError) as error:
            raise PasskeyRefused("the client data is no JSON") from error
        if not isinstance(data, dict):
            raise PasskeyRefused("the client data is no JSON object")
        fields = cast(dict[str, Any], data)
        if fields.get("type") != kind:
            raise PasskeyRefused(f"the client data is no {kind}")
        found = fields.get("challenge")
        if not isinstance(found, str) or not hmac.compare_digest(found.encode(), challenge.encode()):
            raise PasskeyRefused("the client data's challenge is not this ceremony's")
        if fields.get("origin") != self.origin:
            raise PasskeyRefused("the client data's origin is another")
        if fields.get("crossOrigin", False) is not False or "topOrigin" in fields:
            raise PasskeyRefused("the ceremony ran cross-origin")

    def flags(self, data: bytes) -> int:
        """The authenticator data's checks every ceremony makes: its RP ID hash, user presence and
        user verification; its flags."""
        if len(data) < 37:
            raise PasskeyRefused("the authenticator data is too short")
        if not hmac.compare_digest(data[:32], self.rp_id_hash):
            raise PasskeyRefused("the authenticator data's RP ID is another")
        flags = data[32]
        if not flags & UP or not flags & UV:
            raise PasskeyRefused("the authenticator saw no user presence and verification")
        return flags

    @staticmethod
    def extensions(rest: bytes, flags: int) -> None:
        """The extension data after the authenticator data's fixed part: there exactly when its flag
        says, one CBOR map and nothing after it."""
        if bool(rest) != bool(flags & ED):
            raise PasskeyRefused("the authenticator data's extensions do not match its flag")
        if rest:
            found, after = cbor_decode(rest)
            if after or not isinstance(found, dict):
                raise PasskeyRefused("the authenticator data's extensions are no CBOR map")

    def register(self, client_data: bytes, attestation_object: bytes, challenge: str) -> Credential:
        """A new credential from a registration (navigator.credentials.create): the client data
        and the attestation object checked; PasskeyRefused otherwise. The attestation statement is
        not used (any format is taken as "none"): the invite vouches for the person."""
        self.client_data(client_data, "webauthn.create", challenge)
        attestation, rest = cbor_decode(attestation_object)
        if rest or not isinstance(attestation, dict):
            raise PasskeyRefused("the attestation object is no CBOR map")
        fields = cast(dict[Any, Any], attestation)
        auth_data: Any = fields.get("authData")
        if not isinstance(auth_data, bytes) or not isinstance(fields.get("fmt"), str):
            raise PasskeyRefused("the attestation object has no authData or fmt")
        flags = self.flags(auth_data)
        if not flags & AT or len(auth_data) < 55:
            raise PasskeyRefused("the authenticator data has no attested credential")
        size = int.from_bytes(auth_data[53:55], "big")
        if not 16 <= size <= CREDENTIAL_ID_MAX or len(auth_data) < 55 + size:
            raise PasskeyRefused("the credential id's length is not taken")
        credential_id = auth_data[55 : 55 + size]
        key, rest = cbor_decode(auth_data[55 + size :])
        self.extensions(rest, flags)
        return Credential(credential_id, cose_key(key), int.from_bytes(auth_data[33:37], "big"))

    def authenticate(  # pylint: disable=too-many-arguments  # an assertion's parts
        self,
        key: dict[str, Any],
        *,
        stored_count: int,
        client_data: bytes,
        auth_data: bytes,
        signature: bytes,
        challenge: str,
    ) -> int:
        """An assertion's checks (navigator.credentials.get) against the stored key and counter:
        the client data, the authenticator data, the signature, and a counter that grew (unless
        both are 0: authenticators that keep none); the new counter. PasskeyRefused otherwise."""
        self.client_data(client_data, "webauthn.get", challenge)
        flags = self.flags(auth_data)
        if flags & AT:
            raise PasskeyRefused("an assertion carries no attested credential")
        self.extensions(auth_data[37:], flags)
        if not signature_valid(key, auth_data + hashlib.sha256(client_data).digest(), signature):
            raise PasskeyRefused("the assertion's signature is not valid")
        count = int.from_bytes(auth_data[33:37], "big")
        if (count or stored_count) and count <= stored_count:
            raise PasskeyRefused("the signature counter did not grow: the credential may be cloned")
        return count
