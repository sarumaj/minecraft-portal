"""A local account's other ways to sign in, beside its passkey: a password (argon2id, the policy,
the lockout per account and per client, the rehash), its optional TOTP code (RFC 6238, each code
once), and the sign-in link by mail (SMTP set: verified addresses alone, single use, 15 minutes,
hashed, limited, never telling whether an address exists); every one through the invite and
revoked by an admin."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import base64
import re
import sqlite3
import urllib.parse
from typing import Any

import pytest
from argon2 import PasswordHasher
from conftest import INSTANCES, NOW, SECRET, Portal, Reply, handle, text
from test_accounts import (
    FORM,
    HOST,
    admin,
    cookies_of,
    database_of,
    friend_session,
    local_app,
    make_friend,
    manage,
    post,
)
from test_accounts import environ, fixture_issuer
from test_oidc import Issuer, client_of, session

from minecraft_portal import app as portal
from minecraft_portal import mailer, oidc, passwords, totp
from minecraft_portal.config import Config, ConfigError
from minecraft_portal.security import make_token

# The local accounts' site (test_accounts' fixture "issuer"), imported for pytest to find.
__all__ = ["fixture_issuer"]
GOOD = "correct horse battery staple"


def set_password(site: Portal, token: str, password: str = GOOD, confirm: str | None = None) -> Reply:
    return post(site.view, "/invite/password", {"t": token, "password": password, "confirm": confirm or password}, {})


def password_sign_in(site: Portal, login: str, password: str = GOOD, ip: str = "", now: float = NOW) -> Reply:
    headers = FORM | ({"x-real-ip": ip} if ip else {})
    body = urllib.parse.urlencode({"login": login, "password": password}).encode()
    return handle(site.view, "POST", "/signin/password", headers, body, now)


def friend_with_password(site: Portal, issuer: Issuer, name: str = "Sam") -> tuple[str, str, str]:
    """A friend who set a password through their invite: id, login name, session."""
    account_id, token, _ = make_friend(site, issuer, name)
    reply = set_password(site, token)
    assert reply.headers["location"] == "/profile?m=password_ready", text(reply)
    account = database_of(site).account(account_id)
    assert account is not None
    return account_id, account.login, cookies_of(reply)[oidc.SESSION_COOKIE]


# Passwords.


def test_an_invite_sets_a_password_that_meets_the_policy(site: Portal, issuer: Issuer) -> None:
    account_id, token, _ = make_friend(site, issuer, "Sam Smith")
    page = text(handle(site.view, "GET", f"/invite?t={token}", {"host": HOST}))
    assert "Your login name is sam.smith" in page and page.index("Make my passkey") < page.index("Set my password")
    for password, key in (
        ("short1!", "password_short"),
        ("password1234", "password_common"),
        ("!!Iloveyou123456", "password_common"),
        ("smithy-in-the-house", "password_name"),
        ("minecraft is fun to play", "password_name"),
        ("abcabcabcabcabc", "password_simple"),
        ("x" * 129, "password_long"),
    ):
        assert set_password(site, token, password).headers["location"] == f"/invite?t={token}&m={key}", password
    assert set_password(site, token, GOOD, GOOD + "!").headers["location"].endswith("m=password_mismatch")
    reply = set_password(site, token)
    assert reply.headers["location"] == "/profile?m=password_ready"
    with sqlite3.connect(site.root / "db" / "portal.sqlite") as db:
        [stored] = db.execute("SELECT password FROM accounts WHERE id = ?", (account_id,)).fetchone()
    assert stored.startswith("$argon2id$") and GOOD not in stored
    assert handle(site.view, "GET", f"/invite?t={token}", {"host": HOST}).status == 404


def test_a_password_signs_in_and_every_failure_answers_the_same(site: Portal, issuer: Issuer) -> None:
    _, login, _ = friend_with_password(site, issuer)
    reply = password_sign_in(site, login)
    assert reply.headers["location"] == "/servers" and cookies_of(reply)[oidc.SESSION_COOKIE]
    assert password_sign_in(site, login.upper()).headers["location"] == "/servers"
    for attempt in ((login, "wrong password here"), ("nobody", GOOD), ("", ""), ("a b", GOOD)):
        assert password_sign_in(site, *attempt).headers["location"] == "/signin?m=password_failed", attempt


def test_failed_passwords_lock_the_account_and_the_client(site: Portal, issuer: Issuer) -> None:
    _, login, _ = friend_with_password(site, issuer)
    for count in range(portal.PASSWORD_ACCOUNT_FAILURES):
        password_sign_in(site, login, "wrong password here", ip=f"192.0.2.{count}", now=NOW + count)
    # Locked from anywhere, with the right password too; free again after LOCK_SECONDS.
    assert password_sign_in(site, login, ip="198.51.100.1", now=NOW + 30).headers["location"].endswith("failed")
    assert password_sign_in(site, login, now=NOW + portal.LOCK_SECONDS + 31).headers["location"] == "/servers"
    # One client trying many logins is locked for every login.
    later = NOW + 2 * portal.LOCK_SECONDS
    for count in range(portal.PASSWORD_CLIENT_FAILURES):
        password_sign_in(site, f"nobody{count}", ip="203.0.113.5", now=later + count * 7)
    assert password_sign_in(site, login, ip="203.0.113.5", now=later + 200).headers["location"].endswith("failed")
    assert password_sign_in(site, login, ip="203.0.113.6", now=later + 200).headers["location"] == "/servers"


def test_a_hash_of_old_parameters_is_made_again(site: Portal, issuer: Issuer) -> None:
    account_id, login, _ = friend_with_password(site, issuer)
    weak = PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1).hash(GOOD)
    with sqlite3.connect(site.root / "db" / "portal.sqlite") as db:
        db.execute("UPDATE accounts SET password = ? WHERE id = ?", (weak, account_id))
    assert password_sign_in(site, login).headers["location"] == "/servers"
    stored, _, _ = database_of(site).secrets_of(account_id)
    assert stored != weak and not passwords.needs_rehash(stored) and passwords.check(stored, GOOD)


def test_changing_a_password_needs_the_one_before_and_signs_the_others_out(site: Portal, issuer: Issuer) -> None:
    account_id, login, cookie = friend_with_password(site, issuer)
    shown = text(handle(site.view, "GET", "/profile", session(cookie)))
    assert "How you sign in" in shown and "<code>sam</code>" in shown and "Recommended: an authenticator app" in shown
    form = {
        "token": make_token(SECRET, "methods", account_id, NOW),
        "current": "not it",
        "password": "a new good one!",
        "confirm": "a new good one!",
    }
    jar = {oidc.SESSION_COOKIE: cookie}
    assert post(site.view, "/profile/password", form, jar).headers["location"] == "/profile?m=password_wrong"
    reply = post(site.view, "/profile/password", form | {"current": GOOD}, jar)
    assert reply.headers["location"] == "/profile?m=password_changed"
    assert handle(site.view, "GET", "/servers", session(cookie)).headers["location"] == "/signin"
    assert handle(site.view, "GET", "/servers", session(cookies_of(reply)[oidc.SESSION_COOKIE])).status == 200
    assert password_sign_in(site, login, "a new good one!").headers["location"] == "/servers"


def test_an_admin_sees_and_revokes_each_method(site: Portal, issuer: Issuer) -> None:
    account_id, login, cookie = friend_with_password(site, issuer)
    shown = text(handle(site.view, "GET", "/accounts", session(admin(site, issuer))))
    assert "signs in with: passkeys: 0 · Password" in shown and 'value="revoke_password"' in shown
    manage(site, admin(site, issuer), action="revoke_password", account=account_id)
    assert handle(site.view, "GET", "/servers", session(cookie)).headers["location"] == "/signin"
    assert password_sign_in(site, login).headers["location"] == "/signin?m=password_failed"


# TOTP.


def test_totp_codes_follow_rfc_6238() -> None:
    secret = base64.b32encode(b"12345678901234567890").decode()
    for moment, code in ((59, "287082"), (1111111109, "081804"), (1234567890, "005924"), (2000000000, "279037")):
        assert totp.code_at(secret, moment // 30) == code
        assert totp.verify(secret, code, moment, 0) == moment // 30
        assert totp.verify(secret, code, moment, moment // 30) == 0
    assert totp.verify(secret, "287082", 59 + 90, 0) == 0 and totp.verify(secret, "28708x", 59, 0) == 0
    assert totp.uri("ABC", "Mine craft", "sam").startswith("otpauth://totp/Mine%20craft%3Asam?secret=ABC")


def totp_setup(site: Portal, cookie: str) -> tuple[str, str]:
    page = handle(site.view, "GET", "/profile/totp", session(cookie))
    found = re.search(r"secret=([A-Z2-7]+)", text(page))
    assert found is not None
    return found.group(1), cookies_of(page)[oidc.PASSKEY_COOKIE]


def add_totp(site: Portal, account_id: str, cookie: str) -> tuple[str, str]:
    """An authenticator app added on the profile: its secret and the session made again."""
    secret, setup = totp_setup(site, cookie)
    form = {"token": make_token(SECRET, "methods", account_id, NOW), "code": totp.code_at(secret, int(NOW // 30))}
    jar = {oidc.SESSION_COOKIE: cookie, oidc.PASSKEY_COOKIE: setup}
    assert post(site.view, "/profile/totp", form, jar).headers["location"] == "/profile?m=password_wrong"
    reply = post(site.view, "/profile/totp", form | {"current": GOOD}, jar)
    assert reply.headers["location"] == "/profile?m=totp_added"
    assert handle(site.view, "GET", "/servers", session(cookie)).headers["location"] == "/signin"
    return secret, cookies_of(reply)[oidc.SESSION_COOKIE]


def test_an_authenticator_app_adds_a_code_after_the_password(site: Portal, issuer: Issuer) -> None:
    account_id, login, cookie = friend_with_password(site, issuer)
    secret, cookie = add_totp(site, account_id, cookie)
    later = NOW + 60
    first = password_sign_in(site, login, now=later)
    assert first.status == 200 and 'action="/signin/totp"' in text(first)
    assert oidc.SESSION_COOKIE not in cookies_of(first)
    ceremony = {oidc.PASSKEY_COOKIE: cookies_of(first)[oidc.PASSKEY_COOKIE]}
    code = totp.code_at(secret, int(later // 30))
    assert post(site.view, "/signin/totp", {"code": "000000"}, ceremony, later).headers["location"].endswith("failed")
    # The ceremony counts once: a new password sign-in for the next try.
    again = password_sign_in(site, login, now=later)
    ceremony = {oidc.PASSKEY_COOKIE: cookies_of(again)[oidc.PASSKEY_COOKIE]}
    reply = post(site.view, "/signin/totp", {"code": code}, ceremony, later)
    assert reply.headers["location"] == "/servers" and cookies_of(reply)[oidc.SESSION_COOKIE]
    # The same code is taken once.
    third = password_sign_in(site, login, now=later + 1)
    ceremony = {oidc.PASSKEY_COOKIE: cookies_of(third)[oidc.PASSKEY_COOKIE]}
    assert post(site.view, "/signin/totp", {"code": code}, ceremony, later + 1).headers["location"].endswith("failed")
    # Removing it needs the password; an admin revokes it too.
    form = {"token": make_token(SECRET, "methods", account_id, NOW), "remove": "1", "current": "not it"}
    assert (
        post(site.view, "/profile/totp", form, {oidc.SESSION_COOKIE: cookie})
        .headers["location"]
        .endswith("password_wrong")
    )
    manage(site, admin(site, issuer), action="revoke_totp", account=account_id)
    assert password_sign_in(site, login, now=later + 2).headers["location"] == "/servers"


# The sign-in link by mail.


class Outbox:  # pylint: disable=too-few-public-methods  # the mails sent
    """A mail server that keeps what it is sent."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str]] = []

    def send(self, to: str, subject: str, body: str) -> None:
        self.sent.append((to, subject, body))

    def link(self) -> str:
        found = re.search(r"https://mc\.example\.org(/[a-z/]+\?t=[A-Za-z0-9_-]{43})", self.sent[-1][2])
        assert found is not None
        return found.group(1)


