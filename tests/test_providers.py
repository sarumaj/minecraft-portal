"""OAuth2 sign-in providers (oauth2.py) against a fake Discord: the redirect URI, the code flow with
PKCE and state (each state once, bound to the browser's cookie), the stable user id as the
identity (the token used once, never kept), linking while accepting an invite or from the profile
(one id per account, one account per id), signing in (no account is ever made), unlinking by the
friend or an admin, the limits and the settings."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import base64
import hashlib
import json
import pathlib
import re
import sqlite3
import time
import urllib.parse
import urllib.request
from typing import Any

import itsdangerous.timed
import pytest
from conftest import NOW, SECRET, Portal, Reply, handle, text
from test_accounts import (
    HOST,
    admin,
    cookies_of,
    database_of,
    environ,
    friend_session,
    local_app,
    make_friend,
    manage,
    post,
    signin_buttons,
)
from test_accounts import fixture_issuer
from test_oidc import Issuer, client_of, session

from minecraft_portal import app as portal
from minecraft_portal import oauth2, oidc, store
from minecraft_portal.config import Config, ConfigError
from minecraft_portal.security import make_token

# The local accounts' site (test_accounts' fixture "issuer"), imported for pytest to find.
__all__ = ["fixture_issuer"]
CLIENT, SECRET_TEXT = "1234567890", "discord-secret"
USER_ID = "80351110224678912"
DISCORD_SYMBOL_SHA256 = "b911b4bded2901cc6df56d51016b76c5889b643ec0a9570c267c1b7a2c081d47"


class Discord:  # pylint: disable=too-few-public-methods  # what the provider answers
    """A fake Discord as the portal's fetch reaches it: the token endpoint (the code it gave, the
    client's Basic credentials, the PKCE verifier of the challenge it saw) and /users/@me."""

    def __init__(self) -> None:
        self.challenge = ""
        self.user: dict[str, Any] = {"id": USER_ID, "username": "sam", "email": "sam@example.org"}
        self.token_status = 200
        self.asked: list[str] = []

    def fetch(self, request: urllib.request.Request) -> tuple[int, bytes]:
        self.asked.append(request.full_url)
        if request.full_url == "https://discord.com/api/oauth2/token":
            form = urllib.parse.parse_qs(bytes(request.data or b"").decode())  # type: ignore[arg-type]
            basic = base64.b64encode(f"{CLIENT}:{SECRET_TEXT}".encode()).decode()
            assert request.get_header("Authorization") == f"Basic {basic}"
            assert form["code"] == ["the-code"] and form["grant_type"] == ["authorization_code"]
            assert form["redirect_uri"] == ["https://mc.example.org/auth/discord/callback"]
            assert oidc.pkce_challenge(form["code_verifier"][0]) == self.challenge
            return self.token_status, json.dumps({"token_type": "Bearer", "access_token": "the-access-token"}).encode()
        if request.full_url == "https://discord.com/api/users/@me":
            assert request.get_header("Authorization") == "Bearer the-access-token"
            return 200, json.dumps(self.user).encode()
        return 404, b"{}"


@pytest.fixture(name="discord")
def fixture_discord(site: Portal, issuer: Issuer) -> Discord:
    found = Discord()
    site.view = local_app(
        site.root,
        "view",
        oauth_providers=(("discord", CLIENT, SECRET_TEXT, "https://mc.example.org/auth/discord/callback"),),
    )
    client_of(site).fetch = issuer.fetch
    routes = portal.cast(portal.Portal, site.view.extensions["portal"])
    routes.providers["discord"] = oauth2.Provider(
        oauth2.PRESETS["discord"], CLIENT, SECRET_TEXT, "https://mc.example.org/auth/discord/callback", found.fetch
    )
    return found


def start(site: Portal, discord: Discord, invite: str = "", jar: str = "") -> tuple[str, str]:
    """A provider's sign-in begun (with an invite's token: the invite page's form): its state and
    the flow's cookie."""
    if invite:
        reply = post(site.view, "/auth/discord/start", {"t": invite}, {})
    else:
        reply = handle(site.view, "GET", "/auth/discord/start", {"host": HOST} | ({"cookie": jar} if jar else {}))
    assert reply.status == 303, text(reply)
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(reply.headers["location"]).query))
    discord.challenge = query["code_challenge"]
    return query["state"], cookies_of(reply)[portal.OAUTH_COOKIE]


