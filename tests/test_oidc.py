"""The portal's own OpenID Connect sign-in (AUTH_MODE=oidc) against a fake issuer: discovery,
the code flow with PKCE, state and nonce, the ID token checked whole (RS256 by the issuer's keys,
HS256 with the client secret; iss, aud, azp, exp, iat, nbf, nonce, sub), the userinfo's claims, the
session cookie every mode reads (and no proxy header any more), the logout, and the settings."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring,too-many-instance-attributes

from __future__ import annotations

import base64
import hashlib
import hmac
import http.client
import io
import json
import pathlib
import urllib.error
import urllib.parse
import urllib.request
from email.message import Message
from typing import Any

import pytest
from conftest import NOW, SECRET, Portal, Reply, handle, make_config, routes_of, text

from minecraft_portal import app as portal
from minecraft_portal import control, oidc
from minecraft_portal.config import Config, ConfigError
from minecraft_portal.security import make_token

ISSUER = "https://id.example.org"
PUBLIC = "https://mc.example.org"
CLIENT_ID, CLIENT_SECRET = "portal", "client-secret-0123456789abcdefghij"
# The fake issuer's RSA key (2048 bits, made for these tests alone): its modulus and private exponent.
KEY_N = int(
    "c24c93af59b915fd4cbb8cbcec3aa05558787bbf6e1d00df9410988b0a21c184c98eb161c7675c323f53d9eb5718c71f1588"
    "d95ba8852e28966f402f80fb6b34f427d94df63cbdd587e6c512afb9d72c579f26a392549fa0ce98035116148bb0ff5a1629"
    "6469d9d69cfbe74924639d63715ceca7e21af72151e3bae94b45134468596eb9bb041f8ac7c1e3b749571294b78a4ba627af"
    "1b979d22faf561b97a8892a7dd49c8b574971b0896e76dc4f622af1eaefe965fed36570c979991363b8805992cc4ca44231f"
    "392a0be0f923a25389bed6119bb8f09ee43de29f5d39e865aa113c1e2d1fd9ea80dce6a0aa72a1e655598254d91a15662813"
    "be481dd3ff5b",
    16,
)
KEY_D = int(
    "1240f97af6d5f19feb6e8f494c74318df312d6a56465eb281613fd10caf1e2e963ba3925f382dd61871b8c9494892a63dc35"
    "101e915579c1ac686542513ecd929b018763d0a7623a465b42d67f95d9063c71224329c3337ffb08c2ff023109f2a5fac3ac"
    "3dd7c7f466a92fd06a4fc5808b2cecbad4fe2d8b7ed3034359a3f2ac479adde0ea97a9f7e4b65d66950d31f91309feb37c0e"
    "83384d24e5bf1645c13ac9fbcb698bfbd2d22d367f75b9caaf0e89ab90fcc09c57f4105b461da0f17318434cc12cf6e137f4"
    "531b76c6b8e384a20655a3b61b26cd0fc998bd404c0a0a0c296cf4abdc7eda8f99f554f9d780423226ba85da7f0c199dfb3f"
    "2c4f4141ff01",
    16,
)
KEY_E = 65537


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def rs256(message: bytes) -> bytes:
    """The fake issuer's PKCS #1 v1.5 SHA-256 signature."""
    size = (KEY_N.bit_length() + 7) // 8
    info = oidc.SHA256_INFO + hashlib.sha256(message).digest()
    encoded = b"\x00\x01" + b"\xff" * (size - len(info) - 3) + b"\x00" + info
    return pow(int.from_bytes(encoded, "big"), KEY_D, KEY_N).to_bytes(size, "big")


def jws(claims: dict[str, Any], alg: str = "RS256", kid: str = "k1", key: bytes = CLIENT_SECRET.encode()) -> str:
    head = b64(json.dumps({"alg": alg, "kid": kid, "typ": "JWT"}).encode())
    body = b64(json.dumps(claims).encode())
    signed = f"{head}.{body}".encode()
    if alg == "RS256":
        signature = rs256(signed)
    elif alg == "HS256":
        signature = hmac.new(key, signed, hashlib.sha256).digest()
    else:
        signature = b""
    return f"{head}.{body}.{b64(signature)}"