@pytest.fixture(name="outbox")
def fixture_outbox(site: Portal, issuer: Issuer, monkeypatch: pytest.MonkeyPatch) -> Outbox:
    site.view = local_app(site.root, "view", smtp_host="smtp.example.org", smtp_from="portal@example.org")
    client_of(site).fetch = issuer.fetch
    found = Outbox()

    class Inline:  # pylint: disable=too-few-public-methods  # a thread that runs at once
        """A thread that runs its target when started (the mail is in the outbox at once)."""

        def __init__(self, target: Any, **_: Any) -> None:
            self.target = target

        def start(self) -> None:
            self.target()

    monkeypatch.setattr(portal.threading, "Thread", Inline)
    routes = portal.cast(portal.Portal, site.view.extensions["portal"])
    assert routes.mailer is not None
    monkeypatch.setattr(routes, "mailer", found)
    return found


def use(site: Portal, path: str, now: float = NOW) -> Reply:
    page = handle(site.view, "GET", path, {"host": HOST}, now=now)
    if page.status != 200:
        return page
    token = urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)["t"][0]
    return post(site.view, path.split("?")[0], {"t": token}, {}, now)


def ask_link(site: Portal, address: str, ip: str = "", now: float = NOW) -> Reply:
    headers = FORM | ({"x-real-ip": ip} if ip else {})
    return handle(
        site.view, "POST", "/signin/email", headers, urllib.parse.urlencode({"address": address}).encode(), now
    )