def answer(site: Portal, state: str, flow: str, extra: str = "", code: str = "the-code") -> Reply:
    jar = f"{portal.OAUTH_COOKIE}={flow}" + (f"; {extra}" if extra else "")
    target = f"/auth/discord/callback?code={code}&state={state}"
    return handle(site.view, "GET", target, {"host": HOST, "cookie": jar})


PASSWORD = "correct horse battery staple"


def password_friend(site: Portal, issuer: Issuer, name: str = "Sam") -> tuple[str, str]:
    """A friend who set a password while accepting their invite: their id and session."""
    account_id, token, _ = make_friend(site, issuer, name)
    reply = post(site.view, "/invite/password", {"t": token, "password": PASSWORD, "confirm": PASSWORD}, {})
    return account_id, cookies_of(reply)[oidc.SESSION_COOKIE]


def linked_friend(site: Portal, issuer: Issuer, discord: Discord, name: str = "Sam") -> tuple[str, str]:
    """A friend who linked Discord while accepting their invite: their id and session."""
    account_id, token, _ = make_friend(site, issuer, name)
    state, flow = start(site, discord, token)
    reply = answer(site, state, flow)
    assert reply.headers["location"] == "/profile?m=provider_linked", text(reply)
    return account_id, cookies_of(reply)[oidc.SESSION_COOKIE]


def test_the_redirect_uri_is_the_portals_own_or_the_one_set(tmp_path: Any) -> None:
    base = environ(tmp_path) | {"OAUTH2_DISCORD_CLIENT_ID": CLIENT, "OAUTH2_DISCORD_CLIENT_SECRET": SECRET_TEXT}
    assert Config.from_env(base).oauth_providers == (
        ("discord", CLIENT, SECRET_TEXT, "https://mc.example.org/auth/discord/callback"),
    )
    (tmp_path / "discord").write_text("from-a-file\n")
    other = base | {
        "OAUTH2_DISCORD_CLIENT_SECRET_FILE": str(tmp_path / "discord"),
        "OAUTH2_DISCORD_REDIRECT_URI": "https://portal.example.net/auth/discord/callback",
    }
    assert Config.from_env(other).oauth_providers == (
        ("discord", CLIENT, "from-a-file", "https://portal.example.net/auth/discord/callback"),
    )
    assert not Config.from_env(environ(tmp_path)).oauth_providers
    for changes, wanted in (
        ({"OAUTH2_DISCORD_CLIENT_SECRET": ""}, "holds no client secret"),
        ({"OAUTH2_DISCORD_REDIRECT_URI": "http://mc.example.org/x"}, "REDIRECT_URI"),
        ({"OAUTH2_DISCORD_CLIENT_SECRET_FILE": str(tmp_path / "missing")}, "cannot be read"),
    ):
        with pytest.raises(ConfigError, match=wanted):
            Config.from_env(base | changes)


def test_the_consent_page_asks_for_identify_with_pkce_and_state(site: Portal, discord: Discord) -> None:
    shown = text(handle(site.view, "GET", "/signin", {"host": HOST}))
    assert 'href="/auth/discord/start"' in shown and "Sign in with Discord" in shown
    reply = handle(site.view, "GET", "/auth/discord/start", {"host": HOST})
    address = urllib.parse.urlsplit(reply.headers["location"])
    query = dict(urllib.parse.parse_qsl(address.query))
    assert f"{address.scheme}://{address.netloc}{address.path}" == "https://discord.com/oauth2/authorize"
    assert query["client_id"] == CLIENT and query["scope"] == "identify" and query["response_type"] == "code"
    assert query["redirect_uri"] == "https://mc.example.org/auth/discord/callback"
    assert query["code_challenge_method"] == "S256" and len(query["state"]) >= 43
    [cookie] = [c for c in reply.headers.getlist("Set-Cookie") if c.startswith(portal.OAUTH_COOKIE)]
    assert all(part in cookie for part in ("Secure", "HttpOnly", "SameSite=Lax", "Path=/", "Max-Age=600"))
    assert not discord.asked


