"""People and roles by configuration: the proxy's identity headers by name (HEADER_USER, ...;
only those are read), the players' and admins' groups as lists (PLAYER_GROUPS, ADMIN_GROUPS, with
FAMILY_GROUP and MAINTAINER_GROUP their fallbacks), and the Minecraft names on each person's own
profile page (PROFILES_DIR): checked, looked up at Mojang (MOJANG_CHECK, kept a while), held by
one person alone, people.json's names winning, and counted for a start only where their person
may claim them."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import http.client
import io
import json
import pathlib
import re
import urllib.error
import urllib.request
from typing import Any

import pytest
from conftest import (
    HOST,
    NOW,
    PEOPLE,
    SECRET,
    Portal,
    family,
    handle,
    maintainer,
    make_config,
    people,
    routes_of,
    stranger,
    text,
)
from flask import Flask

from minecraft_portal import app as portal
from minecraft_portal import control, profiles
from minecraft_portal.config import Config, ConfigError
from minecraft_portal.imports import stamp
from minecraft_portal.security import make_token


@pytest.fixture(name="secret")
def fixture_secret(tmp_path: pathlib.Path) -> str:
    path = tmp_path / "secret"
    path.write_text("s" * 40 + "\n")
    return str(path)


# The settings.


def test_the_lists_take_the_place_of_the_single_groups(secret: str) -> None:
    config = Config.from_env({"SECRET_FILE": secret, "FAMILY_GROUP": "fam", "MAINTAINER_GROUP": "admins"})
    assert (config.player_groups, config.admin_groups) == ({"fam"}, {"admins"})
    config = Config.from_env(
        {
            "SECRET_FILE": secret,
            "FAMILY_GROUP": "fam",
            "PLAYER_GROUPS": "players, kids",
            "ADMIN_GROUPS": "ops,admins",
            "HEADER_USER": "X-Forwarded-User",
            "HEADER_GROUPS": "X-Forwarded-Groups",
            "HEADER_EMAIL": "X-Forwarded-Email",
            "HEADER_NAME": "X-Forwarded-Preferred-Username",
            "PROFILES_DIR": "/data/profiles",
            "MOJANG_CHECK": "0",
        }
    )
    assert (config.player_groups, config.admin_groups) == ({"players", "kids"}, {"ops", "admins"})
    assert (config.header_user, config.header_groups) == ("X-Forwarded-User", "X-Forwarded-Groups")
    assert (config.header_email, config.header_name) == ("X-Forwarded-Email", "X-Forwarded-Preferred-Username")
    assert config.profiles_dir == pathlib.Path("/data/profiles") and not config.mojang_check


@pytest.mark.parametrize(
    "changes",
    [
        {"ADMIN_GROUPS": "ops,a b"},
        {"PLAYER_GROUPS": "x" * 65},
        {"HEADER_USER": "Host"},
        {"HEADER_USER": "Cookie"},
        {"HEADER_GROUPS": "Remote_Groups"},
        {"HEADER_EMAIL": "X-Real-Ip"},
        {"HEADER_NAME": "Remote Name"},
        {"HEADER_NAME": "remote-user"},
        {"HEADER_USER": "-User"},
        {"MOJANG_CHECK": "yes"},
    ],
)
def test_an_unusable_people_setting_is_refused(secret: str, changes: dict[str, str]) -> None:
    with pytest.raises(ConfigError):
        Config.from_env({"SECRET_FILE": secret} | changes)


# The identity headers by name.


def renamed(site: Portal, mode: str = "view", **changes: Any) -> Flask:
    """A mode reading oauth2-proxy's headers in place of the Remote-* ones."""
    headers = {
        "header_user": "X-Forwarded-User",
        "header_groups": "X-Forwarded-Groups",
        "header_email": "X-Forwarded-Email",
        "header_name": "X-Forwarded-Preferred-Username",
    }
    return portal.create_app(make_config(site.root, mode, **(headers | changes)))


def test_only_the_configured_headers_name_the_person(site: Portal) -> None:
    view = renamed(site)
    signed_in = {"x-forwarded-user": "oscar", "x-forwarded-groups": "family,maintainers", "host": HOST}
    shown = text(handle(view, "GET", "/new", signed_in | {"x-forwarded-preferred-username": "Oscar O."}))
    assert "Signed in as Oscar O." in shown and 'action="/servers/create"' in shown
    # The Remote-* headers of before are no one's now: a visitor's own copies change nothing.
    assert handle(view, "GET", "/servers", maintainer()).status == 403
    shown = text(handle(view, "GET", "/new", maintainer() | {"x-forwarded-user": "alice"}))
    assert "This page is only for friends." in shown
    member = {"x-forwarded-user": "alice", "x-forwarded-groups": "family", "remote-groups": "maintainers"}
    assert handle(view, "GET", "/new", member | {"host": HOST}).status == 403
    assert handle(view, "GET", "/servers", member | {"host": HOST}).status == 200