def test_a_verified_address_gets_a_sign_in_link_once(site: Portal, issuer: Issuer, outbox: Outbox) -> None:
    cookie = admin(site, issuer)
    reply = manage(site, cookie, extra=[("server", "creative")], action="create", name="Kim", email="Kim@Example.ORG")
    assert reply.status == 200 and outbox.sent[-1][0] == "Kim@example.org"
    assert "Mail me a sign-in link" in text(handle(site.view, "GET", "/signin", {"host": HOST}))
    # Not verified yet: no link.
    assert ask_link(site, "kim@example.org").headers["location"] == "/signin?m=email_sent" and len(outbox.sent) == 1
    verified = use(site, outbox.link())
    assert verified.headers["location"] == "/signin?m=email_verified"
    assert ask_link(site, "Kim@example.org").headers["location"] == "/signin?m=email_sent" and len(outbox.sent) == 2
    link = outbox.link()
    assert "/signin/link?t=" in link and link.split("t=")[1] not in (
        site.root / "db" / "portal.sqlite"
    ).read_bytes().decode("latin-1")
    signed = use(site, link)
    assert signed.headers["location"] == "/servers" and cookies_of(signed)[oidc.SESSION_COOKIE]
    assert use(site, link).status == 404


def test_no_address_is_told_apart(site: Portal, issuer: Issuer, outbox: Outbox) -> None:
    del issuer
    for address in ("nobody@example.org", "not an address", ""):
        assert ask_link(site, address).headers["location"] == "/signin?m=email_sent"
    assert not outbox.sent


