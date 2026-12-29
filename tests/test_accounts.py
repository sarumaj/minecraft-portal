"""The portal's own accounts (LOCAL_ACCOUNTS=1) against a fake authenticator: the admins' page
(make, invite, rename, disable, enable, revoke, remove), an invite's passkey registration, the
passkey sign-in, the session every mode takes (and drops once the account is disabled, its passkeys
revoked or it is removed: the policy snapshot's subject is the account's id and generation), the
checks a passkey must pass (origin, RP ID, type, challenge, user presence and verification,
signature, counter, user handle), the limits and the lockout, the roles (per server alone, never
an admin), the database, the settings, and the WebAuthn pieces themselves (CBOR, COSE, ECDSA's
known answers)."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring,too-many-lines

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import pathlib
import re
import secrets
import sqlite3
import stat
import urllib.parse
from typing import Any, cast

import pytest
from conftest import INSTANCES, NOW, SECRET, Portal, Reply, handle, make_config, routes_of, text
from test_lifecycle import running
from test_oidc import KEY_D, KEY_N, OIDC, PUBLIC, Issuer, client_of, cookies_of, session
from test_oidc import sign_in as oidc_sign_in

from minecraft_portal import app as portal
from minecraft_portal import control, engine, lifecycle, oidc, policy, servers, store, webauthn
from minecraft_portal.config import Config, ConfigError
from minecraft_portal.security import make_token

HOST = "mc.example.org"
FORM = {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin", "host": HOST}
CREATIVE = {"server": "creative", "instance": INSTANCES["creative"]}


# A fake authenticator: CBOR, COSE keys, ES256 (or RS256 with the fake issuer's key) signatures.


def cbor(value: Any) -> bytes:
    """The CBOR encoding of value (the subset WebAuthn uses)."""

    def head(major: int, argument: int) -> bytes:
        if argument < 24:
            return bytes([major << 5 | argument])
        for info, size in ((24, 1), (25, 2), (26, 4), (27, 8)):
            if argument < 1 << (8 * size):
                return bytes([major << 5 | info]) + argument.to_bytes(size, "big")
        raise ValueError(argument)

    if value is False or value is True or value is None:
        return bytes([{False: 0xF4, True: 0xF5, None: 0xF6}[value]])
    if isinstance(value, int):
        return head(0, value) if value >= 0 else head(1, -1 - value)
    if isinstance(value, bytes):
        return head(2, len(value)) + value
    if isinstance(value, str):
        return head(3, len(value.encode())) + value.encode()
    if isinstance(value, list):
        items = cast(list[Any], value)
        return head(4, len(items)) + b"".join(cbor(item) for item in items)
    assert isinstance(value, dict)
    found = cast(dict[Any, Any], value)
    return head(5, len(found)) + b"".join(cbor(key) + cbor(item) for key, item in found.items())


def b64(data: bytes) -> str:
    return oidc.b64encode(data)


def der(r: int, s: int) -> bytes:
    def integer(value: int) -> bytes:
        raw = value.to_bytes((value.bit_length() + 8) // 8, "big")
        return b"\x02" + bytes([len(raw)]) + raw

    body = integer(r) + integer(s)
    return b"\x30" + bytes([len(body)]) + body


def es256_sign(d: int, message: bytes) -> bytes:
    z = int.from_bytes(hashlib.sha256(message).digest(), "big")
    while True:
        k = secrets.randbelow(webauthn.N - 1) + 1
        point = webauthn.point_multiply(k, (webauthn.GX, webauthn.GY))
        assert point is not None
        r = point[0] % webauthn.N
        s = pow(k, -1, webauthn.N) * (z + r * d) % webauthn.N
        if r and s:
            return der(r, s)


@dataclasses.dataclass
class Authenticator:  # pylint: disable=too-many-instance-attributes  # an authenticator's state
    """A passkey: its credential id, key (ES256, or RS256), counter and what it reports; each test
    changes what it answers (origin, type, flags, RP ID)."""

    algorithm: int = webauthn.ES256
    credential: bytes = dataclasses.field(default_factory=lambda: secrets.token_bytes(32))
    d: int = dataclasses.field(default_factory=lambda: secrets.randbelow(webauthn.N - 1) + 1)
    count: int = 0
    step: int = 1
    origin: str = PUBLIC
    rp_id: str = HOST
    flags: int = webauthn.UP | webauthn.UV
    user_handle: bytes = b""
    client_changes: dict[str, Any] = dataclasses.field(default_factory=dict[str, Any])

    def cose(self) -> dict[int, Any]:
        if self.algorithm == webauthn.RS256:
            return {1: 3, 3: webauthn.RS256, -1: KEY_N.to_bytes(256, "big"), -2: b"\x01\x00\x01"}
        point = webauthn.point_multiply(self.d, (webauthn.GX, webauthn.GY))
        assert point is not None
        return {1: 2, 3: webauthn.ES256, -1: 1, -2: point[0].to_bytes(32, "big"), -3: point[1].to_bytes(32, "big")}

    def client_data(self, kind: str, challenge: str) -> bytes:
        data = {"type": kind, "challenge": challenge, "origin": self.origin, "crossOrigin": False}
        return json.dumps(data | self.client_changes).encode()

    def sign(self, message: bytes) -> bytes:
        if self.algorithm == webauthn.RS256:
            size = 256
            info = oidc.SHA256_INFO + hashlib.sha256(message).digest()
            encoded = b"\x00\x01" + b"\xff" * (size - len(info) - 3) + b"\x00" + info
            return pow(int.from_bytes(encoded, "big"), KEY_D, KEY_N).to_bytes(size, "big")
        return es256_sign(self.d, message)

    def create(self, challenge: str, user_handle: bytes) -> dict[str, str]:
        """navigator.credentials.create's answer, as the invite page's script posts it."""
        self.user_handle = user_handle
        rp_hash = hashlib.sha256(self.rp_id.encode()).digest()
        attested = bytes(16) + len(self.credential).to_bytes(2, "big") + self.credential + cbor(self.cose())
        auth = rp_hash + bytes([self.flags | webauthn.AT]) + self.count.to_bytes(4, "big") + attested
        attestation = cbor({"fmt": "none", "attStmt": {}, "authData": auth})
        return {
            "credential": b64(self.credential),
            "client_data": b64(self.client_data("webauthn.create", challenge)),
            "attestation": b64(attestation),
        }

    def get(self, challenge: str) -> dict[str, str]:
        """navigator.credentials.get's answer, as the sign-in page's script posts it."""
        self.count += self.step
        rp_hash = hashlib.sha256(self.rp_id.encode()).digest()
        auth = rp_hash + bytes([self.flags]) + self.count.to_bytes(4, "big")
        client_data = self.client_data("webauthn.get", challenge)
        return {
            "credential": b64(self.credential),
            "client_data": b64(client_data),
            "authenticator_data": b64(auth),
            "signature": b64(self.sign(auth + hashlib.sha256(client_data).digest())),
            "user_handle": b64(self.user_handle),
        }


# The site: every mode signing people in with the fake issuer and taking local accounts.


def local_app(root: pathlib.Path, mode: str, **changes: Any) -> Any:
    settings: dict[str, Any] = OIDC | {"local_accounts": True, "policy_file": root / "policy" / "grants.csv"}
    if mode == "view":
        settings |= {"portal_db": root / "db" / "portal.sqlite", "oidc_name": "Example ID"}
    return portal.create_app(make_config(root, mode, **(settings | changes)))


@pytest.fixture(name="issuer")
def fixture_issuer(site: Portal) -> Issuer:
    found = Issuer()
    (site.root / "db").mkdir()
    (site.root / "policy").mkdir()
    for mode in ("view", "decide", "packs", "imports", "control", "servers"):
        setattr(site, mode, local_app(site.root, mode))
    client_of(site).fetch = found.fetch
    return found


def database_of(site: Portal) -> store.Store:
    found = routes_of(site.view).database
    assert found is not None
    return found


def sign_in(site: Portal, issuer: Issuer) -> tuple[Any, str]:
    """The issuer's sign-in from the sign-in page's button (/signin/oidc)."""
    return oidc_sign_in(site, issuer, "/signin/oidc")


def admin(site: Portal, issuer: Issuer) -> str:
    issuer.claims = {"sub": "s-1", "preferred_username": "oscar", "groups": ["family", "maintainers"]}
    return sign_in(site, issuer)[1]


def challenge_of(reply: Reply) -> tuple[str, str]:
    """A passkey page's challenge (its form's data-challenge) and the ceremony's cookie."""
    found = re.search(r'data-challenge="([A-Za-z0-9_-]+)"', text(reply))
    assert found is not None and reply.status == 200, text(reply)
    return found.group(1), cookies_of(reply)[oidc.PASSKEY_COOKIE]