def test_a_renamed_user_header_is_refused_as_remote_user_was(site: Portal, capsys: pytest.CaptureFixture[str]) -> None:
    view = renamed(site)
    response = handle(view, "GET", "/servers", {"x-forwarded-user": "a b", "x-forwarded-groups": "family"})
    assert response.status == 403 and "Your account name cannot be used here" in text(response)
    assert "refused: a X-Forwarded-User the portal cannot use: copies=1" in capsys.readouterr().err


def test_a_request_keeps_the_renamed_mail_header(site: Portal) -> None:
    view = renamed(site)
    headers = {"x-forwarded-user": "lena", "x-forwarded-groups": "family", "x-forwarded-email": "lena@example.org"}
    form = {"token": make_token(SECRET, "request", "lena", NOW), "server": "main", "name": "Lena_1", "kind": "self"}
    form |= {"instance": routes_of(view).servers().servers[0].instance}
    body = "&".join(f"{key}={value}" for key, value in form.items()).encode()
    all_headers = headers | {"content-type": "application/x-www-form-urlencoded", "host": HOST}
    assert handle(view, "POST", "/join", all_headers, body).headers["location"] == "/s/main/join?m=requested"
    [state] = site.states()
    assert (state["requested_by"], state["requested_by_email"]) == ("lena", "lena@example.org")


# The groups as lists.


def test_any_of_the_admin_or_player_groups_is_enough(site: Portal) -> None:
    groups = {"admin_groups": frozenset({"ops", "admins"}), "player_groups": frozenset({"players", "kids"})}
    site.view = portal.create_app(make_config(site.root, "view", **groups))
    site.servers = portal.create_app(make_config(site.root, "servers", **groups))
    people(
        site.root,
        {"oscar": {"groups": ["players", "ops"]}, "kim": {"groups": ["kids"]}, "dora": {"groups": ["admins"]}},
    )
    ops = {"remote-user": "oscar", "remote-groups": "ops", "host": HOST}
    assert 'action="/servers/create"' in text(site.get("/new", ops))
    assert "<dt>Owner</dt><dd>oscar</dd>" in text(site.get("/s/main/", ops))
    kid = {"remote-user": "kim", "remote-groups": "kids", "host": HOST}
    assert site.get("/servers", kid).status == 200 and site.get("/new", kid).status == 403
    # The old single groups are no one's once the lists are set.
    assert site.get("/servers", maintainer()).status == 403
    # A grant offers people.json's players, a transfer its admins (any of the groups).
    access = text(site.get("/s/creative/access", ops))
    assert '<option value="kim">' in access and '<option value="dora">' in access
    response = site.post("/servers/grant", ops, server="creative", person="kim")
    assert "m=grant_asked" in response.headers["location"]


# The profile page.


def with_profiles(site: Portal, lookup: Any = None, **changes: Any) -> pathlib.Path:
    """view and control keeping profiles in <root>/profiles (view: Mojang's lookup faked by lookup,
    a dict of name to its answer; a name missing is unknown)."""
    folder = site.root / "profiles"
    folder.mkdir(exist_ok=True)
    site.view = portal.create_app(make_config(site.root, "view", profiles_dir=folder, **changes))
    site.control = portal.create_app(make_config(site.root, "control", profiles_dir=folder, **changes))
    answers: dict[str, Any] = lookup or {}

    def fake(name: str) -> bool:
        calls.append(name)
        answer = answers.get(name, False)
        if isinstance(answer, Exception):
            raise answer
        return bool(answer)

    calls: list[str] = []
    routes_of(site.view).name_check = profiles.NameCheck(fake, clock=lambda: 0.0)
    setattr(site, "lookups", calls)
    return folder


def save(site: Portal, headers: dict[str, str], names: str, token: str | None = None) -> str:
    if token is None:
        response = site.post("/profile", headers, purpose="profile", server=None, minecraft=names)
    else:
        response = site.post("/profile", headers, purpose="profile", server=None, minecraft=names, token=token)
    assert response.status == 303, response.status
    return response.headers["location"]


