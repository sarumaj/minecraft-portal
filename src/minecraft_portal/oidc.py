"""The built-in OpenID Connect sign-in (AUTH_MODE=oidc): the authorization code flow with PKCE
(S256), state and nonce, for a confidential client (client_secret_basic), and the portal's own
session cookie afterwards.

Only the standard library: the issuer's configuration by discovery
(<issuer>/.well-known/openid-configuration, its "issuer" the configured one exactly), the ID token
checked whole (a JWS of RS256 by a key of the issuer's JWKS, or HS256 with the client secret; its
iss, aud, azp, exp, iat, nbf and nonce), the person's claims from the ID token and the userinfo endpoint
(the same sub). Every answer of the issuer is read over HTTPS, without redirects, capped in size
and time. The session is a cookie signed with a key made of the form secret (itsdangerous, Flask's
own), named __Host- (Secure, Path=/, no Domain), HttpOnly, SameSite=Lax, valid SESSION_HOURS from
the sign-in; a sign-in in progress keeps its state, nonce and PKCE verifier in a second such cookie
for at most LOGIN_SECONDS.
"""

from __future__ import annotations

import base64
import binascii
import dataclasses
import hashlib
import hmac
import http.client
import json
import math
import secrets
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Any, cast

from itsdangerous import BadSignature, URLSafeTimedSerializer

from . import __version__
from .profiles import NoRedirect
from .security import groups_of, remote_user

SESSION_COOKIE = "__Host-portal-session"
LOGIN_COOKIE = "__Host-portal-login"
# A passkey ceremony's challenge (local accounts), for at most PASSKEY_SECONDS.
PASSKEY_COOKIE = "__Host-portal-passkey"
PASSKEY_SECONDS = 300
# A sign-in from /signin to the issuer's answer at most.
LOGIN_SECONDS = 600
# The issuer's answers: within FETCH_SECONDS, at most ANSWER_MAX bytes; its configuration and keys
# kept CACHE_SECONDS, the keys fetched again for an unknown key id at most every REFRESH_SECONDS.
FETCH_SECONDS = 5.0
ANSWER_MAX = 262_144
CACHE_SECONDS = 3600.0
REFRESH_SECONDS = 60.0
# The time the issuer's clock and the portal's may differ by.
LEEWAY = 60
# An ID token at most (a header, claims and a signature), and the RSA keys' least size.
TOKEN_MAX = 16_384
RSA_BITS_MIN = 2048
# An ID token kept in the session for the logout's id_token_hint at most (a cookie holds 4 KB).
HINT_MAX = 2048
# SHA-256's DigestInfo prefix in a PKCS #1 v1.5 signature (RFC 8017, 9.2, note 1).
SHA256_INFO = bytes.fromhex("3031300d060960864801650304020105000420")
# The ID token's algorithms: RS256 (the issuer's keys) by default, HS256 (the client secret, of at
# least HS256_SECRET_MIN characters) when the deployment chooses it; never both, never another.
ALGORITHMS = ("RS256", "HS256")
HS256_SECRET_MIN = 32


class SignInFailed(Exception):
    """A sign-in that cannot go on: the issuer's answer is not what it should be, or the person
    cannot be used; the message is for the log (never the person's name)."""


Fetch = Callable[[urllib.request.Request], tuple[int, bytes]]


def fetch_https(request: urllib.request.Request) -> tuple[int, bytes]:
    """An HTTPS request's status and body (at most ANSWER_MAX bytes), within FETCH_SECONDS, no
    redirect followed; SignInFailed without an answer."""
    if not request.full_url.startswith("https://"):
        raise SignInFailed("the issuer's address is no https address")
    request.add_header("User-Agent", f"minecraft-portal/{__version__}")
    opener = urllib.request.build_opener(NoRedirect())
    try:
        # Reading an error's body may fail too: the outer block takes that as well.
        try:
            with opener.open(request, timeout=FETCH_SECONDS) as answer:
                status, body = answer.status, answer.read(ANSWER_MAX + 1)
        except urllib.error.HTTPError as error:
            status, body = error.code, error.read(ANSWER_MAX + 1)
    except (OSError, ValueError, http.client.HTTPException) as error:
        raise SignInFailed(f"the issuer cannot be reached: {type(error).__name__}") from error
    if len(body) > ANSWER_MAX:
        raise SignInFailed("the issuer's answer is too large")
    return status, body