def post(app: Any, path: str, fields: Any, cookies: dict[str, str], now: float = NOW) -> Reply:
    jar = "; ".join(f"{name}={value}" for name, value in cookies.items())
    return handle(app, "POST", path, FORM | {"cookie": jar}, urllib.parse.urlencode(fields).encode(), now)


def manage(
    site: Portal, cookie: str, now: float = NOW, extra: list[tuple[str, str]] | None = None, **fields: str
) -> Reply:
    """An admin's form on the accounts page (oscar's token)."""
    form = [*({"token": make_token(SECRET, "accounts", "oscar", now)} | fields).items(), *(extra or [])]
    return post(site.view, "/accounts", form, {oidc.SESSION_COOKIE: cookie}, now)


def make_friend(
    site: Portal, issuer: Issuer, name: str = "Sam", plays: tuple[str, ...] = ("creative",)
) -> tuple[str, str, str]:
    """A new local account by oscar (a player on plays): its id, the invite's token, oscar's session."""
    cookie = admin(site, issuer)
    reply = manage(site, cookie, extra=[("server", server) for server in plays], action="create", name=name)
    assert reply.status == 200, text(reply)
    found = re.search(r'value="https://mc\.example\.org/invite\?t=([A-Za-z0-9_-]{43})"', text(reply))
    assert found is not None
    account = next(item for item in database_of(site).accounts() if item.name == name)
    return account.id, found.group(1), cookie


def register(site: Portal, token: str, key: Authenticator, now: float = NOW) -> Reply:
    page = handle(site.view, "GET", f"/invite?t={token}", {"host": HOST}, now=now)
    challenge, ceremony = challenge_of(page)
    found = re.search(r'data-user-id="([A-Za-z0-9_-]+)"', text(page))
    assert found is not None
    fields = {"t": token} | key.create(challenge, oidc.b64decode(found.group(1)))
    return post(site.view, "/invite", fields, {oidc.PASSKEY_COOKIE: ceremony}, now)


def passkey_sign_in(site: Portal, key: Authenticator, now: float = NOW) -> Reply:
    challenge, ceremony = challenge_of(handle(site.view, "GET", "/signin", {"host": HOST}, now=now))
    return post(site.view, "/signin/passkey", key.get(challenge), {oidc.PASSKEY_COOKIE: ceremony}, now)


def friend_session(site: Portal, issuer: Issuer, name: str = "Sam") -> tuple[str, str, Authenticator]:
    """A friend made (a player on creative), registered and signed in: id, session, authenticator."""
    account_id, token, _ = make_friend(site, issuer, name)
    key = Authenticator()
    reply = register(site, token, key)
    assert reply.status == 303 and reply.headers["location"] == "/profile?m=passkey_ready"
    return account_id, cookies_of(reply)[oidc.SESSION_COOKIE], key


# The admins' page.


def test_an_admin_makes_a_friend_and_gets_the_invite_link_once(site: Portal, issuer: Issuer) -> None:
    account_id, token, cookie = make_friend(site, issuer, "Sam Smith")
    assert store.ACCOUNT_ID.fullmatch(account_id) and account_id.startswith("local.sam-smith-")
    [account] = database_of(site).accounts()
    assert account.created_by == "oscar" and account.passkeys == 0 and account.invite_expires > NOW
    raw = (site.root / "db" / "portal.sqlite").read_bytes()
    assert token.encode() not in raw and hashlib.sha256(token.encode()).hexdigest().encode() in raw
    assert stat.S_IMODE(os.stat(site.root / "db" / "portal.sqlite").st_mode) == 0o640
    shown = text(handle(site.view, "GET", "/accounts", session(cookie)))
    assert "Sam Smith" in shown and account_id in shown and token not in shown and "never signed in" in shown
    assert 'href="/accounts"' in text(handle(site.view, "GET", "/servers", session(cookie)))
    # The player's role on the server chosen, in the same transaction, under the account's generation.
    snapshot = (site.root / "policy" / "grants.csv").read_text()
    assert f"g, u:{account_id}:0, player, creative:{INSTANCES['creative']}" in snapshot
    assert "Sam" not in snapshot and "oscar" not in snapshot


def test_only_admins_reach_the_accounts_page(site: Portal, issuer: Issuer) -> None:
    _, player = sign_in(site, issuer)
    assert handle(site.view, "GET", "/accounts", session(player)).status == 403
    form = {"token": make_token(SECRET, "accounts", "lena", NOW), "action": "create", "name": "X"}
    assert post(site.view, "/accounts", form, {oidc.SESSION_COOKIE: player}).status == 403
    assert 'href="/accounts"' not in text(handle(site.view, "GET", "/servers", session(player)))
    # A local account, not even with people.json naming it a maintainer.
    account_id, friend, _ = friend_session(site, issuer)
    people = {"oscar": {"groups": ["family", "maintainers"]}, account_id: {"groups": ["maintainers", "family"]}}
    (site.root / "people" / "people.json").write_text(json.dumps({"v": 1, "people": people}))
    for path in ("/accounts", "/new", "/deleted", "/roles"):
        assert handle(site.view, "GET", path, session(friend)).status == 403, path