class Issuer:
    """A fake OpenID Connect issuer, as the portal's fetch reaches it: its discovery, its keys, its
    token endpoint (the code it gave, the client's Basic credentials, the PKCE verifier) and its
    userinfo. Each test changes what it answers."""

    def __init__(self) -> None:
        self.discovery: dict[str, Any] = {
            "issuer": ISSUER,
            "authorization_endpoint": f"{ISSUER}/authorize",
            "token_endpoint": f"{ISSUER}/token",
            "jwks_uri": f"{ISSUER}/jwks",
            "userinfo_endpoint": f"{ISSUER}/userinfo",
            "end_session_endpoint": f"{ISSUER}/logout",
            "code_challenge_methods_supported": ["S256"],
        }
        self.keys: list[dict[str, Any]] = [
            {"kty": "RSA", "use": "sig", "alg": "RS256", "kid": "k1", "n": b64(KEY_N.to_bytes(256, "big")), "e": "AQAB"}
        ]
        self.claims: dict[str, Any] = {"sub": "s-1", "preferred_username": "lena", "groups": ["family"]}
        self.userinfo: dict[str, Any] = {"sub": "s-1", "email": "lena@example.org", "name": "Lena L."}
        self.alg = "RS256"
        self.kid = "k1"
        self.token_status = 200
        self.challenge = ""
        self.nonce = ""
        self.asked: list[str] = []
        self.id_token_changes: dict[str, Any] = {}

    def id_token(self) -> str:
        claims = {"iss": ISSUER, "aud": CLIENT_ID, "exp": NOW + 300, "iat": NOW, "nonce": self.nonce}
        return jws(claims | self.claims | self.id_token_changes, self.alg, self.kid)

    def fetch(self, request: urllib.request.Request) -> tuple[int, bytes]:
        url = request.full_url
        self.asked.append(url)
        if url == f"{ISSUER}/.well-known/openid-configuration":
            return 200, json.dumps(self.discovery).encode()
        if url == f"{ISSUER}/jwks":
            return 200, json.dumps({"keys": self.keys}).encode()
        if url == f"{ISSUER}/token":
            form = urllib.parse.parse_qs(bytes(request.data or b"").decode())  # type: ignore[arg-type]
            basic = base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
            verifier = form["code_verifier"][0]
            assert request.get_header("Authorization") == f"Basic {basic}"
            assert form["grant_type"] == ["authorization_code"] and form["code"] == ["the-code"]
            assert form["redirect_uri"] == [f"{PUBLIC}/auth/callback"]
            assert oidc.pkce_challenge(verifier) == self.challenge
            body = {"token_type": "Bearer", "access_token": "at-1", "id_token": self.id_token()}
            return self.token_status, json.dumps(body).encode()
        if url == f"{ISSUER}/userinfo":
            assert request.get_header("Authorization") == "Bearer at-1"
            return 200, json.dumps(self.userinfo).encode()
        return 404, b"{}"


OIDC = {
    "auth_mode": "oidc",
    "public_url": PUBLIC,
    "oidc_issuer": ISSUER,
    "oidc_client_id": CLIENT_ID,
    "oidc_client_secret": CLIENT_SECRET,
}


def client_of(site: Portal) -> oidc.Client:
    client = routes_of(site.view).client
    assert client is not None
    return client


@pytest.fixture(name="issuer")
def fixture_issuer(site: Portal) -> Issuer:
    """The fake issuer, and every mode of the site signing people in with it."""
    found = Issuer()
    for mode in ("view", "decide", "packs", "imports", "control", "servers"):
        setattr(site, mode, portal.create_app(make_config(site.root, mode, **OIDC)))
    client_of(site).fetch = found.fetch
    return found


def cookies_of(reply: Any) -> dict[str, str]:
    """The cookies an answer sets (an empty value: removed)."""
    found: dict[str, str] = {}
    for header in reply.headers.getlist("Set-Cookie"):
        name, _, rest = header.partition("=")
        found[name] = rest.split(";", 1)[0]
    return found