def b64decode(text: str) -> bytes:
    """base64url without padding (JOSE), decoded; SignInFailed for anything else."""
    if not all(char.isascii() and (char.isalnum() or char in "-_") for char in text):
        raise SignInFailed("no base64url")
    try:
        return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    except (binascii.Error, ValueError) as error:
        raise SignInFailed("no base64url") from error


def b64encode(data: bytes) -> str:
    """base64url without padding."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def json_object(data: bytes, what: str) -> dict[str, Any]:
    """A JSON object; SignInFailed for anything else."""
    try:
        found: Any = json.loads(data)
    except (ValueError, RecursionError) as error:
        raise SignInFailed(f"{what} is no JSON") from error
    if not isinstance(found, dict):
        raise SignInFailed(f"{what} is no JSON object")
    return cast(dict[str, Any], found)


def pkce_challenge(verifier: str) -> str:
    """The S256 challenge of a PKCE verifier (RFC 7636)."""
    return b64encode(hashlib.sha256(verifier.encode("ascii")).digest())


def rsa_verify(n: int, e: int, message: bytes, signature: bytes) -> bool:
    """Whether signature is an RSASSA-PKCS1-v1_5 signature with SHA-256 of message by the key (n,
    e) (RFC 8017, 8.2.2: the encoded message rebuilt and compared whole)."""
    size = (n.bit_length() + 7) // 8
    if len(signature) != size:
        return False
    value = int.from_bytes(signature, "big")
    if value >= n:
        return False
    encoded = pow(value, e, n).to_bytes(size, "big")
    info = SHA256_INFO + hashlib.sha256(message).digest()
    wanted = b"\x00\x01" + b"\xff" * (size - len(info) - 3) + b"\x00" + info
    return hmac.compare_digest(encoded, wanted)


def rsa_key(jwk: dict[str, Any]) -> tuple[int, int] | None:
    """A JWK's RSA public key (n, e) for signatures, None for another key or one too small."""
    if jwk.get("kty") != "RSA" or jwk.get("use", "sig") != "sig" or jwk.get("alg", "RS256") != "RS256":
        return None
    try:
        n = int.from_bytes(b64decode(str(jwk.get("n", ""))), "big")
        e = int.from_bytes(b64decode(str(jwk.get("e", ""))), "big")
    except SignInFailed:
        return None
    if n.bit_length() < RSA_BITS_MIN or e < 3 or e % 2 == 0:
        return None
    return n, e


@dataclasses.dataclass(frozen=True)
class Provider:
    """The issuer's configuration (discovery): its endpoints, each an https address."""

    issuer: str
    authorization_endpoint: str
    token_endpoint: str
    jwks_uri: str
    userinfo_endpoint: str = ""
    end_session_endpoint: str = ""


@dataclasses.dataclass(frozen=True)
class Person:
    """Who a sign-in says the person is: their name (the user claim, after USER_DOMAIN), groups,
    mail address and name to show."""

    user: str
    groups: frozenset[str]
    email: str
    name: str


@dataclasses.dataclass(frozen=True)
class Settings:  # pylint: disable=too-many-instance-attributes  # the client's settings
    """The client: the issuer, the client's id and secret, the scopes, the claims for the name and
    the groups, the portal's address (its redirect URI <public_url>/auth/callback) and USER_DOMAIN."""

    issuer: str
    client_id: str
    client_secret: str
    public_url: str
    scopes: tuple[str, ...] = ("openid", "profile", "email", "groups")
    user_claim: str = "preferred_username"
    groups_claim: str = "groups"
    user_domain: str = ""
    algorithm: str = "RS256"

    @property
    def redirect_uri(self) -> str:
        """Where the issuer sends the person back."""
        return f"{self.public_url}/auth/callback"