def test_the_profile_shows_who_the_sign_in_says(site: Portal) -> None:
    shown = text(site.get("/profile", family("lena") | {"remote-name": "Lena L."}))
    assert "<dd>Lena L.</dd>" in shown and "<dd><code>lena</code></dd>" in shown
    assert "<dd>lena@example.org</dd>" in shown and "one of the friends" in shown
    assert "This portal does not keep Minecraft names on profiles." in shown and 'action="/profile"' not in shown
    assert '<a class="chip" href="/profile"' in shown and 'aria-current="page"' in shown
    assert "a maintainer of every server" in text(site.get("/profile", maintainer()))
    assert site.get("/profile", stranger()).status == 403
    assert save(site, family("lena"), "Lena_1") == "/profile?m=profile_off"


def test_a_person_saves_their_own_names(site: Portal) -> None:
    folder = with_profiles(site, {"Lena_1": True, "lena_two": True})
    shown = text(site.get("/profile", family("lena")))
    assert 'action="/profile"' in shown and "Each new name is looked up at Mojang first." in shown
    assert save(site, family("lena"), "Lena_1, lena_two lena_1") == "/profile?m=profile_saved"
    [entry] = json.loads((folder / "profiles.json").read_text())
    assert entry == {"user": "lena", "minecraft": ["Lena_1", "lena_two"], "updated": stamp(NOW)}
    assert "<strong>Lena_1</strong>" in text(site.get("/profile?m=profile_saved", family("lena")))
    # Names held already are not looked up again; an empty form removes them.
    assert save(site, family("lena"), "lena_two") == "/profile?m=profile_saved"
    assert getattr(site, "lookups") == ["Lena_1", "lena_two"]
    assert save(site, family("lena"), "") == "/profile?m=profile_saved"
    assert json.loads((folder / "profiles.json").read_text()) == []


@pytest.mark.parametrize(
    ("names", "key"),
    [
        ("ab", "profile_name"),
        ("Lena-1", "profile_name"),
        ("a" * 17, "profile_name"),
        ("Aa_1 Bb_1 Cc_1 Dd_1 Ee_1 Ff_1", "profile_many"),
        ("Alex", "profile_taken"),
        ("steve", "profile_taken"),
        ("Nobody_1", "profile_unknown"),
    ],
)
def test_a_name_that_cannot_be_kept_is_refused(site: Portal, names: str, key: str) -> None:
    folder = with_profiles(site, {"Aa_1": True, "Alex": True, "steve": True})
    assert save(site, family("lena"), names) == f"/profile?m={key}"
    assert not (folder / "profiles.json").exists() or json.loads((folder / "profiles.json").read_text()) == []


def test_a_name_is_held_by_one_person_alone(site: Portal) -> None:
    folder = with_profiles(site, {"Lena_1": True})
    assert save(site, family("lena"), "Lena_1") == "/profile?m=profile_saved"
    assert save(site, family("bob"), "LENA_1") == "/profile?m=profile_taken"
    assert [entry["user"] for entry in json.loads((folder / "profiles.json").read_text())] == ["lena"]


def test_the_hosts_names_win_over_a_profile(site: Portal) -> None:
    folder = with_profiles(site, {"Other_1": True})
    shown = text(site.get("/profile", family("alice")))
    assert "<strong>Steve</strong>" in shown and "a maintainer changes them" in shown
    assert 'action="/profile"' not in shown
    assert save(site, family("alice"), "Other_1") == "/profile?m=profile_host"
    # A profile saved before the host named any is passed over once it does.
    assert save(site, family("lena"), "Other_1") == "/profile?m=profile_saved"
    people(site.root, PEOPLE | {"lena": {"groups": ["family"], "minecraft": ["Lena_H"]}})
    shown = text(site.get("/profile", family("lena")))
    assert "<strong>Lena_H</strong>" in shown and "Other_1" not in shown
    assert (folder / "profiles.json").exists()


def test_the_profile_form_checks_like_every_form(site: Portal) -> None:
    with_profiles(site, {"Lena_1": True})
    assert save(site, family("lena"), "Lena_1", token="1.x") == "/profile?m=token"
    cross = site.post(
        "/profile", family("lena") | {"sec-fetch-site": "cross-site"}, purpose="profile", server=None, minecraft="x"
    )
    assert cross.status == 403
    assert site.post("/profile", stranger(), purpose="profile", server=None, minecraft="Lena_1").status == 403
    site.view = portal.create_app(
        make_config(site.root, "view", profiles_dir=site.root / "profiles", read_only=True, mojang_check=False)
    )
    assert "read-only" in text(site.get("/profile", family("lena"))) and 'action="/profile"' not in text(
        site.get("/profile", family("lena"))
    )
    assert save(site, family("lena"), "Lena_1") == "/profile?m=read_only"