def test_discord_shows_its_white_symbol_on_its_blurple(site: Portal, issuer: Issuer, discord: Discord) -> None:
    del discord
    shown = text(handle(site.view, "GET", "/signin", {"host": HOST}))
    buttons = signin_buttons(shown)
    assert len(buttons) == 4 and "data-passkey-start" in buttons[1] and "i-lock" in buttons[3]
    [button] = [b for b in buttons if "/auth/discord/start" in b]
    assert button.startswith('<a class="button signin-button provider-discord" href="/auth/discord/start">')
    assert '<svg class="mark mark-discord" viewBox="0 0 126.644 96" aria-hidden="true"' in button
    # The path of Discord-Symbol-White.svg (the brand kit at discord.com/branding), byte for byte.
    [path] = re.findall(r'<path fill="#ffffff" d="([^"]+)"/>', button)
    assert hashlib.sha256(path.encode()).hexdigest() == DISCORD_SYMBOL_SHA256
    assert "<span>Sign in with Discord</span>" in button and "i-key" not in button and shown.count("mark-discord") == 1
    css = (pathlib.Path(portal.__file__).parent / "static" / "portal.css").read_text()
    assert ".provider-discord{--b:#5865f2;" in css and "--b-ink:#ffffff;" in css
    assert "[hidden]{display:none!important}" in css
    _, token, _ = make_friend(site, issuer)
    invite = text(handle(site.view, "GET", f"/invite?t={token}", {"host": HOST}))
    assert '<button class="quiet provider-discord"><svg class="mark mark-discord"' in invite
    assert "Link my Discord account" in invite
    _, cookie = password_friend(site, issuer, "Kim")
    profile = text(handle(site.view, "GET", "/profile", session(cookie)))
    assert '<button class="quiet provider-discord"><svg class="mark mark-discord"' in profile


def test_an_invite_links_discord_and_it_signs_in_from_then_on(site: Portal, issuer: Issuer, discord: Discord) -> None:
    account_id, cookie = linked_friend(site, issuer, discord)
    assert handle(site.view, "GET", "/servers", session(cookie)).status == 200
    account = database_of(site).account(account_id)
    assert account is not None and account.providers == ("discord",) and account.invite_expires == 0
    raw = (site.root / "db" / "portal.sqlite").read_bytes()
    assert USER_ID.encode() in raw and b"the-access-token" not in raw and b"sam@example.org" not in raw
    state, flow = start(site, discord)
    reply = answer(site, state, flow)
    assert reply.headers["location"] == "/servers" and cookies_of(reply)[oidc.SESSION_COOKIE]
    assert cookies_of(reply)[portal.OAUTH_COOKIE] == ""


def test_an_id_linked_to_nobody_signs_nobody_in(site: Portal, issuer: Issuer, discord: Discord) -> None:
    del issuer
    state, flow = start(site, discord)
    reply = answer(site, state, flow)
    assert reply.headers["location"] == "/signin?m=provider_unknown" and oidc.SESSION_COOKIE not in cookies_of(reply)
    assert not database_of(site).accounts()


def test_a_state_is_this_browsers_and_counts_once(site: Portal, issuer: Issuer, discord: Discord) -> None:
    linked_friend(site, issuer, discord)
    other_state, other_flow = start(site, discord)
    state, flow = start(site, discord)
    assert answer(site, other_state, flow).status == 400
    assert handle(site.view, "GET", f"/auth/discord/callback?code=the-code&state={state}", {"host": HOST}).status == 400
    assert answer(site, state, flow).headers["location"] == "/servers"
    assert answer(site, state, flow).status == 400
    del other_flow
    # The provider's refusal, a code too long, a token or user not as it should be.
    state, flow = start(site, discord)
    reply = handle(
        site.view,
        "GET",
        f"/auth/discord/callback?error=access_denied&state={state}",
        {"host": HOST, "cookie": f"{portal.OAUTH_COOKIE}={flow}"},
    )
    assert reply.headers["location"] == "/signin?m=provider_cancelled"
    discord.token_status = 401
    state, flow = start(site, discord)
    assert answer(site, state, flow).status == 502
    discord.token_status = 200
    for user in ({"username": "sam"}, {"id": "sam"}, {"id": 80351110224678912}):
        discord.user = user
        state, flow = start(site, discord)
        assert answer(site, state, flow).status == 502, user