def test_the_admins_form_needs_its_token_and_the_page(site: Portal, issuer: Issuer) -> None:
    cookie = admin(site, issuer)
    reply = manage(site, cookie, token="0.bad", action="create", name="Sam")
    assert reply.headers["location"] == "/accounts?m=token" and not database_of(site).accounts()
    form = {"token": make_token(SECRET, "accounts", "oscar", NOW), "action": "create", "name": "Sam"}
    headers = FORM | {"sec-fetch-site": "cross-site", "cookie": f"{oidc.SESSION_COOKIE}={cookie}"}
    assert handle(site.view, "POST", "/accounts", headers, urllib.parse.urlencode(form).encode()).status == 403
    assert manage(site, cookie, action="explode", account="x").headers["location"] == "/accounts?m=account_unknown"
    assert manage(site, cookie, action="rename", account="oscar").headers["location"] == "/accounts?m=account_unknown"
    assert manage(site, cookie, action="create", name=" \t").headers["location"] == "/accounts?m=account_name"
    assert manage(site, cookie, action="create", name="a\u202eb").headers["location"] == "/accounts?m=account_name"
    read_only = local_app(site.root, "view", read_only=True)
    assert post(read_only, "/accounts", form, {oidc.SESSION_COOKIE: cookie}).headers["location"] == (
        "/accounts?m=read_only"
    )
    assert not database_of(site).accounts()


def test_rename_disable_enable_revoke_and_remove(site: Portal, issuer: Issuer) -> None:
    account_id, friend, key = friend_session(site, issuer)
    cookie = admin(site, issuer)
    assert manage(site, cookie, action="rename", account=account_id, name="Samantha").status == 303
    assert "Signed in as Samantha" in text(handle(site.view, "GET", "/servers", session(friend)))
    assert manage(site, cookie, action="disable", account=account_id).headers["location"] == (
        "/accounts?m=account_disable"
    )
    assert handle(site.view, "GET", "/servers", session(friend)).headers["location"] == "/signin"
    assert account_id not in (site.root / "policy" / "grants.csv").read_text()
    assert passkey_sign_in(site, key).headers["location"] == "/signin?m=passkey_failed"
    assert manage(site, cookie, action="enable", account=account_id).status == 303
    # The old session stays ended; a new sign-in works.
    assert handle(site.view, "GET", "/servers", session(friend)).headers["location"] == "/signin"
    friend = cookies_of(passkey_sign_in(site, key))[oidc.SESSION_COOKIE]
    assert handle(site.view, "GET", "/servers", session(friend)).status == 200
    assert manage(site, cookie, action="revoke_passkeys", account=account_id).status == 303
    assert database_of(site).accounts()[0].passkeys == 0
    assert handle(site.view, "GET", "/servers", session(friend)).headers["location"] == "/signin"
    assert passkey_sign_in(site, key).headers["location"] == "/signin?m=passkey_failed"
    assert manage(site, cookie, action="remove", account=account_id).headers["location"] == (
        "/accounts?m=account_remove"
    )
    assert not database_of(site).accounts() and not [found for found, _, _ in database_of(site).grants()]
    assert manage(site, cookie, action="remove", account=account_id).headers["location"] == (
        "/accounts?m=account_unknown"
    )


def test_a_new_invite_replaces_the_old_and_a_revoked_one_holds_no_more(site: Portal, issuer: Issuer) -> None:
    account_id, first, cookie = make_friend(site, issuer)
    reply = manage(site, cookie, action="invite", account=account_id)
    second = re.search(r"invite\?t=([A-Za-z0-9_-]{43})", text(reply))
    assert second is not None and second.group(1) != first
    assert handle(site.view, "GET", f"/invite?t={first}", {"host": HOST}).status == 404
    assert handle(site.view, "GET", f"/invite?t={second.group(1)}", {"host": HOST}).status == 200
    assert manage(site, cookie, action="revoke_invite", account=account_id).status == 303
    assert "does not work" in text(handle(site.view, "GET", f"/invite?t={second.group(1)}", {"host": HOST}))


# An invite's passkey registration.


def test_an_invite_registers_a_passkey_and_signs_the_friend_in(site: Portal, issuer: Issuer) -> None:
    account_id, token, _ = make_friend(site, issuer)
    page = handle(site.view, "GET", f"/invite?t={token}", {"host": HOST})
    assert "Welcome, Sam" in text(page) and '<script src="/static/passkey.js" defer>' in text(page)
    [ceremony] = [c for c in page.headers.getlist("Set-Cookie") if c.startswith(oidc.PASSKEY_COOKIE)]
    assert all(part in ceremony for part in ("Secure", "HttpOnly", "SameSite=Lax", "Path=/", "Max-Age=300"))
    key = Authenticator()
    reply = register(site, token, key)
    assert reply.status == 303 and reply.headers["location"] == "/profile?m=passkey_ready"
    cookie = cookies_of(reply)[oidc.SESSION_COOKIE]
    shown = text(handle(site.view, "GET", "/profile?m=passkey_ready", session(cookie)))
    assert "Your passkey is made" in shown and f"<code>{account_id}</code>" in shown and "Signed in as Sam" in shown
    [account] = database_of(site).accounts()
    assert account.passkeys == 1 and account.invite_expires == 0 and account.last_sign_in == NOW
    assert database_of(site).credential_of(b64(key.credential)) is not None
    assert handle(site.view, "GET", f"/invite?t={token}", {"host": HOST}).status == 404
    script = handle(site.view, "GET", "/static/passkey.js", {"host": HOST})
    assert script.status == 200 and script.headers["content-type"].startswith("text/javascript")


def test_a_reinvite_replaces_the_lost_passkey(site: Portal, issuer: Issuer) -> None:
    account_id, old_session, old_key = friend_session(site, issuer)
    cookie = admin(site, issuer)
    found = re.search(r"invite\?t=([A-Za-z0-9_-]{43})", text(manage(site, cookie, action="invite", account=account_id)))
    assert found is not None
    assert "replaces the ones you had" in text(handle(site.view, "GET", f"/invite?t={found.group(1)}", {"host": HOST}))
    new_key = Authenticator(algorithm=webauthn.RS256)
    assert register(site, found.group(1), new_key).status == 303
    assert database_of(site).credential_of(b64(old_key.credential)) is None
    assert handle(site.view, "GET", "/servers", session(old_session)).headers["location"] == "/signin"
    assert passkey_sign_in(site, old_key).headers["location"] == "/signin?m=passkey_failed"
    assert passkey_sign_in(site, new_key).headers["location"] == "/servers"