def test_without_mojang_nothing_is_looked_up(site: Portal) -> None:
    with_profiles(site, {}, mojang_check=False)
    shown = text(site.get("/profile", family("lena")))
    assert "looked up at Mojang" not in shown
    assert save(site, family("lena"), "Anyone_1") == "/profile?m=profile_saved"
    assert getattr(site, "lookups") == []


def test_a_lookup_that_fails_changes_nothing(site: Portal, capsys: pytest.CaptureFixture[str]) -> None:
    folder = with_profiles(site, {"Lena_1": profiles.CheckFailed("Mojang answered 429")})
    assert save(site, family("lena"), "Lena_1") == "/profile?m=profile_check_failed"
    assert not (folder / "profiles.json").exists()
    assert "profile: a Minecraft name was not looked up: Mojang answered 429" in capsys.readouterr().err


def test_a_broken_profiles_file_is_a_503(site: Portal) -> None:
    folder = with_profiles(site)
    (folder / "profiles.json").write_text(json.dumps([{"user": "lena", "minecraft": ["a b"], "updated": "x"}]))
    assert site.get("/profile", family("lena")).status == 503
    entry = {"user": "lena", "minecraft": ["Lena_1"], "updated": stamp(NOW)}
    (folder / "profiles.json").write_text(json.dumps([entry, entry]))
    assert site.get("/profile", family("lena")).status == 503


# Who may start a server with a profile's name.


def sleeping(site: Portal) -> None:
    entry: dict[str, Any] = {"server": {"state": "sleeping", "players": [], "updated": stamp(NOW)}}
    (site.root / "control-status" / "status.json").write_text(json.dumps({"servers": {"creative": entry}}))


def approve(site: Portal, user: str, name: str, kind: str) -> None:
    assert site.post("/join", family(user), server="creative", name=name, kind=kind).status == 303
    [state] = [s for s in site.states("creative") if s["name"] == name]
    site.post("/join/decide", maintainer(), server="creative", id=state["id"], name=name, action="approve")


def test_a_profile_name_counts_for_a_sign_up_its_person_made(site: Portal) -> None:
    with_profiles(site, {"Bob_1": True, "Bob_Alt": True})
    sleeping(site)
    # alice asked for Bob_1 as her friend: bob saying it is his proves nothing (no account check).
    approve(site, "alice", "Bob_1", "friend")
    assert save(site, family("bob"), "Bob_1 Bob_Alt") == "/profile?m=profile_saved"
    assert site.post("/server/start", family("bob"), server="creative").headers["location"].endswith("start_whitelist")
    # bob asked for his other account himself (as a friend's): that one counts.
    approve(site, "bob", "Bob_Alt", "friend")
    assert 'action="/server/start"' in text(site.get("/s/creative/", family("bob")))
    response = site.post("/server/start", family("bob"), server="creative")
    assert response.headers["location"].split("&c=")[0] == "/s/creative/?m=start_asked"
    assert [r["by"] for r in control.list_requests(site.root / "control")] == ["bob"]


def test_a_profile_name_the_host_gives_another_person_later_is_not_its_any_more(site: Portal) -> None:
    folder = with_profiles(site, {"Bob_Alt": True})
    sleeping(site)
    assert save(site, family("bob"), "Bob_Alt") == "/profile?m=profile_saved"
    approve(site, "bob", "Bob_Alt", "friend")
    people(site.root, PEOPLE | {"lena": {"groups": ["family"], "minecraft": ["bob_alt"]}})
    assert "Bob_Alt" not in text(site.get("/profile", family("bob")))
    assert site.post("/server/start", family("bob"), server="creative").headers["location"].endswith("start_whitelist")
    assert "Bob_Alt" in (folder / "profiles.json").read_text()


def test_the_join_page_offers_the_persons_first_name(site: Portal) -> None:
    def offered(user: str) -> str:
        shown = text(site.get("/s/creative/join", family(user)))
        found = re.search(r'<input type="text" id="join-name"[^>]*>', shown)
        assert found is not None
        value = re.search(r'value="([^"]*)"', found.group(0))
        return value.group(1) if value else ""

    with_profiles(site, {"Bob_1": True})
    assert offered("bob") == ""
    save(site, family("bob"), "Bob_1")
    assert (offered("bob"), offered("alice")) == ("Bob_1", "Steve")