def test_one_id_per_account_and_one_account_per_id(site: Portal, issuer: Issuer, discord: Discord) -> None:
    linked_friend(site, issuer, discord, "Sam")
    _, token, _ = make_friend(site, issuer, "Kim")
    state, flow = start(site, discord, token)
    assert answer(site, state, flow).headers["location"] == "/signin?m=identity_taken"
    # The refused link changed nothing: the invite still holds for another way in.
    assert database_of(site).invite_of(token, NOW) is not None
    # Nor does a profile's link take the id from the friend it is linked to.
    account_id, cookie = password_friend(site, issuer, "Lou")
    form = {"token": make_token(SECRET, "methods", account_id, NOW), "current": PASSWORD}
    begun = post(site.view, "/auth/discord/link", form, {oidc.SESSION_COOKIE: cookie})
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(begun.headers["location"]).query))
    discord.challenge = query["code_challenge"]
    reply = answer(site, query["state"], cookies_of(begun)[portal.OAUTH_COOKIE], f"{oidc.SESSION_COOKIE}={cookie}")
    assert reply.headers["location"] == "/profile?m=identity_taken"
    account = database_of(site).account(account_id)
    assert account is not None and not account.providers


def test_a_signed_in_friend_links_it_from_the_profile(site: Portal, issuer: Issuer, discord: Discord) -> None:
    account_id, cookie = password_friend(site, issuer)
    shown = text(handle(site.view, "GET", "/profile", session(cookie)))
    assert 'action="/auth/discord/link"' in shown
    form = {"token": make_token(SECRET, "methods", account_id, NOW), "current": PASSWORD}
    begun = post(site.view, "/auth/discord/link", form, {oidc.SESSION_COOKIE: cookie})
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(begun.headers["location"]).query))
    discord.challenge = query["code_challenge"]
    flow = cookies_of(begun)[portal.OAUTH_COOKIE]
    reply = answer(site, query["state"], flow, f"{oidc.SESSION_COOKIE}={cookie}")
    assert reply.headers["location"] == "/profile?m=provider_linked"
    # The link ends the account's other sessions (one a former identity signed in among them);
    # this browser gets a new one.
    assert handle(site.view, "GET", "/servers", session(cookie)).headers["location"] == "/signin"
    cookie = cookies_of(reply)[oidc.SESSION_COOKIE]
    assert "Unlink Discord" in text(handle(site.view, "GET", "/profile", session(cookie)))
    # A link begun by another session (or before a revocation) links nothing.
    begun = post(site.view, "/auth/discord/link", form, {oidc.SESSION_COOKIE: cookie})
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(begun.headers["location"]).query))
    discord.challenge = query["code_challenge"]
    assert answer(site, query["state"], cookies_of(begun)[portal.OAUTH_COOKIE]).headers["location"] == (
        "/profile?m=passkey_expired"
    )
    assert (
        post(site.view, "/auth/discord/link", form | {"token": "1.x"}, {oidc.SESSION_COOKIE: cookie}).headers[
            "location"
        ]
        == "/profile?m=token"
    )


def test_a_link_from_the_profile_ends_the_replaced_identitys_sessions(
    site: Portal, issuer: Issuer, discord: Discord
) -> None:
    account_id, cookie = password_friend(site, issuer)
    form = {"token": make_token(SECRET, "methods", account_id, NOW), "current": PASSWORD}
    former = ""
    for user in ("80351110224678912", "80351110224678913"):
        discord.user = {"id": user}
        begun = post(site.view, "/auth/discord/link", form, {oidc.SESSION_COOKIE: cookie})
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(begun.headers["location"]).query))
        discord.challenge = query["code_challenge"]
        flow = cookies_of(begun)[portal.OAUTH_COOKIE]
        reply = answer(site, query["state"], flow, f"{oidc.SESSION_COOKIE}={cookie}")
        cookie = cookies_of(reply)[oidc.SESSION_COOKIE]
        if user.endswith("912"):
            # The first identity signs in (a session the friend did not make, say).
            state, flow = start(site, discord)
            former = cookies_of(answer(site, state, flow))[oidc.SESSION_COOKIE]
    assert handle(site.view, "GET", "/servers", session(former)).headers["location"] == "/signin"
    assert handle(site.view, "GET", "/servers", session(cookie)).status == 200