def sign_in(site: Portal, issuer: Issuer, start_at: str = "/signin") -> tuple[Any, str]:
    """A sign-in from /signin (start_at: where it starts) to the callback: the callback's answer
    and the session cookie."""
    start = handle(site.view, "GET", start_at, {"host": "mc.example.org"})
    assert start.status == 303
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(start.headers["location"]).query))
    issuer.challenge, issuer.nonce = query["code_challenge"], query["nonce"]
    login = cookies_of(start)[oidc.LOGIN_COOKIE]
    target = f"/auth/callback?code=the-code&state={query['state']}"
    reply = handle(site.view, "GET", target, {"cookie": f"{oidc.LOGIN_COOKIE}={login}", "host": "mc.example.org"})
    return reply, cookies_of(reply).get(oidc.SESSION_COOKIE, "")


def session(cookie: str) -> dict[str, str]:
    return {"cookie": f"{oidc.SESSION_COOKIE}={cookie}", "host": "mc.example.org"}


# The sign-in.


def test_signin_goes_to_the_issuer_with_pkce_state_and_nonce(site: Portal, issuer: Issuer) -> None:
    start = handle(site.view, "GET", "/signin", {"host": "mc.example.org"})
    address = urllib.parse.urlsplit(start.headers["location"])
    query = dict(urllib.parse.parse_qsl(address.query))
    assert f"{address.scheme}://{address.netloc}{address.path}" == f"{ISSUER}/authorize"
    assert query["response_type"] == "code" and query["client_id"] == CLIENT_ID
    assert query["redirect_uri"] == f"{PUBLIC}/auth/callback" and query["scope"] == "openid profile email groups"
    assert query["code_challenge_method"] == "S256" and len(query["code_challenge"]) == 43
    assert len(query["state"]) >= 43 and len(query["nonce"]) >= 43
    [cookie] = [c for c in start.headers.getlist("Set-Cookie") if c.startswith(oidc.LOGIN_COOKIE)]
    assert all(part in cookie for part in ("Secure", "HttpOnly", "SameSite=Lax", "Path=/", "Max-Age=600"))
    assert "Domain" not in cookie
    assert issuer.asked == [f"{ISSUER}/.well-known/openid-configuration"]