def test_a_sign_in_link_expires_and_follows_its_address(site: Portal, issuer: Issuer, outbox: Outbox) -> None:
    cookie = admin(site, issuer)
    manage(site, cookie, extra=[("server", "creative")], action="create", name="Kim", email="kim@example.org")
    use(site, outbox.link())
    ask_link(site, "kim@example.org")
    assert use(site, outbox.link(), now=NOW + portal.LINK_SECONDS + 1).status == 404
    ask_link(site, "kim@example.org", ip="192.0.2.2")
    link = outbox.link()
    account = database_of(site).accounts()[0]
    database_of(site).set_email(account.id, "kim2@example.org")
    assert use(site, link).status == 404


def test_sign_in_links_are_limited(site: Portal, issuer: Issuer, outbox: Outbox) -> None:
    cookie = admin(site, issuer)
    manage(site, cookie, extra=[("server", "creative")], action="create", name="Kim", email="kim@example.org")
    use(site, outbox.link())
    for count in range(portal.LINKS_PER_ADDRESS_HOUR + 2):
        ask_link(site, "kim@example.org", ip=f"192.0.2.{count}")
    assert len(outbox.sent) == 1 + portal.LINKS_PER_ADDRESS_HOUR


def test_a_friend_sets_their_own_address(site: Portal, issuer: Issuer, outbox: Outbox) -> None:
    account_id, _, cookie = friend_with_password(site, issuer)
    form = {"token": make_token(SECRET, "methods", account_id, NOW), "address": "sam@example.org"}
    assert post(site.view, "/profile/email", form, {oidc.SESSION_COOKIE: cookie}).headers["location"] == (
        "/profile?m=password_wrong"
    )
    form["current"] = GOOD
    reply = post(site.view, "/profile/email", form, {oidc.SESSION_COOKIE: cookie})
    assert reply.headers["location"] == "/profile?m=email_check" and outbox.sent[-1][0] == "sam@example.org"
    assert (
        post(site.view, "/profile/email", form | {"address": "nope"}, {oidc.SESSION_COOKIE: cookie}).headers["location"]
        == "/profile?m=email_invalid"
    )
    manage(site, admin(site, issuer), action="remove_email", account=account_id)
    account = database_of(site).account(account_id)
    assert account is not None and account.email == ""