def test_an_unlink_of_an_ended_session_unlinks_nothing(site: Portal, issuer: Issuer, discord: Discord) -> None:
    account_id, _ = linked_friend(site, issuer, discord)
    database = database_of(site)
    account = database.account(account_id)
    assert account is not None
    database.revoke_method(account_id, "totp")
    with pytest.raises(store.StoreRefused, match="account_unknown"):
        database.unlink_identity(account_id, "discord", account.generation)
    found = database.account(account_id)
    assert found is not None and found.providers == ("discord",)
    assert database.unlink_identity(account_id, "discord").providers == ()


def test_the_friend_or_an_admin_unlinks_it(site: Portal, issuer: Issuer, discord: Discord) -> None:
    account_id, cookie = linked_friend(site, issuer, discord)
    form = {"token": make_token(SECRET, "methods", account_id, NOW), "provider": "discord"}
    reply = post(site.view, "/profile/provider", form, {oidc.SESSION_COOKIE: cookie})
    assert reply.headers["location"] == "/profile?m=provider_unlinked"
    assert handle(site.view, "GET", "/servers", session(cookie)).headers["location"] == "/signin"
    state, flow = start(site, discord)
    assert answer(site, state, flow).headers["location"] == "/signin?m=provider_unknown"
    other_id, other = linked_friend(site, issuer, discord, "Kim")
    shown = text(handle(site.view, "GET", "/accounts", session(admin(site, issuer))))
    assert 'value="unlink_provider"' in shown and "· Discord" in shown
    manage(site, admin(site, issuer), action="unlink_provider", account=other_id, provider="discord")
    assert handle(site.view, "GET", "/servers", session(other)).headers["location"] == "/signin"


def test_the_paths_need_no_session_and_are_limited(site: Portal, issuer: Issuer, discord: Discord) -> None:
    del issuer
    assert handle(site.view, "GET", "/auth/discord/callback", {"host": HOST}).status == 400
    for _ in range(portal.OAUTH_PER_MINUTE):
        handle(site.view, "GET", "/auth/discord/start", {"host": HOST, "x-real-ip": "192.0.2.4"})
    assert handle(site.view, "GET", "/auth/discord/start", {"host": HOST, "x-real-ip": "192.0.2.4"}).status == 429
    assert post(site.view, "/auth/discord/start", {"t": "x"}, {}, NOW + 60).status == 404
    del discord


def test_no_provider_without_its_settings(site: Portal, issuer: Issuer) -> None:
    del issuer
    assert "Sign in with Discord" not in text(handle(site.view, "GET", "/signin", {"host": HOST}))
    assert handle(site.view, "GET", "/auth/discord/start", {"host": HOST}).headers["location"] == "/signin"


def test_a_database_of_schema_2_gets_the_identities(tmp_path: Any) -> None:
    with sqlite3.connect(tmp_path / "portal.sqlite") as db:
        db.executescript(store.MIGRATIONS[0] + store.MIGRATIONS[1] + "PRAGMA user_version = 2;")
    database = store.Store(tmp_path / "portal.sqlite", tmp_path / "grants.csv")
    account_id, _ = database.create_account("Sam", "oscar", NOW, [])
    assert database.account(account_id) is not None
    with sqlite3.connect(tmp_path / "portal.sqlite") as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 3


def test_linking_from_the_profile_needs_the_password(site: Portal, issuer: Issuer, discord: Discord) -> None:
    account_id, cookie = password_friend(site, issuer)
    token = make_token(SECRET, "methods", account_id, NOW)
    for fields in ({"token": token}, {"token": token, "current": "wrong horse battery staple"}):
        reply = post(site.view, "/auth/discord/link", fields, {oidc.SESSION_COOKIE: cookie})
        assert reply.headers["location"] == "/profile?m=password_wrong"
        assert portal.OAUTH_COOKIE not in cookies_of(reply)
    # An account without a password (a passkey's) links through an invite alone.
    other_id, other, _ = friend_session(site, issuer, "Kim")
    shown = text(handle(site.view, "GET", "/profile", session(other)))
    assert 'action="/auth/discord/link"' not in shown and "ask a maintainer for a new invite" in shown
    fields = {"token": make_token(SECRET, "methods", other_id, NOW), "current": ""}
    reply = post(site.view, "/auth/discord/link", fields, {oidc.SESSION_COOKIE: other})
    assert reply.headers["location"] == "/profile?m=password_wrong"
    assert not discord.asked