@pytest.mark.parametrize(
    "change",
    [
        {"origin": "https://evil.example.org"},
        {"rp_id": "evil.example.org"},
        {"flags": webauthn.UP},
        {"flags": webauthn.UV},
        {"client_changes": {"type": "webauthn.get"}},
        {"client_changes": {"challenge": "another"}},
        {"client_changes": {"crossOrigin": True}},
    ],
)
def test_a_registration_not_as_it_should_be_keeps_nothing(
    site: Portal, issuer: Issuer, change: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    _, token, _ = make_friend(site, issuer)
    reply = register(site, token, Authenticator(**change))
    assert reply.headers["location"] == f"/invite?t={token}&m=passkey_failed"
    assert oidc.SESSION_COOKIE not in cookies_of(reply)
    [account] = database_of(site).accounts()
    assert account.passkeys == 0 and account.invite_expires > 0
    assert "passkey registration refused" in capsys.readouterr().err


def test_a_registration_needs_its_own_ceremony(site: Portal, issuer: Issuer) -> None:
    _, token, _ = make_friend(site, issuer)
    page = handle(site.view, "GET", f"/invite?t={token}", {"host": HOST})
    challenge, ceremony = challenge_of(page)
    key = Authenticator()
    fields = {"t": token} | key.create(challenge, b"h" * 16)
    # Without the cookie, with the sign-in's, with a token not of the cookie's invite, a credential id
    # that is not the authenticator data's: nothing.
    assert post(site.view, "/invite", fields, {}).headers["location"].endswith("&m=passkey_expired")
    wrong = {oidc.PASSKEY_COOKIE: challenge_of(handle(site.view, "GET", "/signin", {"host": HOST}))[1]}
    assert post(site.view, "/invite", fields, wrong).headers["location"].endswith("&m=passkey_expired")
    assert post(site.view, "/invite", fields | {"t": "x"}, {oidc.PASSKEY_COOKIE: ceremony}).status == 404
    challenge, ceremony = challenge_of(handle(site.view, "GET", f"/invite?t={token}", {"host": HOST}))
    fields = {"t": token} | key.create(challenge, b"h" * 16) | {"credential": b64(b"x" * 32)}
    assert (
        post(site.view, "/invite", fields, {oidc.PASSKEY_COOKIE: ceremony})
        .headers["location"]
        .endswith("&m=passkey_failed")
    )
    # A ceremony's challenge is taken once.
    challenge, ceremony = challenge_of(handle(site.view, "GET", f"/invite?t={token}", {"host": HOST}))
    fields = {"t": token} | key.create(challenge, b"h" * 16)
    assert post(site.view, "/invite", fields, {oidc.PASSKEY_COOKIE: ceremony}).status == 303
    assert (
        post(site.view, "/invite", fields, {oidc.PASSKEY_COOKIE: ceremony})
        .headers["location"]
        .endswith("&m=passkey_expired")
    )


def test_a_passkey_another_account_has_is_refused(site: Portal, issuer: Issuer) -> None:
    _, _, key = friend_session(site, issuer, "Sam")
    _, token, _ = make_friend(site, issuer, "Kim")
    reply = register(site, token, Authenticator(credential=key.credential))
    assert reply.headers["location"] == f"/invite?t={token}&m=passkey_taken"


def test_an_expired_or_unknown_invite_is_refused(site: Portal, issuer: Issuer) -> None:
    _, token, _ = make_friend(site, issuer)
    later = NOW + store.INVITE_DAYS * 86400 + 1
    assert handle(site.view, "GET", f"/invite?t={token}", {"host": HOST}, now=later).status == 404
    for target in ("/invite", "/invite?t=short", f"/invite?t={secrets.token_urlsafe(32)}"):
        assert handle(site.view, "GET", target, {"host": HOST}).status == 404
    # Expired between the page and the post: refused in the transaction.
    page = handle(site.view, "GET", f"/invite?t={token}", {"host": HOST}, now=later - 10)
    challenge, ceremony = challenge_of(page)
    fields = {"t": token} | Authenticator().create(challenge, b"h" * 16)
    assert post(site.view, "/invite", fields, {oidc.PASSKEY_COOKIE: ceremony}, now=later).status == 404


def test_invite_pages_are_limited_per_client(site: Portal, issuer: Issuer) -> None:
    del issuer
    for _ in range(portal.INVITE_PER_MINUTE):
        assert handle(site.view, "GET", "/invite?t=x", {"host": HOST, "x-real-ip": "192.0.2.7"}).status == 404
    assert handle(site.view, "GET", "/invite?t=x", {"host": HOST, "x-real-ip": "192.0.2.7"}).status == 429
    assert handle(site.view, "GET", "/invite?t=x", {"host": HOST, "x-real-ip": "192.0.2.8"}).status == 404


# The passkey sign-in.


def test_the_sign_in_page_offers_the_issuer_and_a_passkey(site: Portal, issuer: Issuer) -> None:
    del issuer
    shown = text(handle(site.view, "GET", "/signin", {"host": HOST}))
    assert "Sign in with Example ID" in shown and 'href="/signin/oidc"' in shown
    assert 'action="/signin/passkey"' in shown and 'data-passkey="sign-in"' in shown
    start = handle(site.view, "GET", "/signin/oidc", {"host": HOST})
    assert start.headers["location"].startswith("https://id.example.org/authorize?")


def signin_buttons(shown: str) -> list[str]:
    """The sign-in page's buttons and button links (class signin-button), each as its whole element."""
    return re.findall(r'<(?:a|button)\b[^>]*class="[^"]*\bsignin-button\b[^"]*"[^>]*>.*?</(?:a|button)>', shown, re.S)


def test_every_way_to_sign_in_is_the_same_button_with_a_decorative_icon(site: Portal, issuer: Issuer) -> None:
    del issuer
    shown = text(handle(site.view, "GET", "/signin", {"host": HOST}))
    buttons = signin_buttons(shown)
    assert len(buttons) == 3 and 'class="button go signin-button" href="/signin/oidc"' in buttons[0]
    assert "i-signin" in buttons[0] and "data-passkey-start" in buttons[1] and "i-lock" in buttons[2]
    for button in buttons:
        assert re.search(r'<svg [^>]*aria-hidden="true"', button) and re.search(r"<span>[^<]+</span>", button)
    assert "provider-" not in shown and "mark-discord" not in shown and "/auth/" not in shown
    assert 'action="/signin/email"' not in shown
    site.view = local_app(site.root, "view", smtp_host="smtp.example.org", smtp_from="portal@example.org")
    mailed = signin_buttons(text(handle(site.view, "GET", "/signin", {"host": HOST})))
    assert len(mailed) == 4 and "i-mail" in mailed[3] and "Mail me a sign-in link" in mailed[3]


# pylint: disable-next=too-many-locals  # a form per mode
def test_a_passkey_signs_its_friend_in_and_every_mode_takes_the_session(site: Portal, issuer: Issuer) -> None:
    account_id, _, key = friend_session(site, issuer)
    reply = passkey_sign_in(site, key)
    assert reply.status == 303 and reply.headers["location"] == "/servers"
    cookie = cookies_of(reply)[oidc.SESSION_COOKIE]
    assert cookies_of(reply)[oidc.PASSKEY_COOKIE] == ""
    shown = text(handle(site.view, "GET", "/servers", session(cookie)))
    assert "Signed in as Sam" in shown and "/s/creative/" in shown and '<a href="/s/main/">' not in shown
    # A manager of creative by a grant: every writer takes the session, by the policy snapshot.
    database_of(site).grant(policy.Grant(account_id, "manager", **CREATIVE), "oscar", NOW)
    jar = {oidc.SESSION_COOKIE: cookie}
    status: dict[str, Any] = {
        "servers": {"creative": {"server": {"state": "online", "players": [], "updated": "2026-12-14T10:00:00Z"}}}
    }
    (site.root / "control-status" / "status.json").write_text(json.dumps(status))
    stop = CREATIVE | {"token": make_token(SECRET, "server", account_id, NOW)}
    assert (
        post(site.control, "/server/stop", stop, jar).headers["location"].split("&c=")[0] == "/s/creative/?m=stop_asked"
    )
    assert [r["by"] for r in control.list_requests(site.root / "control")] == [account_id]
    title = CREATIVE | {"token": make_token(SECRET, "servers-title", account_id, NOW), "title": "Sams"}
    assert (
        post(site.servers, "/servers/title", title, jar).headers["location"].startswith("/s/creative/access?m=title_")
    )
    assert [r["by"] for r in lifecycle.list_requests(site.root / "server-requests")] == [account_id]
    decide = CREATIVE | {"token": make_token(SECRET, "decide", account_id, NOW), "id": "0" * 16, "name": "Steve"}
    assert post(site.decide, "/join/decide", decide | {"action": "approve"}, jar).status == 303
    ask = CREATIVE | {"token": make_token(SECRET, "request", account_id, NOW), "kind": "self", "name": "SamPlays"}
    assert post(site.view, "/join", ask, jar).headers["location"] == "/s/creative/join?m=requested"
    # The owners' writers know the person and refuse them.
    for app, path, purpose in (
        (site.packs, "/packs/delete", "packs"),
        (site.imports, "/import/cancel", "import-cancel"),
    ):
        answer = post(app, path, CREATIVE | {"token": make_token(SECRET, purpose, account_id, NOW), "name": "x"}, jar)
        assert answer.status == 403 and "cannot be used here" not in text(answer), path
    # Nothing on main: no role there.
    main = {"server": "main", "instance": INSTANCES["main"], "token": make_token(SECRET, "server", account_id, NOW)}
    assert post(site.control, "/server/stop", main, jar).status == 403


def test_a_stale_session_is_refused_in_every_mode(site: Portal, issuer: Issuer) -> None:
    account_id, cookie, _ = friend_session(site, issuer)
    database_of(site).grant(policy.Grant(account_id, "manager", **CREATIVE), "oscar", NOW)
    jar = {oidc.SESSION_COOKIE: cookie}
    stop = CREATIVE | {"token": make_token(SECRET, "server", account_id, NOW)}
    (site.root / "control-status" / "status.json").write_text(
        json.dumps(
            {"servers": {"creative": {"server": {"state": "online", "players": [], "updated": "2026-12-14T10:00:00Z"}}}}
        )
    )
    assert post(site.control, "/server/stop", stop, jar).status == 303
    # The passkeys revoked (the account enabled): the session's generation holds no grant any more.
    database_of(site).revoke_credentials(account_id)
    for app, path, purpose in (
        (site.view, "/join", "request"),
        (site.decide, "/join/decide", "decide"),
        (site.packs, "/packs/delete", "packs"),
        (site.imports, "/import/cancel", "import-cancel"),
        (site.control, "/server/stop", "server"),
        (site.servers, "/servers/title", "servers-title"),
    ):
        answer = post(app, path, CREATIVE | {"token": make_token(SECRET, purpose, account_id, NOW)}, jar)
        assert answer.status == 403, path
    assert len(control.list_requests(site.root / "control")) == 1
    sessions = routes_of(site.view).sessions
    assert sessions is not None
    forged = oidc.Sessions(b"another-secret-0123456789abcdef!!", 12).dump_local(account_id, 2)
    assert handle(site.view, "GET", "/servers", session(forged)).headers["location"] == "/signin"
    assert sessions.load_session(cookie) is None and sessions.load_local(cookie) == (account_id, 1, NOW)


@pytest.mark.parametrize(
    "change",
    [
        {"origin": "https://evil.example.org"},
        {"rp_id": "evil.example.org"},
        {"flags": webauthn.UP},
        {"client_changes": {"type": "webauthn.create"}},
        {"client_changes": {"challenge": "another"}},
        {"step": 0, "count": 1},
    ],
)
def test_an_assertion_not_as_it_should_be_signs_nobody_in(
    site: Portal, issuer: Issuer, change: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    _, _, key = friend_session(site, issuer)
    if "count" in change:
        assert passkey_sign_in(site, key).status == 303
    for name, value in change.items():
        setattr(key, name, value)
    reply = passkey_sign_in(site, key)
    assert reply.headers["location"] == "/signin?m=passkey_failed" and oidc.SESSION_COOKIE not in cookies_of(reply)
    assert "passkey sign-in refused" in capsys.readouterr().err


def test_a_counter_that_does_not_grow_is_a_clone(site: Portal, issuer: Issuer) -> None:
    _, _, key = friend_session(site, issuer)
    key.count = 10
    assert passkey_sign_in(site, key).status == 303
    key.count = 3
    assert passkey_sign_in(site, key).headers["location"] == "/signin?m=passkey_failed"
    # Authenticators that keep no counter (always 0) sign in each time.
    _, _, quiet = friend_session(site, issuer, "Kim")
    quiet.step = 0
    for _ in range(3):
        assert passkey_sign_in(site, quiet).headers["location"] == "/servers"


def test_a_signature_or_user_handle_not_the_accounts_signs_nobody_in(site: Portal, issuer: Issuer) -> None:
    _, _, key = friend_session(site, issuer)
    challenge, ceremony = challenge_of(handle(site.view, "GET", "/signin", {"host": HOST}))
    forged = key.get(challenge) | {"signature": b64(es256_sign(key.d + 1, b"x"))}
    assert post(site.view, "/signin/passkey", forged, {oidc.PASSKEY_COOKIE: ceremony}).headers["location"] == (
        "/signin?m=passkey_failed"
    )
    challenge, ceremony = challenge_of(handle(site.view, "GET", "/signin", {"host": HOST}))
    fields = key.get(challenge) | {"user_handle": b64(b"another-handle!!")}
    assert post(site.view, "/signin/passkey", fields, {oidc.PASSKEY_COOKIE: ceremony}).headers["location"] == (
        "/signin?m=passkey_failed"
    )
    # A credential nobody has, a form not whole, a challenge used twice, none at all.
    assert passkey_sign_in(site, Authenticator()).headers["location"] == "/signin?m=passkey_failed"
    challenge, ceremony = challenge_of(handle(site.view, "GET", "/signin", {"host": HOST}))
    fields = key.get(challenge)
    broken = post(site.view, "/signin/passkey", fields | {"signature": "$"}, {oidc.PASSKEY_COOKIE: ceremony})
    assert broken.headers["location"] == "/signin?m=passkey_failed"
    assert post(site.view, "/signin/passkey", fields, {oidc.PASSKEY_COOKIE: ceremony}).headers["location"] == (
        "/signin?m=passkey_expired"
    )
    assert post(site.view, "/signin/passkey", fields, {}).headers["location"] == "/signin?m=passkey_expired"


def test_failed_sign_ins_lock_the_account_a_while_for_that_client(site: Portal, issuer: Issuer) -> None:
    _, _, key = friend_session(site, issuer)
    for count in range(portal.LOCK_FAILURES):
        challenge, ceremony = challenge_of(handle(site.view, "GET", "/signin", {"host": HOST}, now=NOW + count))
        fields = key.get(challenge) | {"user_handle": b64(b"another-handle!!")}
        reply = post(site.view, "/signin/passkey", fields, {oidc.PASSKEY_COOKIE: ceremony}, NOW + count)
        assert reply.headers["location"] == "/signin?m=passkey_failed"
    # Locked, with the answer every failure gets; another client is not.
    assert passkey_sign_in(site, key, now=NOW + 60).headers["location"] == "/signin?m=passkey_failed"
    challenge, ceremony = challenge_of(handle(site.view, "GET", "/signin", {"host": HOST}, now=NOW + 61))
    headers = FORM | {"x-real-ip": "192.0.2.9", "cookie": f"{oidc.PASSKEY_COOKIE}={ceremony}"}
    body = urllib.parse.urlencode(key.get(challenge)).encode()
    assert handle(site.view, "POST", "/signin/passkey", headers, body, NOW + 61).headers["location"] == "/servers"
    assert passkey_sign_in(site, key, now=NOW + portal.LOCK_SECONDS + 1).headers["location"] == "/servers"


# The second review's cases.


def test_an_rsa_key_too_large_is_refused() -> None:
    big = {1: 3, 3: webauthn.RS256, -1: (1 << 4100 | 1).to_bytes(513, "big"), -2: b"\x01\x00\x01"}
    with pytest.raises(webauthn.PasskeyRefused, match="too large"):
        webauthn.cose_key(big)
    huge_e = {1: 3, 3: webauthn.RS256, -1: KEY_N.to_bytes(256, "big"), -2: (1 << 40 | 1).to_bytes(6, "big")}
    with pytest.raises(webauthn.PasskeyRefused, match="exponent"):
        webauthn.cose_key(huge_e)
    assert not webauthn.signature_valid({"alg": webauthn.RS256, "n": b64(b"\xff" * 600), "e": "AQAB"}, b"x", b"y")


def test_revoking_or_disabling_takes_the_invite_too(site: Portal, issuer: Issuer) -> None:
    account_id, token, cookie = make_friend(site, issuer)
    manage(site, cookie, action="revoke_passkeys", account=account_id)
    assert handle(site.view, "GET", f"/invite?t={token}", {"host": HOST}).status == 404
    found = re.search(r"invite\?t=([A-Za-z0-9_-]{43})", text(manage(site, cookie, action="invite", account=account_id)))
    assert found is not None
    manage(site, cookie, action="disable", account=account_id)
    manage(site, cookie, action="enable", account=account_id)
    assert handle(site.view, "GET", f"/invite?t={found.group(1)}", {"host": HOST}).status == 404


def test_a_challenge_is_taken_once_also_across_a_restart(site: Portal, issuer: Issuer) -> None:
    _, _, key = friend_session(site, issuer)
    key.step = 0
    challenge, ceremony = challenge_of(handle(site.view, "GET", "/signin", {"host": HOST}))
    fields = key.get(challenge)
    assert post(site.view, "/signin/passkey", fields, {oidc.PASSKEY_COOKIE: ceremony}).headers["location"] == "/servers"
    restarted = local_app(site.root, "view")
    assert post(restarted, "/signin/passkey", fields, {oidc.PASSKEY_COOKIE: ceremony}).headers["location"] == (
        "/signin?m=passkey_expired"
    )


def test_a_sign_in_checked_before_a_revocation_is_not_recorded(site: Portal, issuer: Issuer) -> None:
    account_id, _, key = friend_session(site, issuer)
    database = database_of(site)
    found = database.credential_of(b64(key.credential))
    assert found is not None
    account, stored_key, _ = found
    database.revoke_credentials(account_id)
    with pytest.raises(store.StoreRefused, match="passkey_unknown"):
        database.signed_in(account_id, b64(key.credential), 5, NOW, generation=account.generation, key=stored_key)


def test_passkey_sign_ins_are_limited_per_client(site: Portal, issuer: Issuer) -> None:
    del issuer
    challenge, ceremony = challenge_of(handle(site.view, "GET", "/signin", {"host": HOST}))
    fields = Authenticator().get(challenge)
    for _ in range(portal.PASSKEY_PER_MINUTE):
        assert post(site.view, "/signin/passkey", fields, {oidc.PASSKEY_COOKIE: ceremony}).status == 303
    assert post(site.view, "/signin/passkey", fields, {oidc.PASSKEY_COOKIE: ceremony}).status == 429


def test_a_passkey_form_from_another_site_is_refused(site: Portal, issuer: Issuer) -> None:
    del issuer
    headers = FORM | {"sec-fetch-site": "cross-site"}
    assert handle(site.view, "POST", "/signin/passkey", headers, b"credential=x").status == 403
    assert handle(site.view, "POST", "/invite", headers, b"t=x").status == 403


def test_a_local_session_signs_out_at_the_portal(site: Portal, issuer: Issuer) -> None:
    account_id, cookie, _ = friend_session(site, issuer)
    form = {"token": make_token(SECRET, "sign-out", account_id, NOW)}
    reply = post(site.view, "/signout", form, {oidc.SESSION_COOKIE: cookie})
    assert reply.headers["location"] == f"{PUBLIC}/" and cookies_of(reply)[oidc.SESSION_COOKIE] == ""


def test_the_issuer_may_not_give_a_local_accounts_name(site: Portal, issuer: Issuer) -> None:
    issuer.claims = {"sub": "s-1", "preferred_username": "local.sam-abcdef", "groups": ["family", "maintainers"]}
    reply, cookie = sign_in(site, issuer)
    assert reply.status == 403 and not cookie
    sessions = routes_of(site.view).sessions
    assert sessions is not None
    forged = sessions.dump_session(oidc.Person("local.sam-abcdef", frozenset({"maintainers"}), "", ""), "")
    assert handle(site.view, "GET", "/servers", session(forged)).headers["location"] == "/signin"


def test_local_sessions_count_nowhere_without_local_accounts(site: Portal, issuer: Issuer) -> None:
    _, cookie, _ = friend_session(site, issuer)
    plain_oidc = portal.create_app(make_config(site.root, "view", **OIDC))
    assert handle(plain_oidc, "GET", "/servers", session(cookie)).headers["location"] == "/signin"
    proxy = portal.create_app(make_config(site.root, "view"))
    assert handle(proxy, "GET", "/servers", session(cookie)).status == 403
    for path in ("/invite?t=x", "/signin/oidc", "/static/passkey.js", "/accounts"):
        assert handle(proxy, "GET", path, {"host": HOST}).status in (403, 404), path


def test_roles_for_local_accounts_are_per_server_alone(site: Portal, issuer: Issuer) -> None:
    account_id, friend, _ = friend_session(site, issuer)
    cookie = admin(site, issuer)
    shown = text(handle(site.view, "GET", "/s/creative/access", session(cookie)))
    assert f'<option value="{account_id}">Sam ({account_id})</option>' in shown
    role = {"token": make_token(SECRET, "roles", "oscar", NOW), "person": account_id}
    reply = post(site.view, "/roles/grant", role | CREATIVE | {"role": "manager"}, {oidc.SESSION_COOKIE: cookie})
    assert reply.headers["location"] == "/s/creative/access?m=role_granted"
    reply = post(site.view, "/roles/grant", role | {"server": "", "role": "viewer"}, {oidc.SESSION_COOKIE: cookie})
    assert reply.headers["location"] == "/roles?m=role_refused"
    # A global grant written by hand counts for nothing for a local account.
    database_of(site).change(
        lambda db: db.execute("INSERT INTO grants VALUES (?, 'player', '', '', 'oscar', 0)", (account_id,))
    )
    assert handle(site.view, "GET", "/s/main/", session(friend)).status == 403
    database_of(site).set_disabled(account_id, True)
    assert f'<option value="{account_id}"' not in text(handle(site.view, "GET", "/s/creative/access", session(cookie)))


def test_a_local_owner_grants_and_revokes_on_their_server(site: Portal, issuer: Issuer) -> None:
    account_id, friend, _ = friend_session(site, issuer)
    cookie = admin(site, issuer)
    role = {"token": make_token(SECRET, "roles", "oscar", NOW), "person": account_id}
    reply = post(site.view, "/roles/grant", role | CREATIVE | {"role": "owner"}, {oidc.SESSION_COOKIE: cookie})
    assert reply.headers["location"] == "/s/creative/access?m=role_granted"
    # The owner's right is read again in the change's transaction by the account's id (the grants'
    # subject in the database), not the session's "<id>:<generation>" (the snapshot's).
    own = {"token": make_token(SECRET, "roles", account_id, NOW), "person": "milo", "role": "viewer"}
    reply = post(site.view, "/roles/grant", own | CREATIVE, {oidc.SESSION_COOKIE: friend})
    assert reply.headers["location"] == "/s/creative/access?m=role_granted"
    reply = post(site.view, "/roles/revoke", own | CREATIVE, {oidc.SESSION_COOKIE: friend})
    assert reply.headers["location"] == "/s/creative/access?m=role_revoked"
    # Not on a server they do not own.
    main = {"server": "main", "instance": INSTANCES["main"]}
    reply = post(site.view, "/roles/grant", own | main, {oidc.SESSION_COOKIE: friend})
    assert reply.status == 403 or reply.headers["location"].endswith("m=role_refused")


def test_a_friends_request_carries_their_address_once_verified(site: Portal, issuer: Issuer) -> None:
    """The host mails a friend once approved at the address in the request (requests.json), so it
    never reads the portal's database: an address not verified yet is left out."""
    account_id, friend, _ = friend_session(site, issuer)
    database = database_of(site)

    def ask(name: str, kind: str = "friend") -> dict[str, Any]:
        form = CREATIVE | {"token": make_token(SECRET, "request", account_id, NOW), "name": name, "kind": kind}
        reply = post(site.view, "/join", form, {oidc.SESSION_COOKIE: friend})
        assert reply.headers["location"] == "/s/creative/join?m=requested", text(reply)
        written = json.loads(
            portal.paths_of(routes_of(site.view).config, "creative").requests.read_text(encoding="utf-8")
        )
        return cast(dict[str, Any], written[-1])

    first = ask("Nobody_1")
    assert (first["requested_by"], first["requested_by_email"], first["requested_by_email_verified"]) == (
        account_id,
        "",
        False,
    )
    database.set_email(account_id, "sam@example.org")
    assert ask("Nobody_2")["requested_by_email"] == ""
    database.change(lambda db: db.execute("UPDATE accounts SET email_verified = 1 WHERE id = ?", (account_id,)))
    last = ask("Nobody_3")
    assert (last["requested_by_email"], last["requested_by_email_verified"]) == ("sam@example.org", True)
    # Any address the account keeps (the crash mails' stricter form aside), for oneself too.
    database.set_email(account_id, "sam@example.xn--p1ai")
    database.change(lambda db: db.execute("UPDATE accounts SET email_verified = 1 WHERE id = ?", (account_id,)))
    assert ask("Nobody_4", "self")["requested_by_email"] == "sam@example.xn--p1ai"


def test_a_local_account_never_stops_the_host_managed_server(site: Portal, issuer: Issuer) -> None:
    account_id, friend, _ = friend_session(site, issuer)
    cookie = admin(site, issuer)
    role = {"token": make_token(SECRET, "roles", "oscar", NOW), "person": account_id, "role": "manager"}
    assert post(site.view, "/roles/grant", role | CREATIVE, {oidc.SESSION_COOKIE: cookie}).status == 303
    # main runs, empty for long: anyone of the family may stop it for another, never a friend.
    running(site, 0, 30)
    replace = CREATIVE | {"replace_server": "main", "replace_instance": INSTANCES["main"]}
    shown = text(handle(site.view, "GET", "/s/creative/", session(friend)))
    assert "Stop Minecraft and start this one" not in shown
    start = replace | {"token": make_token(SECRET, "start", account_id, NOW)}
    reply = post(site.control, "/server/start", start, {oidc.SESSION_COOKIE: friend})
    assert reply.headers["location"].endswith("m=replace_refused")
    assert "Stop Minecraft and start this one" in text(handle(site.view, "GET", "/s/creative/", session(cookie)))


# The database, the engine, the settings.


def test_the_schema_of_before_is_brought_up_to_date(tmp_path: pathlib.Path) -> None:
    with sqlite3.connect(tmp_path / "portal.sqlite") as db:
        db.executescript(store.MIGRATIONS[0] + "PRAGMA user_version = 1;")
        db.execute("INSERT INTO grants VALUES ('ann', 'viewer', '', '', 'oscar', 0)")
    database = store.Store(tmp_path / "portal.sqlite", tmp_path / "grants.csv")
    assert [found for found, _, _ in database.grants()] == [policy.Grant("ann", "viewer")]
    assert database.accounts() == []
    with sqlite3.connect(tmp_path / "portal.sqlite") as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == store.SCHEMA == 3


def test_an_accounts_change_is_whole_or_nothing(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    database = store.Store(tmp_path / "portal.sqlite", tmp_path / "grants.csv")

    def broken(path: pathlib.Path, grants: list[policy.Grant]) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(store, "write_snapshot", broken)
    with pytest.raises(OSError):
        database.create_account("Sam", "oscar", NOW, [("creative", INSTANCES["creative"])])
    monkeypatch.undo()
    assert database.accounts() == [] and database.grants() == []
    account_id, _ = database.create_account("Sam", "oscar", NOW, [("creative", INSTANCES["creative"])])
    assert (tmp_path / "grants.csv").read_text() == policy.render(
        [policy.Grant(f"{account_id}:0", "player", "creative", INSTANCES["creative"])]
    )


def test_the_engine_finds_a_local_accounts_grants(tmp_path: pathlib.Path) -> None:
    snapshot = tmp_path / "grants.csv"
    snapshot.write_text(
        policy.render([policy.Grant("local.sam-abcdef:3", "manager", "creative", INSTANCES["creative"])])
    )
    config = make_config(tmp_path, "engine", policy_file=snapshot, local_accounts=True)
    worker = engine.Engine(config, runtime=None, clock=lambda: NOW)  # type: ignore[arg-type]
    entry: dict[str, Any] = {"instance": INSTANCES["creative"], "managers": []}
    assert worker.may({}, "local.sam-abcdef", "creative", entry, "stop")
    assert not worker.may({}, "local.kim-abcdef", "creative", entry, "stop")
    assert worker.person({}, "local.sam-abcdef").subject == "local.sam-abcdef:3"
    assert servers.MAIN == "main"


def environ(tmp_path: pathlib.Path, **changes: str) -> dict[str, str]:
    (tmp_path / "secret").write_text("s" * 40)
    (tmp_path / "oidc").write_text("client-secret")
    found = {
        "SECRET_FILE": str(tmp_path / "secret"),
        "AUTH_MODE": "oidc",
        "PUBLIC_URL": PUBLIC,
        "OIDC_ISSUER": "https://id.example.org",
        "OIDC_CLIENT_ID": "portal",
        "OIDC_CLIENT_SECRET_FILE": str(tmp_path / "oidc"),
        "LOCAL_ACCOUNTS": "1",
        "POLICY_FILE": str(tmp_path / "grants.csv"),
        "PORTAL_DB": str(tmp_path / "portal.sqlite"),
    }
    return found | changes


def test_the_settings(tmp_path: pathlib.Path) -> None:
    config = Config.from_env(environ(tmp_path))
    assert config.local_accounts and config.oidc_name == "id.example.org"
    assert Config.from_env(environ(tmp_path, OIDC_NAME="  Our  ID ")).oidc_name == "Our ID"
    assert not Config.from_env(environ(tmp_path, LOCAL_ACCOUNTS="0")).local_accounts
    control_env = environ(tmp_path, MODE="control")
    del control_env["PORTAL_DB"]
    assert Config.from_env(control_env).local_accounts
    for changes, wanted in (
        ({"LOCAL_ACCOUNTS": "yes"}, "LOCAL_ACCOUNTS is 0 or 1"),
        ({"AUTH_MODE": "proxy"}, "needs AUTH_MODE=oidc"),
        ({"PORTAL_DB": ""}, "needs PORTAL_DB"),
        ({"OIDC_NAME": "x" * 41}, "OIDC_NAME"),
    ):
        with pytest.raises(ConfigError, match=wanted):
            Config.from_env(environ(tmp_path, **changes))
    no_policy = environ(tmp_path, MODE="control")
    del no_policy["PORTAL_DB"], no_policy["POLICY_FILE"]
    with pytest.raises(ConfigError, match="needs POLICY_FILE"):
        Config.from_env(no_policy)


# WebAuthn's pieces.


def test_ecdsa_p256_known_answers() -> None:
    # RFC 6979, A.2.5: the key and the SHA-256 signatures of "sample" and "test".
    x = 0x60FED4BA255A9D31C961EB74C6356D68C049B8923B61FA6CE669622E60F29FB6
    y = 0x7903FE1008B8BC99A41AE9E95628BC64F2F1B20C2D7E9F5177A3C294D4462299
    for message, r, s in (
        (
            b"sample",
            0xEFD48B2AACB6A8FD1140DD9CD45E81D69D2C877B56AAF991C34D0EA84EAF3716,
            0xF7CB1C942D657C41D436C7A1B6E29F65F3E900DBB9AFF4064DC4AB2F843ACDA8,
        ),
        (
            b"test",
            0xF1ABB023518351CD71D881567B1EA663ED3EFCF6C5132B354F28D3B0B7D38367,
            0x019F4113742A2B14BD25926B49C649155F267E60D3814B4C0CC84250E46F0083,
        ),
    ):
        assert webauthn.es256_verify(x, y, message, der(r, s))
        assert not webauthn.es256_verify(x, y, message + b"!", der(r, s))
        assert not webauthn.es256_verify(x, y, message, der(r, webauthn.N - s + 1))
        assert not webauthn.es256_verify(x, y, message, der(r + webauthn.N, s))
        assert not webauthn.es256_verify(x, y + 1, message, der(r, s))
    assert not webauthn.es256_verify(x, y, b"sample", der(0, 1)) and not webauthn.es256_verify(x, y, b"x", b"0")


def test_der_signatures_must_be_minimal() -> None:
    assert webauthn.der_signature(der(1, 2)) == (1, 2)
    for broken in (
        b"\x30\x06\x02\x01\x01\x02\x01",
        b"\x30\x07\x02\x02\x00\x01\x02\x01\x02",
        b"\x31\x06\x02\x01\x01\x02\x01\x02",
        der(1, 2) + b"\x00",
        b"\x30\x06\x02\x01\x81\x02\x01\x02",
    ):
        with pytest.raises(webauthn.PasskeyRefused):
            webauthn.der_signature(broken)


def test_the_cbor_reader_takes_webauthns_subset_alone() -> None:
    value = {"a": [1, -2, b"\x00", True, False, None], 3: {"x": "ü"}}
    assert webauthn.cbor_decode(cbor(value) + b"rest") == (value, b"rest")
    for broken in (
        b"\x5f\x41\x00\xff",  # an indefinite byte string
        b"\xc0\x61a",  # a tag
        b"\xf9\x00\x00",  # a float
        b"\xf8\xf5",  # a simple value of two bytes
        b"\xf9\x00\xf5",  # a float ending in the byte of true
        b"\xa2\x01\x01\x01\x02",  # a map's key twice
        b"\xa1\x40\x01",  # a map's key that is bytes
        b"\x62\xff\xfe",  # a text that is no UTF-8
        b"\x9b\xff\xff\xff\xff\xff\xff\xff\xff",  # an array's count beyond the data
        b"\x81" * 20 + b"\x01",  # nested too deep
        b"\x42\x00",  # cut short
        b"",
    ):
        with pytest.raises(webauthn.PasskeyRefused):
            webauthn.cbor_decode(broken)


def test_cose_keys_of_the_two_algorithms_alone() -> None:
    key = Authenticator().cose()
    assert webauthn.cose_key(key)["alg"] == webauthn.ES256
    assert webauthn.cose_key(Authenticator(algorithm=webauthn.RS256).cose())["alg"] == webauthn.RS256
    off_curve = key | {-3: (int.from_bytes(key[-3], "big") ^ 1).to_bytes(32, "big")}
    for broken in (
        off_curve,
        key | {-1: 2},
        key | {3: -8},
        {1: 1, 3: -8, -1: 6, -2: b"x" * 32},
        {1: 3, 3: webauthn.RS256, -1: b"\x01" * 128, -2: b"\x01\x00\x01"},
        {1: 3, 3: webauthn.RS256, -1: KEY_N.to_bytes(256, "big"), -2: b"\x02"},
        "no map",
    ):
        with pytest.raises(webauthn.PasskeyRefused):
            webauthn.cose_key(broken)
    assert not webauthn.signature_valid({"alg": -8}, b"x", b"y")
    assert not webauthn.signature_valid({"alg": webauthn.ES256, "x": "$"}, b"x", b"y")


def test_a_registration_with_extensions_or_an_attestation_format_is_read() -> None:
    party = webauthn.Party(PUBLIC, HOST)
    key = Authenticator(flags=webauthn.UP | webauthn.UV | webauthn.ED)
    fields = key.create("c", b"h" * 16)
    attestation, _ = webauthn.cbor_decode(oidc.b64decode(fields["attestation"]))
    auth = attestation["authData"] + cbor({"credProtect": 2})
    packed = cbor({"fmt": "packed", "attStmt": {"alg": -7, "sig": b"ignored"}, "authData": auth})
    assert party.register(oidc.b64decode(fields["client_data"]), packed, "c").id == key.credential
    # The flag without extensions, extensions without the flag, a short id, trailing bytes: refused.
    for broken in (
        cbor({"fmt": "none", "attStmt": {}, "authData": attestation["authData"]}),
        cbor({"fmt": "none", "attStmt": {}, "authData": auth}) + b"\x00",
        cbor({"fmt": "none", "authData": attestation["authData"][:40]}),
        cbor({"authData": auth}),
    ):
        with pytest.raises(webauthn.PasskeyRefused):
            party.register(oidc.b64decode(fields["client_data"]), broken, "c")