def test_a_sign_in_makes_a_session_every_mode_takes(site: Portal, issuer: Issuer) -> None:
    reply, cookie = sign_in(site, issuer)
    assert reply.status == 303 and reply.headers["location"] == "/servers"
    [set_session] = [c for c in reply.headers.getlist("Set-Cookie") if c.startswith(oidc.SESSION_COOKIE)]
    assert all(part in set_session for part in ("Secure", "HttpOnly", "SameSite=Lax", "Path=/", "Max-Age=43200"))
    assert cookies_of(reply)[oidc.LOGIN_COOKIE] == ""
    shown = text(handle(site.view, "GET", "/servers", session(cookie)))
    assert "Signed in as Lena L." in shown and 'action="/signout"' in shown
    assert "<dd>lena@example.org</dd>" in text(handle(site.view, "GET", "/profile", session(cookie)))
    # A writer takes the same session (and the form's token for its person).
    status: dict[str, Any] = {
        "servers": {"main": {"server": {"state": "sleeping", "players": [], "updated": "2026-12-14T10:00:00Z"}}}
    }
    (site.root / "control-status" / "status.json").write_text(json.dumps(status))
    issuer.claims["groups"] = ["family", "maintainers"]
    (site.root / "people" / "people.json").write_text(
        json.dumps({"v": 1, "people": {"lena": {"groups": ["maintainers"]}}})
    )
    _, admin = sign_in(site, issuer)
    form = {"token": make_token(SECRET, "start", "lena", NOW), "server": "main"}
    form["instance"] = routes_of(site.control).servers().servers[0].instance
    headers = session(admin) | {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin"}
    answer = handle(site.control, "POST", "/server/start", headers, urllib.parse.urlencode(form).encode())
    assert answer.headers["location"].split("&c=")[0] == "/s/main/?m=start_asked"
    assert [r["by"] for r in control.list_requests(site.root / "control")] == ["lena"]


def test_the_proxys_headers_are_nobodys_with_the_portals_own_sign_in(site: Portal, issuer: Issuer) -> None:
    del issuer
    forged = {"remote-user": "oscar", "remote-groups": "family,maintainers", "host": "mc.example.org"}
    assert handle(site.view, "GET", "/servers", forged).headers["location"] == "/signin"
    form = urllib.parse.urlencode({"token": make_token(SECRET, "start", "oscar", NOW), "server": "main"}).encode()
    headers = forged | {"content-type": "application/x-www-form-urlencoded"}
    assert handle(site.control, "POST", "/server/start", headers, form).status == 403


def test_a_page_without_a_session_leads_to_the_sign_in(site: Portal, issuer: Issuer) -> None:
    del issuer
    for path in ("/servers", "/s/main/", "/profile", "/new"):
        assert handle(site.view, "GET", path, {"host": "mc.example.org"}).headers["location"] == "/signin"
    assert handle(site.view, "GET", "/servers", session("forged.value")).headers["location"] == "/signin"
    # The open paths stay open.
    assert handle(site.view, "GET", "/", {"host": "mc.example.org"}).status == 200
    assert handle(site.view, "GET", "/healthz").status == 200


def test_a_signed_in_stranger_is_refused_as_before(site: Portal, issuer: Issuer) -> None:
    issuer.claims["groups"] = ["guests"]
    _, cookie = sign_in(site, issuer)
    assert handle(site.view, "GET", "/servers", session(cookie)).status == 403
    assert handle(site.view, "GET", "/signin", session(cookie)).status == 403


def test_the_groups_and_name_come_from_the_userinfo_too(site: Portal, issuer: Issuer) -> None:
    issuer.claims = {"sub": "s-1"}
    issuer.userinfo = {"sub": "s-1", "preferred_username": "oscar@example.org", "groups": "family, maintainers"}
    site.view = portal.create_app(make_config(site.root, "view", user_domain="example.org", **OIDC))
    client_of(site).fetch = issuer.fetch
    _, cookie = sign_in(site, issuer)
    assert 'action="/servers/create"' in text(handle(site.view, "GET", "/new", session(cookie)))


@pytest.mark.parametrize(
    "change",
    [
        {"iss": "https://evil.example.org"},
        {"aud": "another"},
        {"aud": [CLIENT_ID, "another"]},
        {"aud": [CLIENT_ID], "azp": "another"},
        {"exp": NOW - 61},
        {"iat": NOW + 61},
        {"nbf": NOW + 61},
        {"nbf": "now"},
        {"exp": "soon"},
        {"exp": float("inf")},
        {"exp": 10**400},
        {"nonce": "änother"},
        {"nonce": "another"},
        {"sub": ""},
        {"preferred_username": "a b"},
    ],
)
def test_an_id_token_not_as_it_should_be_makes_no_session(
    site: Portal, issuer: Issuer, change: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    issuer.id_token_changes = change
    reply, cookie = sign_in(site, issuer)
    assert reply.status == 502 and not cookie and "The sign-in did not work" in text(reply)
    assert "sign-in: the" in capsys.readouterr().err


def test_an_id_token_valid_from_now_is_taken(site: Portal, issuer: Issuer) -> None:
    issuer.id_token_changes = {"nbf": NOW + 60}
    assert sign_in(site, issuer)[1]


def test_an_id_token_for_this_client_alone_is_taken(site: Portal, issuer: Issuer) -> None:
    issuer.id_token_changes = {"aud": [CLIENT_ID, "another"], "azp": CLIENT_ID}
    assert not sign_in(site, issuer)[1]
    issuer.id_token_changes = {"aud": [CLIENT_ID], "azp": CLIENT_ID}
    assert sign_in(site, issuer)[1]


def test_a_signature_that_does_not_hold_makes_no_session(site: Portal, issuer: Issuer) -> None:
    for alg, kid in (("none", "k1"), ("HS512", "k1"), ("RS256", "unknown")):
        issuer.alg, issuer.kid = alg, kid
        assert not sign_in(site, issuer)[1], alg
    # A key too small, or another kind, is no key.
    issuer.alg, issuer.kid = "RS256", "k1"
    for key in ({"kty": "RSA", "kid": "k1", "n": b64(b"\x01" * 128), "e": "AQAB"}, {"kty": "EC", "kid": "k1"}):
        issuer.keys = [key]
        client_of(site).keys = None
        client_of(site).keys_fetched -= oidc.REFRESH_SECONDS
        assert not sign_in(site, issuer)[1]
        assert issuer.asked[-3] == f"{ISSUER}/jwks"


def test_claims_changed_after_signing_are_refused(issuer: Issuer, site: Portal) -> None:
    client = client_of(site)
    issuer.nonce = "n"
    head, _, signature = issuer.id_token().split(".")
    forged = b64(json.dumps({"iss": ISSUER, "aud": CLIENT_ID, "exp": NOW + 300, "iat": NOW, "nonce": "n"}).encode())
    with pytest.raises(oidc.SignInFailed, match="signature"):
        client.check_id_token(f"{head}.{forged}.{signature}", "n")
    with pytest.raises(oidc.SignInFailed, match="no JWS"):
        client.check_id_token("a.b", "n")
    with pytest.raises(oidc.SignInFailed, match="base64url"):
        client.check_id_token("a.b.c$", "n")


def test_the_algorithm_is_the_one_chosen(site: Portal, issuer: Issuer) -> None:
    issuer.alg = "HS256"
    assert not sign_in(site, issuer)[1]
    site.view = portal.create_app(make_config(site.root, "view", oidc_algorithm="HS256", **OIDC))
    client_of(site).fetch = issuer.fetch
    assert sign_in(site, issuer)[1]
    issuer.alg = "RS256"
    assert not sign_in(site, issuer)[1]


def test_a_new_signing_key_is_fetched_once_for_its_key_id(site: Portal, issuer: Issuer) -> None:
    assert sign_in(site, issuer)[1]
    issuer.keys = [dict(issuer.keys[0], kid="k2")]
    issuer.kid = "k2"
    # The keys were fetched just now: not again within REFRESH_SECONDS.
    assert not sign_in(site, issuer)[1]
    client_of(site).keys_fetched -= oidc.REFRESH_SECONDS
    assert sign_in(site, issuer)[1]
    assert issuer.asked.count(f"{ISSUER}/jwks") == 2


def test_the_userinfo_of_another_sub_makes_no_session(site: Portal, issuer: Issuer) -> None:
    issuer.userinfo["sub"] = "s-2"
    assert not sign_in(site, issuer)[1]


def test_a_token_endpoint_that_refuses_makes_no_session(site: Portal, issuer: Issuer) -> None:
    issuer.token_status = 400
    assert sign_in(site, issuer)[0].status == 502


def test_an_answer_of_another_sign_in_or_none_is_refused(site: Portal, issuer: Issuer) -> None:
    start = handle(site.view, "GET", "/signin", {"host": "mc.example.org"})
    login = cookies_of(start)[oidc.LOGIN_COOKIE]
    cookie = {"cookie": f"{oidc.LOGIN_COOKIE}={login}", "host": "mc.example.org"}
    for target, headers in (
        ("/auth/callback?code=the-code&state=another", cookie),
        ("/auth/callback?code=the-code&state=x", {"host": "mc.example.org"}),
    ):
        reply = handle(site.view, "GET", target, headers)
        assert reply.status == 400 and not cookies_of(reply).get(oidc.SESSION_COOKIE)
    state = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(start.headers["location"]).query))["state"]
    denied = handle(site.view, "GET", f"/auth/callback?error=access_denied&state={state}", cookie)
    assert denied.status == 403 and not cookies_of(denied).get(oidc.SESSION_COOKIE)
    assert f"{ISSUER}/token" not in issuer.asked