def test_a_person_has_a_few_names_looked_up_an_hour(site: Portal) -> None:
    with_profiles(site, {f"Name_{index}": True for index in range(20)})
    for index in range(0, 10, 5):
        names = " ".join(f"Name_{index + offset}" for offset in range(5))
        assert save(site, family("bob"), names) == "/profile?m=profile_saved"
    assert save(site, family("bob"), "Name_11") == "/profile?m=profile_rate"
    assert save(site, family("lena"), "Name_12") == "/profile?m=profile_saved"


def test_a_profile_name_of_another_persons_own_sign_up_lets_nobody_start(site: Portal) -> None:
    with_profiles(site, {"Lena_1": True})
    sleeping(site)
    approve(site, "lena", "Lena_1", "self")
    # lena has no profile: her own sign-up is hers; bob claims its name, which counts for nobody else.
    assert save(site, family("bob"), "Lena_1") == "/profile?m=profile_saved"
    assert site.post("/server/start", family("bob"), server="creative").headers["location"].endswith("start_whitelist")
    assert "start_asked&c=" in site.post("/server/start", family("lena"), server="creative").headers["location"]


# Mojang's lookup itself.


class Answer(io.BytesIO):
    """urlopen's answer: a status and a body."""

    def __init__(self, status: int, body: bytes) -> None:
        super().__init__(body)
        self.status = status


@pytest.mark.parametrize(
    ("answer", "wanted"),
    [
        (Answer(200, b'{"id": "069a79f444e94726a5befca90e38aaf5", "name": "Notch"}'), True),
        (Answer(200, b'{"id": "x", "name": "Other"}'), False),
        (Answer(204, b""), False),
        (urllib.error.HTTPError("u", 404, "Not Found", None, None), False),  # type: ignore[arg-type]
        (urllib.error.HTTPError("u", 429, "Too Many", None, None), None),  # type: ignore[arg-type]
        (urllib.error.URLError("no network"), None),
        (TimeoutError("timed out"), None),
        (http.client.IncompleteRead(b"{"), None),
        (Answer(200, b"not json"), None),
        (Answer(200, b"x" * 5000), None),
        (Answer(500, b""), None),
        (urllib.error.HTTPError("u", 302, "Found", None, None), None),  # type: ignore[arg-type]
    ],
)
def test_mojangs_answers(monkeypatch: pytest.MonkeyPatch, answer: Any, wanted: bool | None) -> None:
    asked: list[tuple[str, float]] = []

    def urlopen(request: urllib.request.Request, timeout: float) -> Answer:
        asked.append((request.full_url, timeout))
        if isinstance(answer, Exception):
            raise answer
        assert isinstance(answer, Answer)
        return answer

    monkeypatch.setattr(profiles.OPENER, "open", urlopen)
    if wanted is None:
        with pytest.raises(profiles.CheckFailed):
            profiles.mojang_lookup("Notch")
    else:
        assert profiles.mojang_lookup("Notch") is wanted
    assert asked == [("https://api.mojang.com/users/profiles/minecraft/Notch", profiles.CHECK_SECONDS)]


def test_no_more_lookups_at_once_than_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(profiles, "CHECK_SECONDS", 0.01)
    for _ in range(profiles.LOOKUPS_AT_ONCE):
        profiles.LOOKUPS.acquire()  # pylint: disable=consider-using-with  # released below
    try:
        with pytest.raises(profiles.CheckFailed, match="at once"):
            profiles.mojang_lookup("Notch")
    finally:
        for _ in range(profiles.LOOKUPS_AT_ONCE):
            profiles.LOOKUPS.release()


def test_no_redirect_is_followed() -> None:
    handler = profiles.NoRedirect()
    assert handler.redirect_request(None, None, 302, "Found", {}, "https://elsewhere.example/") is None


def test_the_lookups_answers_are_kept_a_while() -> None:
    calls: list[str] = []
    now = [0.0]

    def lookup(name: str) -> bool:
        calls.append(name)
        return name == "Found_1"

    check = profiles.NameCheck(lookup, clock=lambda: now[0])
    assert check.exists("Found_1") and check.exists("found_1") and not check.exists("Missing_1")
    assert calls == ["Found_1", "Missing_1"]
    now[0] = profiles.MISSING_SECONDS + 1
    assert not check.exists("Missing_1") and check.exists("Found_1")
    assert calls == ["Found_1", "Missing_1", "Missing_1"]
    for index in range(profiles.CACHE_MAX + 5):
        check.exists(f"Name_{index}")
    assert len(check.cache) == profiles.CACHE_MAX