def test_an_invite_is_linked_from_its_own_page_alone(site: Portal, issuer: Issuer, discord: Discord) -> None:
    _, token, _ = make_friend(site, issuer)
    shown = text(handle(site.view, "GET", f"/invite?t={token}", {"host": HOST}))
    assert 'action="/auth/discord/start"' in shown and f'name="t" value="{token}"' in shown
    # Another site's form, and the old link with the token in the address, link nothing.
    jar = {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "cross-site", "host": HOST}
    body = urllib.parse.urlencode({"t": token}).encode()
    assert handle(site.view, "POST", "/auth/discord/start", jar, body).status == 403
    reply = handle(site.view, "GET", f"/auth/discord/start?t={token}", {"host": HOST})
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(reply.headers["location"]).query))
    discord.challenge = query["code_challenge"]
    reply = answer(site, query["state"], cookies_of(reply)[portal.OAUTH_COOKIE])
    assert reply.headers["location"] == "/signin?m=provider_unknown"
    assert database_of(site).invite_of(token, NOW) is not None


def test_a_flow_is_its_providers_and_purposes_alone(site: Portal, issuer: Issuer, discord: Discord) -> None:
    account_id, cookie = linked_friend(site, issuer, discord)
    routes = portal.cast(portal.Portal, site.view.extensions["portal"])
    sessions = routes.sessions
    assert sessions is not None
    # A signed cookie of another provider's name, or a forged one, is no flow here.
    state = "s" * 43
    other = sessions.dump_oauth(
        {"provider": "github", "state": state, "verifier": "v" * 64, "purpose": "signin", "target": ""}
    )
    assert answer(site, state, other).status == 400
    assert answer(site, state, other[:-2] + "xx").status == 400
    # A profile's link of an account other than the session's links nothing.
    forged = sessions.dump_oauth(
        {"provider": "discord", "state": state, "verifier": "v" * 64, "purpose": "link", "target": "nobody:0"}
    )
    discord.challenge = oidc.pkce_challenge("v" * 64)
    reply = answer(site, state, forged, f"{oidc.SESSION_COOKIE}={cookie}")
    assert reply.headers["location"] == "/profile?m=passkey_expired"
    account = database_of(site).account(account_id)
    assert account is not None and account.providers == ("discord",)


def test_the_verifier_stays_in_the_signed_cookie(site: Portal, discord: Discord) -> None:
    reply = handle(site.view, "GET", "/auth/discord/start", {"host": HOST})
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(reply.headers["location"]).query))
    assert "code_verifier" not in query and query["code_challenge"] != ""
    assert query["prompt"] == "consent"
    del discord


def test_a_flow_ends_after_ten_minutes(
    site: Portal, issuer: Issuer, discord: Discord, monkeypatch: pytest.MonkeyPatch
) -> None:
    linked_friend(site, issuer, discord)
    state, flow = start(site, discord)
    # The signed cookie's age is itsdangerous's, by the wall clock.
    late = int(time.time()) + oidc.LOGIN_SECONDS + 1

    def later(_: object) -> int:
        return late

    monkeypatch.setattr(itsdangerous.timed.TimestampSigner, "get_timestamp", later)
    assert answer(site, state, flow).status == 400
    assert not [url for url in discord.asked if url.endswith("/token")][1:]


def test_unlinking_is_the_friends_own_form_alone(site: Portal, issuer: Issuer, discord: Discord) -> None:
    account_id, cookie = linked_friend(site, issuer, discord)
    jar = {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "cross-site", "host": HOST}
    fields = {"token": make_token(SECRET, "methods", account_id, NOW), "provider": "discord"}
    body = urllib.parse.urlencode(fields).encode()
    jar |= {"cookie": f"{oidc.SESSION_COOKIE}={cookie}"}
    assert handle(site.view, "POST", "/profile/provider", jar, body).status == 403
    reply = post(site.view, "/profile/provider", fields | {"token": "1.x"}, {oidc.SESSION_COOKIE: cookie})
    assert reply.headers["location"] == "/profile?m=token"
    account = database_of(site).account(account_id)
    assert account is not None and account.providers == ("discord",)


def test_nothing_without_local_accounts(tmp_path: Any) -> None:
    found = environ(tmp_path) | {
        "LOCAL_ACCOUNTS": "0",
        "OAUTH2_DISCORD_CLIENT_ID": CLIENT,
        "OAUTH2_DISCORD_CLIENT_SECRET": SECRET_TEXT,
    }
    assert not Config.from_env(found).oauth_providers