def test_a_discovery_of_another_issuer_or_without_pkce_is_refused(site: Portal, issuer: Issuer) -> None:
    issuer.discovery["issuer"] = "https://evil.example.org"
    assert handle(site.view, "GET", "/signin", {"host": "mc.example.org"}).status == 502
    issuer.discovery["issuer"] = ISSUER
    issuer.discovery["code_challenge_methods_supported"] = ["plain"]
    assert handle(site.view, "GET", "/signin", {"host": "mc.example.org"}).status == 502
    issuer.discovery["code_challenge_methods_supported"] = ["S256"]
    issuer.discovery["token_endpoint"] = "http://id.example.org/token"
    assert handle(site.view, "GET", "/signin", {"host": "mc.example.org"}).status == 502


def sign_out(site: Portal, cookie: str, token: str | None = None, **headers: str) -> Reply:
    form = {"token": make_token(SECRET, "sign-out", "lena", NOW) if token is None else token}
    all_headers = session(cookie) | {"content-type": "application/x-www-form-urlencoded"} | headers
    return handle(site.view, "POST", "/signout", all_headers, urllib.parse.urlencode(form).encode())


def test_sign_out_ends_the_session_at_the_issuer_too(site: Portal, issuer: Issuer) -> None:
    _, cookie = sign_in(site, issuer)
    shown = text(handle(site.view, "GET", "/servers", session(cookie)))
    assert '<form class="sign-out-form" method="post" action="/signout">' in shown
    assert handle(site.view, "GET", "/signout", session(cookie)).status == 405
    assert sign_out(site, cookie, token="1.x").status == 403
    assert sign_out(site, cookie, **{"sec-fetch-site": "cross-site"}).status == 403
    reply = sign_out(site, cookie)
    address = urllib.parse.urlsplit(reply.headers["location"])
    query = dict(urllib.parse.parse_qsl(address.query))
    assert f"{address.scheme}://{address.netloc}{address.path}" == f"{ISSUER}/logout"
    assert query["post_logout_redirect_uri"] == f"{PUBLIC}/" and query["client_id"] == CLIENT_ID
    assert query["id_token_hint"].count(".") == 2
    assert cookies_of(reply)[oidc.SESSION_COOKIE] == ""
    # An issuer without a logout: the front page.
    del issuer.discovery["end_session_endpoint"]
    client_of(site).found = None
    assert sign_out(site, cookie).headers["location"] == f"{PUBLIC}/"