def test_the_mailer_and_its_settings(tmp_path: Any) -> None:
    (tmp_path / "smtp").write_text("mail-secret")
    base = environ(tmp_path) | {
        "SMTP_HOST": "smtp.example.org",
        "SMTP_FROM": "portal@example.org",
        "SMTP_USER": "portal",
        "SMTP_PASSWORD_FILE": str(tmp_path / "smtp"),
    }
    config = Config.from_env(base)
    assert (config.smtp_host, config.smtp_port, config.smtp_password, config.password_min) == (
        "smtp.example.org",
        587,
        "mail-secret",
        12,
    )
    assert Config.from_env(base | {"SMTP_SECURITY": "tls"}).smtp_port == 465
    assert Config.from_env(base | {"PASSWORD_MIN": "16"}).password_min == 16
    for changes, wanted in (
        ({"PASSWORD_MIN": "8"}, "PASSWORD_MIN"),
        ({"SMTP_SECURITY": "none"}, "SMTP_SECURITY"),
        ({"SMTP_FROM": "nobody"}, "SMTP_FROM"),
        ({"SMTP_PASSWORD_FILE": str(tmp_path / "missing")}, "SMTP_PASSWORD_FILE"),
    ):
        with pytest.raises(ConfigError, match=wanted):
            Config.from_env(base | changes)
    with pytest.raises(mailer.MailFailed):
        mailer.Mailer("127.0.0.1", 1, "portal@example.org").send("a@example.org", "s", "b")
    assert INSTANCES["creative"]


# The third review's cases.