class Client:
    """The portal's OpenID Connect client: the issuer's configuration and keys (fetched when first
    needed, kept CACHE_SECONDS), the sign-in's address, the code's exchange and the ID token's checks."""

    def __init__(self, settings: Settings, clock: Callable[[], float], fetch: Fetch = fetch_https) -> None:
        self.settings = settings
        self.clock = clock
        self.fetch = fetch
        self.lock = threading.Lock()
        self.found: tuple[float, Provider] | None = None
        self.keys: tuple[float, dict[str, tuple[int, int]], list[tuple[int, int]]] | None = None
        self.keys_fetched = -REFRESH_SECONDS

    def get_json(self, url: str, what: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
        """A GET's JSON object (200 only); SignInFailed otherwise."""
        request = urllib.request.Request(url, headers={"Accept": "application/json", **(headers or {})})
        status, body = self.fetch(request)
        if status != 200:
            raise SignInFailed(f"{what} answered {status}")
        return json_object(body, what)

    def provider(self) -> Provider:
        """The issuer's configuration, by discovery; SignInFailed when it is not as it should be."""
        now = self.clock()
        with self.lock:
            if self.found is not None and now < self.found[0]:
                return self.found[1]
        issuer = self.settings.issuer
        data = self.get_json(f"{issuer.rstrip('/')}/.well-known/openid-configuration", "the discovery")
        if data.get("issuer") != issuer:
            raise SignInFailed("the discovery names another issuer")
        endpoints: dict[str, str] = {}
        for key in (
            "authorization_endpoint",
            "token_endpoint",
            "jwks_uri",
            "userinfo_endpoint",
            "end_session_endpoint",
        ):
            value: Any = data.get(key, "")
            required = key in ("authorization_endpoint", "token_endpoint", "jwks_uri")
            if (required or value) and not (isinstance(value, str) and https_url(value)):
                raise SignInFailed(f"the discovery's {key} is no https address")
            endpoints[key] = str(value)
        methods: Any = data.get("code_challenge_methods_supported")
        if isinstance(methods, list) and "S256" not in cast(list[Any], methods):
            raise SignInFailed("the issuer does not offer PKCE with S256")
        found = Provider(issuer=issuer, **endpoints)
        with self.lock:
            self.found = (now + CACHE_SECONDS, found)
        return found

    def warm(self) -> None:
        """The issuer's configuration and keys fetched ahead of the first sign-in (kept as a
        sign-in keeps them); a failure only logged: the sign-in tries again."""
        try:
            self.provider()
            self.signing_keys("")
        except SignInFailed as error:
            print(f"sign-in: not ready ahead: {error}", file=sys.stderr, flush=True)

    def signing_keys(self, kid: str) -> list[tuple[int, int]]:
        """The issuer's RSA keys for a key id (every one without a kid in the token), fetched again
        once for a key id not known, at most every REFRESH_SECONDS."""
        now = self.clock()
        with self.lock:
            kept = self.keys
            # A fetch for keys missing or old, or for a key id not known, once a REFRESH_SECONDS
            # (counted from the last attempt, failed or not): one request takes it.
            wanted = kept is None or now >= kept[0] or (bool(kid) and kid not in kept[1])
            due = wanted and now - self.keys_fetched >= REFRESH_SECONDS
            if due:
                self.keys_fetched = now
        if due:
            kept = self.fetch_keys(now)
        if kept is None:
            raise SignInFailed("the issuer's keys are not known")
        if not kid:
            return kept[2]
        return [kept[1][kid]] if kid in kept[1] else []

    def fetch_keys(self, now: float) -> tuple[float, dict[str, tuple[int, int]], list[tuple[int, int]]]:
        """The issuer's JWKS, its usable RSA keys by key id and all of them."""
        data = self.get_json(self.provider().jwks_uri, "the JWKS")
        keys: Any = data.get("keys")
        by_id: dict[str, tuple[int, int]] = {}
        every: list[tuple[int, int]] = []
        for jwk in cast(list[Any], keys) if isinstance(keys, list) else []:
            key = rsa_key(cast(dict[str, Any], jwk)) if isinstance(jwk, dict) else None
            if key is None:
                continue
            every.append(key)
            kid: Any = cast(dict[str, Any], jwk).get("kid")
            if isinstance(kid, str) and kid:
                by_id[kid] = key
        kept = (now + CACHE_SECONDS, by_id, every)
        with self.lock:
            self.keys = kept
        return kept

    def authorize_url(self, state: str, nonce: str, verifier: str) -> str:
        """The issuer's sign-in page for this sign-in (the code flow, PKCE S256)."""
        query = {
            "response_type": "code",
            "client_id": self.settings.client_id,
            "redirect_uri": self.settings.redirect_uri,
            "scope": " ".join(self.settings.scopes),
            "state": state,
            "nonce": nonce,
            "code_challenge": pkce_challenge(verifier),
            "code_challenge_method": "S256",
        }
        endpoint = self.provider().authorization_endpoint
        return f"{endpoint}{'&' if '?' in endpoint else '?'}{urllib.parse.urlencode(query)}"

    def sign_in(self, code: str, verifier: str, nonce: str) -> tuple[Person, str]:
        """The code exchanged at the token endpoint, the ID token checked, the person's claims (the
        ID token's, the userinfo endpoint's over them for the same sub); the person and the ID
        token. SignInFailed when anything is not as it should be."""
        tokens = self.exchange(code, verifier)
        id_token, access = tokens.get("id_token"), tokens.get("access_token")
        if not isinstance(id_token, str) or str(tokens.get("token_type", "")).lower() != "bearer":
            raise SignInFailed("the token endpoint gave no ID token of a bearer")
        claims = self.check_id_token(id_token, nonce)
        userinfo = self.provider().userinfo_endpoint
        if userinfo and isinstance(access, str) and access:
            more = self.get_json(userinfo, "the userinfo", {"Authorization": f"Bearer {access}"})
            if more.get("sub") != claims["sub"]:
                raise SignInFailed("the userinfo names another sub")
            claims = claims | more
        return self.person(claims), id_token

    def exchange(self, code: str, verifier: str) -> dict[str, Any]:
        """The token endpoint's answer to the code (client_secret_basic, the PKCE verifier)."""
        form = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self.settings.redirect_uri,
            "code_verifier": verifier,
        }
        client = f"{quote(self.settings.client_id)}:{quote(self.settings.client_secret)}"
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": "Basic " + base64.b64encode(client.encode()).decode("ascii"),
        }
        body = urllib.parse.urlencode(form).encode()
        request = urllib.request.Request(self.provider().token_endpoint, body, headers, method="POST")
        status, answer = self.fetch(request)
        if status != 200:
            raise SignInFailed(f"the token endpoint answered {status}")
        return json_object(answer, "the token endpoint's answer")

    def check_id_token(self, token: str, nonce: str) -> dict[str, Any]:
        """The ID token's claims once it is checked whole (OpenID Connect Core 3.1.3.7): its
        signature (RS256 by one of the issuer's keys, or HS256 with the client secret), iss, aud
        (and azp with more than one), exp, iat, nbf (when there), nonce and sub; SignInFailed otherwise."""
        parts = token.split(".")
        if len(token) > TOKEN_MAX or len(parts) != 3:
            raise SignInFailed("the ID token is no JWS")
        header = json_object(b64decode(parts[0]), "the ID token's header")
        claims = json_object(b64decode(parts[1]), "the ID token's claims")
        signature, signed = b64decode(parts[2]), f"{parts[0]}.{parts[1]}".encode("ascii")
        algorithm, kid = header.get("alg"), header.get("kid", "")
        if algorithm != self.settings.algorithm or "crit" in header or not isinstance(kid, str):
            raise SignInFailed(f"the ID token's algorithm is not taken: {algorithm!r}")
        if algorithm == "HS256":
            wanted = hmac.new(self.settings.client_secret.encode(), signed, hashlib.sha256).digest()
            valid = hmac.compare_digest(wanted, signature)
        else:
            valid = any(rsa_verify(n, e, signed, signature) for n, e in self.signing_keys(kid))
        if not valid:
            raise SignInFailed("the ID token's signature is not valid")
        self.check_claims(claims, nonce)
        return claims

    def check_claims(self, claims: dict[str, Any], nonce: str) -> None:
        """The ID token's claims as OpenID Connect Core 3.1.3.7 wants them; SignInFailed otherwise."""
        now = self.clock()
        audience: Any = claims.get("aud")
        audiences: list[Any] = (
            [audience] if isinstance(audience, str) else cast(list[Any], audience) if isinstance(audience, list) else []
        )
        client_id = self.settings.client_id
        if claims.get("iss") != self.settings.issuer:
            raise SignInFailed("the ID token is another issuer's")
        # This client alone: an audience besides it is none the portal trusts (Core 3.1.3.7, 3).
        if audiences != [client_id]:
            raise SignInFailed("the ID token is not for this client alone")
        if "azp" in claims and claims.get("azp") != client_id:
            raise SignInFailed("the ID token's azp is another client")
        expires, issued = claims.get("exp"), claims.get("iat")
        if not (number(expires) and number(issued)):
            raise SignInFailed("the ID token has no exp or iat")
        if cast(float, expires) < now - LEEWAY or cast(float, issued) > now + LEEWAY:
            raise SignInFailed("the ID token is expired or not valid yet")
        # nbf is optional, but a token that names one is not taken before it (RFC 7519, 4.1.5).
        if "nbf" in claims and not (number(claims["nbf"]) and cast(float, claims["nbf"]) <= now + LEEWAY):
            raise SignInFailed("the ID token is not valid yet (nbf)")
        found_nonce = claims.get("nonce")
        if not isinstance(found_nonce, str) or not hmac.compare_digest(found_nonce.encode(), nonce.encode()):
            raise SignInFailed("the ID token's nonce is not this sign-in's")
        if not isinstance(claims.get("sub"), str) or not claims["sub"]:
            raise SignInFailed("the ID token has no sub")

    def person(self, claims: dict[str, Any]) -> Person:
        """The person of the claims: the user claim as the portal takes a name (security.remote_user,
        USER_DOMAIN), the groups claim (a list of names, or one comma-separated text), email and
        name (each optional); SignInFailed for a name the portal cannot use."""
        value: Any = claims.get(self.settings.user_claim)
        user = remote_user([value], self.settings.user_domain) if isinstance(value, str) and value else None
        if not user:
            raise SignInFailed(f"the claim {self.settings.user_claim} is no name the portal can use")
        found: Any = claims.get(self.settings.groups_claim)
        groups: frozenset[str]
        if isinstance(found, list):
            groups = frozenset(str(item) for item in cast(list[Any], found) if isinstance(item, str) and item)
        else:
            groups = groups_of(found) if isinstance(found, str) else frozenset()
        email, name = claims.get("email"), claims.get("name")
        return Person(
            user=user,
            groups=frozenset(sorted(groups)[:100]),
            email=email if isinstance(email, str) and len(email) <= 254 and email.isprintable() else "",
            name=name if isinstance(name, str) else "",
        )

    def logout_url(self, id_token: str, back_to: str) -> str:
        """The issuer's logout (RP-initiated logout, its end_session_endpoint) with the way back, or
        back_to itself when it offers none (or cannot be reached)."""
        try:
            endpoint = self.provider().end_session_endpoint
        except SignInFailed:
            return back_to
        if not endpoint:
            return back_to
        query = {"client_id": self.settings.client_id, "post_logout_redirect_uri": back_to}
        if id_token:
            query["id_token_hint"] = id_token
        return f"{endpoint}{'&' if '?' in endpoint else '?'}{urllib.parse.urlencode(query)}"