def test_the_proxy_mode_has_no_sign_in_routes(site: Portal) -> None:
    for path in ("/auth/callback", "/signout"):
        assert handle(site.view, "GET", path, {"host": "mc.example.org"}).status == 404


# The pieces.


def test_rsa_verify_takes_only_the_exact_encoding() -> None:
    message = b"hello"
    signature = rs256(message)
    assert oidc.rsa_verify(KEY_N, KEY_E, message, signature)
    assert not oidc.rsa_verify(KEY_N, KEY_E, b"other", signature)
    assert not oidc.rsa_verify(KEY_N, KEY_E, message, signature[1:])
    assert not oidc.rsa_verify(KEY_N, KEY_E, message, (KEY_N + 1).to_bytes(256, "big"))


def test_the_session_cookie_holds_only_what_it_was_made_with() -> None:
    sessions = oidc.Sessions(SECRET, 12)
    person = oidc.Person("lena", frozenset({"family"}), "lena@example.org", "Lena")
    value = sessions.dump_session(person, "a.b.c")
    assert sessions.load_session(value) == (person, "a.b.c")
    assert sessions.load_session(value[:-2] + "xx") is None
    assert oidc.Sessions(b"another-secret-0123456789abcdef!!", 12).load_session(value) is None
    assert sessions.load_login(value) is None and sessions.load_session("x" * 5000) is None
    assert sessions.load_session(sessions.dump_session(person, "t" * 3000)) == (person, "")


class Opener:  # pylint: disable=too-few-public-methods  # urllib's opener, as fetch_https calls it
    """An opener that answers with answer (or raises it)."""

    def __init__(self, answer: Any) -> None:
        self.answer = answer

    def open(self, request: urllib.request.Request, timeout: float) -> Any:
        assert timeout == oidc.FETCH_SECONDS and str(request.get_header("User-agent", "")).startswith("minecraft")
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


class Body:
    """An answer of 200 with body."""

    status = 200

    def __init__(self, body: bytes) -> None:
        self.body = body

    def read(self, size: int) -> bytes:
        return self.body[:size]

    def __enter__(self) -> Body:
        return self

    def __exit__(self, *_: object) -> None:
        return None


class BrokenBody(io.BytesIO):
    """An error answer's body that breaks off."""

    def read(self, size: int | None = -1) -> bytes:
        raise http.client.IncompleteRead(b"")


def test_the_issuer_is_reached_over_https_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(oidc.SignInFailed, match="https"):
        oidc.fetch_https(urllib.request.Request("http://id.example.org/"))
    answers: list[tuple[Any, tuple[int, bytes] | None]] = [
        (Body(b"{}"), (200, b"{}")),
        (OSError("down"), None),
        (http.client.IncompleteRead(b"{"), None),
        (http.client.BadStatusLine("x"), None),
        (urllib.error.HTTPError("https://id.example.org/", 500, "Error", Message(), BrokenBody()), None),
        (Body(b"x" * 300_000), None),
    ]
    for answer, wanted in answers:

        def opener(*_: object, found: Any = answer) -> Opener:
            return Opener(found)

        monkeypatch.setattr(urllib.request, "build_opener", opener)
        if wanted is None:
            with pytest.raises(oidc.SignInFailed):
                oidc.fetch_https(urllib.request.Request("https://id.example.org/"))
        else:
            assert oidc.fetch_https(urllib.request.Request("https://id.example.org/")) == wanted