def test_an_authenticator_is_bound_to_its_setup_and_never_replaced(site: Portal, issuer: Issuer) -> None:
    account_id, _, cookie = friend_with_password(site, issuer, "Sam")
    other_id, _, other = friend_with_password(site, issuer, "Kim")
    secret, setup = totp_setup(site, other)
    form = {"token": make_token(SECRET, "methods", account_id, NOW), "code": totp.code_at(secret, int(NOW // 30))}
    jar = {oidc.SESSION_COOKIE: cookie, oidc.PASSKEY_COOKIE: setup}
    assert post(site.view, "/profile/totp", form | {"current": GOOD}, jar).headers["location"] == (
        "/profile?m=passkey_expired"
    )
    _, cookie = add_totp(site, account_id, cookie)
    assert handle(site.view, "GET", "/profile/totp", session(cookie)).headers["location"] == "/profile"
    del other_id


def test_the_authenticator_page_of_a_sign_in_that_cannot_add_one_goes_to_the_profile(
    site: Portal, issuer: Issuer
) -> None:
    # The provider's admin is no local account: a link or a bookmark leads to the profile.
    answer = handle(site.view, "GET", "/profile/totp", session(admin(site, issuer)))
    assert answer.status == 303 and answer.headers["location"] == "/profile"


def test_a_password_alone_never_signs_in_once_a_code_is_set(site: Portal, issuer: Issuer) -> None:
    account_id, _, cookie = friend_with_password(site, issuer)
    account = database_of(site).account(account_id)
    assert account is not None
    add_totp(site, account_id, cookie)
    fresh = database_of(site).account(account_id)
    assert fresh is not None
    from minecraft_portal import store  # pylint: disable=import-outside-toplevel  # this test alone

    with pytest.raises(store.StoreRefused):
        database_of(site).password_signed_in(account_id, NOW, generation=fresh.generation)


def test_removing_an_address_ends_its_sessions_and_links_wait(site: Portal, issuer: Issuer, outbox: Outbox) -> None:
    cookie = admin(site, issuer)
    manage(site, cookie, extra=[("server", "creative")], action="create", name="Kim", email="kim@example.org")
    use(site, outbox.link())
    ask_link(site, "kim@example.org", ip="192.0.2.1")
    first = outbox.link()
    ask_link(site, "kim@example.org", ip="192.0.2.2")
    signed = use(site, first)
    assert signed.headers["location"] == "/servers"
    friend = cookies_of(signed)[oidc.SESSION_COOKIE]
    account = database_of(site).accounts()[0]
    manage(site, admin(site, issuer), action="remove_email", account=account.id)
    assert handle(site.view, "GET", "/servers", session(friend)).headers["location"] == "/signin"


def test_verification_mails_are_limited(site: Portal, issuer: Issuer, outbox: Outbox) -> None:
    account_id, _, cookie = friend_with_password(site, issuer)
    form = {"token": make_token(SECRET, "methods", account_id, NOW), "current": GOOD}
    for count in range(portal.LINKS_PER_CLIENT_HOUR + 3):
        post(site.view, "/profile/email", form | {"address": f"sam{count}@example.org"}, {oidc.SESSION_COOKIE: cookie})
    assert len(outbox.sent) == portal.LINKS_PER_CLIENT_HOUR


def test_a_first_password_needs_a_fresh_sign_in(site: Portal, issuer: Issuer) -> None:
    account_id, friend, _ = friend_session(site, issuer)
    form = {"password": GOOD, "confirm": GOOD}
    jar = {oidc.SESSION_COOKIE: friend}
    # The session alone (a cookie taken from the browser later) sets no password: no lasting way in.
    later = NOW + portal.FRESH_SECONDS + 1
    stale = form | {"token": make_token(SECRET, "methods", account_id, later)}
    assert post(site.view, "/profile/password", stale, jar, later).headers["location"] == "/profile?m=sign_in_again"
    account = database_of(site).account(account_id)
    assert account is not None and not account.password
    # Right after the sign-in (the passkey's, here the invite's): set.
    fresh = form | {"token": make_token(SECRET, "methods", account_id, NOW)}
    reply = post(site.view, "/profile/password", fresh, jar)
    assert reply.headers["location"] == "/profile?m=password_changed"
    # The session made again keeps the sign-in's time: no change makes it fresh.
    renewed = cookies_of(reply)[oidc.SESSION_COOKIE]
    sessions = portal.cast(portal.Portal, site.view.extensions["portal"]).sessions
    assert sessions is not None and sessions.load_local(renewed) == (account_id, 2, float(int(NOW)))
    # A session cookie of before (no sign-in time) is never fresh.
    old = sessions.session.dumps({"s": "local", "u": account_id, "v": 2})
    assert sessions.load_local(old) == (account_id, 2, 0.0)


def test_a_sign_in_link_is_made_apart_from_the_answer(
    site: Portal, issuer: Issuer, outbox: Outbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    cookie = admin(site, issuer)
    manage(site, cookie, extra=[("server", "creative")], action="create", name="Kim", email="kim@example.org")
    use(site, outbox.link())
    held: list[Any] = []

    class Held:  # pylint: disable=too-few-public-methods  # a thread that waits to be run
        """A thread kept, not run: what the answer did without it is what it did synchronously."""

        def __init__(self, target: Any, **_: Any) -> None:
            self.target = target

        def start(self) -> None:
            held.append(self.target)

    monkeypatch.setattr(portal.threading, "Thread", Held)
    with sqlite3.connect(site.root / "db" / "portal.sqlite") as db:
        before = db.execute("SELECT count(*) FROM links").fetchone()[0]
        assert ask_link(site, "kim@example.org").headers["location"] == "/signin?m=email_sent"
        # Nothing written while answering (a write takes time: it would tell the address apart).
        assert db.execute("SELECT count(*) FROM links").fetchone()[0] == before and len(held) == 1
    held[0]()
    assert "/signin/link?t=" in outbox.link() and use(site, outbox.link()).headers["location"] == "/servers"


def test_revoking_a_method_takes_the_sign_in_links_waiting(site: Portal, issuer: Issuer, outbox: Outbox) -> None:
    cookie = admin(site, issuer)
    manage(site, cookie, extra=[("server", "creative")], action="create", name="Kim", email="kim@example.org")
    use(site, outbox.link())
    account = database_of(site).accounts()[0]
    for action in ("revoke_passkeys", "revoke_password", "disable"):
        ask_link(site, "kim@example.org", ip=f"192.0.2.{len(outbox.sent)}")
        link = outbox.link()
        manage(site, admin(site, issuer), action=action, account=account.id)
        database_of(site).set_disabled(account.id, False)
        assert use(site, link).status == 404, action


def test_a_friend_has_the_verification_link_sent_again(site: Portal, issuer: Issuer, outbox: Outbox) -> None:
    account_id, _, cookie = friend_with_password(site, issuer)
    form = {"token": make_token(SECRET, "methods", account_id, NOW), "address": "sam@example.org", "current": GOOD}
    post(site.view, "/profile/email", form, {oidc.SESSION_COOKIE: cookie})
    assert len(outbox.sent) == 1
    shown = text(
        handle(site.view, "GET", "/profile?m=email_check", {"host": HOST, "cookie": f"{oidc.SESSION_COOKIE}={cookie}"})
    )
    assert "Send the verification link again" in shown and "spam folder" in shown
    # The address the account has, again: the session is enough (nothing changes).
    again = post(site.view, "/profile/resend", {"token": form["token"]}, {oidc.SESSION_COOKIE: cookie})
    assert again.headers["location"] == "/profile?m=email_resent" and len(outbox.sent) == 2
    assert outbox.sent[-1][0] == "sam@example.org"
    # Verified: nothing more is sent, and the button is gone.
    use(site, outbox.link())
    post(site.view, "/profile/resend", {"token": form["token"]}, {oidc.SESSION_COOKIE: cookie})
    assert len(outbox.sent) == 2


def test_the_sign_in_link_answer_says_when_it_comes_and_what_to_do(
    site: Portal, issuer: Issuer, outbox: Outbox
) -> None:
    del issuer, outbox
    shown = text(handle(site.view, "GET", "/signin?m=email_sent", {"host": HOST}))
    assert "usually arrives within a minute" in shown and "15 minutes" in shown and "spam folder" in shown
    assert "three links an hour" in shown


def test_the_admins_see_that_the_last_mail_failed(
    site: Portal, issuer: Issuer, outbox: Outbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    del outbox

    class Refusing:  # pylint: disable=too-few-public-methods  # a mail server that refuses
        """A mail server that refuses every mail."""

        def send(self, to: str, subject: str, body: str) -> None:
            raise mailer.MailFailed("SMTPAuthenticationError")

    routes = portal.cast(portal.Portal, site.view.extensions["portal"])
    monkeypatch.setattr(routes, "mailer", Refusing())
    cookie = admin(site, issuer)
    manage(site, cookie, extra=[("server", "creative")], action="create", name="Kim", email="kim@example.org")
    page = text(handle(site.view, "GET", "/accounts", {"host": HOST, "cookie": f"{oidc.SESSION_COOKIE}={cookie}"}))
    assert "The last mail could not be sent" in page and "SMTPAuthenticationError" in page
    assert "kim@example.org" not in page.split("The last mail")[1].split("</span>")[0]