def quote(value: str) -> str:
    """A client id or secret for HTTP Basic as RFC 6749 2.3.1 has it (form-encoded first)."""
    return urllib.parse.quote_plus(value)


def number(value: Any) -> bool:
    """Whether a claim is a number (a NumericDate), not a boolean, nor one beyond a float."""
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def https_url(value: str) -> bool:
    """Whether value is an https address with a host, at most 2048 printable ASCII characters
    without spaces."""
    if len(value) > 2048 or not all(33 <= ord(char) <= 126 for char in value):
        return False
    try:
        parts = urllib.parse.urlsplit(value)
        _ = parts.port
    except ValueError:
        return False
    return parts.scheme == "https" and bool(parts.hostname) and "@" not in parts.netloc


def new_login() -> dict[str, str]:
    """A sign-in's secrets: its state, nonce and PKCE verifier (43 characters, RFC 7636)."""
    return {
        "state": secrets.token_urlsafe(32),
        "nonce": secrets.token_urlsafe(32),
        "verifier": secrets.token_urlsafe(32),
    }


class Sessions:
    """The session, sign-in and passkey cookies' values: signed with a key made of the form secret
    for this purpose alone, each kind with its own salt, read back only within its time. A session
    names its source: the issuer's sign-in (no "s", as before local accounts) or a local account
    ("s": "local", its id and generation, nothing else: the rest is the database's)."""

    def __init__(self, secret: bytes, hours: int) -> None:
        key = hmac.new(secret, b"minecraft-portal session", hashlib.sha256).hexdigest()
        self.session = URLSafeTimedSerializer(key, salt="session")
        self.login = URLSafeTimedSerializer(key, salt="login")
        self.passkey = URLSafeTimedSerializer(key, salt="passkey")
        self.seconds = hours * 3600

    def dump_session(self, person: Person, id_token: str) -> str:
        """A session's cookie value for the person (the ID token for the logout's hint, when short)."""
        data = {"u": person.user, "g": sorted(person.groups), "e": person.email, "n": person.name}
        if len(id_token) <= HINT_MAX:
            data["t"] = id_token
        return str(self.session.dumps(data))

    def load_session(self, value: str) -> tuple[Person, str] | None:
        """The person and ID token of a session cookie still valid, None for any other value."""
        data = self.loaded(self.session, value, self.seconds)
        if data is None or "s" in data:
            return None
        user, groups, email, name, token = (data.get(key) for key in ("u", "g", "e", "n", "t"))
        if not (isinstance(user, str) and isinstance(groups, list) and isinstance(email, str)):
            return None
        names = frozenset(item for item in cast(list[Any], groups) if isinstance(item, str))
        return Person(user, names, email, name if isinstance(name, str) else ""), (
            token if isinstance(token, str) else ""
        )

    def dump_local(self, account_id: str, generation: int, signed_in: float = 0.0) -> str:
        """A session's cookie value for a local account (its id and generation, and when it signed
        in: a session made again after a change keeps the sign-in's time)."""
        return str(self.session.dumps({"s": "local", "u": account_id, "v": generation, "a": int(signed_in)}))

    def load_local(self, value: str) -> tuple[str, int, float] | None:
        """The local account's id, generation and sign-in time (0 when the cookie has none) of a
        session cookie still valid, None for any other value (an issuer's session among them)."""
        data = self.loaded(self.session, value, self.seconds)
        if data is None or data.get("s") != "local":
            return None
        account_id, generation, signed_in = data.get("u"), data.get("v"), data.get("a", 0)
        if not isinstance(account_id, str) or not isinstance(generation, int) or isinstance(generation, bool):
            return None
        if not isinstance(signed_in, int) or isinstance(signed_in, bool):
            signed_in = 0
        return account_id, generation, float(signed_in)

    def dump_oauth(self, flow: dict[str, str]) -> str:
        """An OAuth2 provider's sign-in in progress (its state, PKCE verifier, purpose and target)."""
        return str(self.login.dumps({"oauth": flow}))

    def load_oauth(self, value: str) -> dict[str, str] | None:
        """An OAuth2 sign-in of the last LOGIN_SECONDS, None for any other value."""
        data = self.loaded(self.login, value, LOGIN_SECONDS)
        flow: Any = None if data is None else data.get("oauth")
        keys = ("provider", "state", "verifier", "purpose", "target")
        if not isinstance(flow, dict) or not all(isinstance(cast(dict[str, Any], flow).get(key), str) for key in keys):
            return None
        return {key: str(cast(dict[str, Any], flow)[key]) for key in keys}

    def dump_passkey(self, ceremony: dict[str, str]) -> str:
        """A passkey ceremony's cookie value: its challenge, its kind and (a registration) the
        invite's hash."""
        return str(self.passkey.dumps(ceremony))

    def load_passkey(self, value: str) -> dict[str, str] | None:
        """A passkey ceremony of the last PASSKEY_SECONDS, None for any other value."""
        data = self.loaded(self.passkey, value, PASSKEY_SECONDS)
        if data is None or not all(isinstance(data.get(key), str) for key in ("challenge", "kind", "invite")):
            return None
        return {key: str(data[key]) for key in ("challenge", "kind", "invite")}

    def dump_login(self, login: dict[str, str]) -> str:
        """A sign-in's cookie value."""
        return str(self.login.dumps(login))

    def load_login(self, value: str) -> dict[str, str] | None:
        """A sign-in's secrets, None unless the cookie is one of the last LOGIN_SECONDS."""
        data = self.loaded(self.login, value, LOGIN_SECONDS)
        if data is None or not all(isinstance(data.get(key), str) for key in ("state", "nonce", "verifier")):
            return None
        return {key: str(data[key]) for key in ("state", "nonce", "verifier")}

    @staticmethod
    def loaded(serializer: URLSafeTimedSerializer, value: str, seconds: int) -> dict[str, Any] | None:
        """A signed value's object when its signature holds and it is at most seconds old."""
        if not value or len(value) > 4096:
            return None
        try:
            data: Any = serializer.loads(value, max_age=seconds)
        except BadSignature, ValueError:
            return None
        return cast(dict[str, Any], data) if isinstance(data, dict) else None