# The settings.


@pytest.fixture(name="secrets")
def fixture_secrets(tmp_path: pathlib.Path) -> dict[str, str]:
    (tmp_path / "secret").write_text("s" * 40)
    (tmp_path / "oidc").write_text(CLIENT_SECRET + "\n")
    return {
        "SECRET_FILE": str(tmp_path / "secret"),
        "AUTH_MODE": "oidc",
        "PUBLIC_URL": "https://mc.example.org/",
        "OIDC_ISSUER": ISSUER,
        "OIDC_CLIENT_ID": CLIENT_ID,
        "OIDC_CLIENT_SECRET_FILE": str(tmp_path / "oidc"),
    }


def test_the_oidc_settings(secrets: dict[str, str]) -> None:
    config = Config.from_env(secrets | {"OIDC_SCOPES": "openid,email", "OIDC_GROUPS_CLAIM": "roles"})
    assert (config.auth_mode, config.public_url, config.oidc_issuer) == ("oidc", PUBLIC, ISSUER)
    assert (config.oidc_client_id, config.oidc_client_secret) == (CLIENT_ID, CLIENT_SECRET)
    assert config.oidc_scopes == ("openid", "email") and config.oidc_groups_claim == "roles"
    assert config.oidc_user_claim == "preferred_username" and config.session_hours == 12
    # A writer reads the session alone: no client of its own needed.
    writer = Config.from_env({"SECRET_FILE": secrets["SECRET_FILE"], "AUTH_MODE": "oidc", "MODE": "control"})
    assert writer.auth_mode == "oidc" and not writer.oidc_client_secret
    assert Config.from_env({"SECRET_FILE": secrets["SECRET_FILE"]}).auth_mode == "proxy"
    # The proxy mode reads no sign-in setting: one left over stops nothing.
    assert Config.from_env({"SECRET_FILE": secrets["SECRET_FILE"], "SESSION_HOURS": "x"}).session_hours == 12
    assert Config.from_env(secrets | {"OIDC_ALGORITHM": "HS256"}).oidc_algorithm == "HS256"


@pytest.mark.parametrize(
    "changes",
    [
        {"AUTH_MODE": "saml"},
        {"PUBLIC_URL": ""},
        {"PUBLIC_URL": "http://mc.example.org"},
        {"PUBLIC_URL": "https://mc.example.org/portal"},
        {"OIDC_ISSUER": "http://id.example.org"},
        {"OIDC_ISSUER": "https://id.example.org/?x=1"},
        {"OIDC_CLIENT_ID": ""},
        {"OIDC_CLIENT_SECRET_FILE": "/nonexistent"},
        {"OIDC_SCOPES": "profile email"},
        {"OIDC_SCOPES": 'openid "x"'},
        {"OIDC_USER_CLAIM": "a b"},
        {"SIGN_OUT_URL": "https://auth.example.org/logout"},
        {"SESSION_HOURS": "0"},
        {"OIDC_ALGORITHM": "none"},
        {"OIDC_ALGORITHM": "HS256", "OIDC_CLIENT_SECRET_FILE": "/dev/null"},
    ],
)
def test_an_unusable_oidc_setting_is_refused(secrets: dict[str, str], changes: dict[str, str]) -> None:
    with pytest.raises(ConfigError):
        Config.from_env(secrets | changes)


def test_an_empty_or_short_client_secret_is_refused(secrets: dict[str, str], tmp_path: pathlib.Path) -> None:
    (tmp_path / "oidc").write_text("\n")
    with pytest.raises(ConfigError, match="client secret"):
        Config.from_env(secrets)
    (tmp_path / "oidc").write_text("short")
    assert Config.from_env(secrets).oidc_client_secret == "short"
    with pytest.raises(ConfigError, match="at least 32"):
        Config.from_env(secrets | {"OIDC_ALGORITHM": "HS256"})
