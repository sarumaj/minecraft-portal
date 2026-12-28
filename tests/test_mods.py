"""A server's extra mods: the mod target servers-status reports, the list (mods.json) control
writes and view shows, the signed offers, the search at Modrinth (a fake one here: no network),
the join page's list, and everything off without MODS_DIR or a target."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import pathlib
import urllib.parse
from typing import Any

import pytest
from conftest import (
    INSTANCES,
    NOW,
    SECRET,
    Portal,
    Reply,
    family,
    maintainer,
    make_config,
    servers_status,
    stranger,
    text,
)

from minecraft_portal import app as portal
from minecraft_portal import mods
from minecraft_portal.config import Config, ConfigError
from minecraft_portal.imports import stamp
from minecraft_portal.servers import ModTarget, Server

TARGET = {"loader": "fabric", "minecraft": "1.21.4"}
SODIUM = {
    "project_id": "AANobbMI",
    "slug": "sodium",
    "title": "Sodium",
    "description": "A modern rendering engine.",
    "icon_url": "https://cdn.modrinth.com/data/AANobbMI/icon.png",
    "downloads": 51234567,
    "client_side": "required",
    "server_side": "optional",
}
LITHIUM = {
    "project_id": "gvQqBUqZ",
    "slug": "lithium",
    "title": "Lithium",
    "description": "Optimises the game.",
    "icon_url": "https://evil.example.org/track.png",
    "downloads": 100,
    "client_side": "optional",
    "server_side": "required",
}
CLIENT_ONLY = SODIUM | {"project_id": "zzzzzzzz", "slug": "shaders", "server_side": "unsupported"}
VERSIONS = [
    {
        "id": "Yp8wLY1P",
        "version_number": "mc1.21.4-0.6.5-fabric",
        "version_type": "release",
        "date_published": "2026-12-01T10:00:00.000Z",
        "loaders": ["fabric", "quilt"],
        "game_versions": ["1.21.4"],
    },
    {
        "id": "Bad00000",
        "version_number": "neoforge only",
        "version_type": "beta",
        "loaders": ["neoforge"],
        "game_versions": ["1.21.4"],
    },
]


class FakeModrinth:  # pylint: disable=too-few-public-methods  # a callable, its answers and calls
    """Modrinth's API as the tests have it: answers by path, each call recorded."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, str]]] = []
        self.status = 200
        self.headers: dict[str, str] = {}
        self.hits: list[dict[str, Any]] = [SODIUM, LITHIUM, CLIENT_ONLY]

    def __call__(self, url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
        self.calls.append((url, headers))
        parts = urllib.parse.urlsplit(url)
        if self.status != 200:
            return self.status, self.headers, b""
        if parts.path.endswith("/search"):
            body: Any = {"hits": self.hits, "total_hits": len(self.hits), "offset": 0, "limit": 20}
        elif parts.path.endswith("/version"):
            body = VERSIONS
        elif parts.path.endswith("/project/AANobbMI"):
            body = SODIUM | {"id": "AANobbMI", "project_type": "mod"}
        else:
            return 404, {}, b""
        return 200, self.headers, json.dumps(body).encode()


@pytest.fixture(name="fake")
def fixture_fake() -> FakeModrinth:
    return FakeModrinth()


def with_mods(site: Portal, fake: FakeModrinth, target: dict[str, str] | None = None, off: bool = False) -> Portal:
    """The site with MODS_DIR (a folder per server, as the host makes them), the fake Modrinth,
    and creative's mod target in servers-status (None: none)."""
    folder = site.root / "mods"
    for server in INSTANCES:
        (folder / server).mkdir(parents=True, exist_ok=True)
    site.view = portal.create_app(make_config(site.root, "view", mods_dir=folder))
    site.control = portal.create_app(make_config(site.root, "control", mods_dir=folder))
    site.view.extensions["portal"].modrinth = mods.Modrinth("https://api.modrinth.test/v2", "ops@example.org", fake)
    servers_status(site.root, creative={} if off else {"mods": target or TARGET})
    return site


def offer_form(
    hit: dict[str, Any], version: str = "", number: str = "", target: dict[str, Any] | None = None, kind: str = "mod"
) -> dict[str, str]:
    offer = {
        "kind": kind,
        "project": hit["project_id"],
        "slug": hit["slug"],
        "title": hit["title"],
        "version": version,
        "version_number": number,
        "client": hit["client_side"],
    }
    server = Server("creative", INSTANCES["creative"])
    shown = target or TARGET
    aim = ModTarget(shown["loader"], shown["minecraft"], tuple(shown.get("kinds", ("mod",))))
    return offer | {"offer": mods.sign_offer(SECRET, server, aim, offer, NOW)}


def send(site: Portal, who: dict[str, str], action: str, form: dict[str, str]) -> Reply:
    """A change of creative's list (the form's token the person's)."""
    return site.post("/server/mods", who, NOW, None, "creative", action=action, **form)


def listed(site: Portal) -> dict[str, Any]:
    return json.loads((site.root / "mods" / "creative" / "mods.json").read_text())


def add(site: Portal, hit: dict[str, Any], who: dict[str, str] | None = None, **changes: str) -> str:
    form = offer_form(hit) | changes
    response = send(site, who or family("milo"), "add", form)
    assert response.status == 303
    return response.headers["location"]


# Off.


def test_without_mods_dir_there_is_no_mods_page(site: Portal) -> None:
    servers_status(site.root, creative={"mods": TARGET})
    assert site.get("/s/creative/mods", maintainer()).status == 404
    assert "/s/creative/mods" not in text(site.get("/s/creative/", maintainer()))
    response = send(site, family("milo"), "add", offer_form(SODIUM))
    assert response.headers["location"] == "/s/creative/?m=mods_off"


def test_without_a_target_there_is_no_mods_page(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake, off=True)
    assert site.get("/s/creative/mods", maintainer()).status == 404
    assert not fake.calls


def test_a_target_not_as_it_should_be_counts_as_none(site: Portal, fake: FakeModrinth) -> None:
    for broken in (
        {"loader": "spigot", "minecraft": "1.21.4"},
        {"loader": "fabric"},
        {"loader": "fabric", "minecraft": "1 21"},
    ):
        with_mods(site, fake, target=broken)
        assert site.get("/s/creative/mods", maintainer()).status == 404, broken


# The page.


def test_everyone_sees_the_list_and_the_managers_search(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    page = text(site.get("/s/creative/mods", family()))
    assert "Fabric and Minecraft 1.21.4" in page and "No extra mods yet." in page
    assert 'href="/s/creative/mods"' in page and "Find mods" not in page and not fake.calls
    # The page at once, the most downloaded after it (portal.js asks for them: results=1).
    page = text(site.get("/s/creative/mods", family("milo")))
    assert "Find mods" in page and "Searching Modrinth…" in page and not fake.calls
    assert 'data-results="/s/creative/mods?offset=0&amp;kind=mod&amp;results=1"' in page
    assert 'href="/s/creative/mods?offset=0&amp;kind=mod&amp;wait=1"' in page
    page = text(site.get("/s/creative/mods?offset=0&results=1", family("milo")))
    assert "<html" not in page and "Sodium" in page and "Lithium" in page
    reply = site.get("/s/creative/mods?offset=0&results=1", family("milo"))
    assert reply.headers["x-portal-fragment"] == "mods"
    # A mod servers cannot run is left out; an icon from elsewhere is not shown.
    assert "zzzzzzzz" not in page and "evil.example.org" not in page
    assert 'src="https://cdn.modrinth.com/data/AANobbMI/icon.png"' in page
    assert "51,234,567 downloads" in page and "players need it too" in page and "players may add it" in page
    url, headers = fake.calls[0]
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    assert json.loads(query["facets"][0]) == [
        ["project_type:mod"],
        ["categories:fabric"],
        ["versions:1.21.4"],
        ["server_side:required", "server_side:optional"],
    ]
    assert query["index"] == ["downloads"] and headers["User-Agent"].startswith("minecraft-portal/")
    assert headers["User-Agent"].endswith(" (ops@example.org)")


def test_the_mods_pages_allow_modrinths_icons_alone(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    csp = site.get("/s/creative/mods", family("milo")).headers["content-security-policy"]
    assert "img-src 'self' https://cdn.modrinth.com;" in csp and "default-src 'none'" in csp
    assert "img-src 'self';" in site.get("/s/creative/", family("milo")).headers["content-security-policy"]


def test_a_search_asks_by_relevance_and_is_kept(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    site.get("/s/creative/mods?q=render%20engine", maintainer())
    site.get("/s/creative/mods?q=render%20engine", maintainer())
    assert len(fake.calls) == 1
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(fake.calls[0][0]).query)
    assert query["query"] == ["render engine"] and query["index"] == ["relevance"]


def test_modrinth_unreachable_or_limiting_says_so(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    fake.status, fake.headers = 429, {"x-ratelimit-reset": "30"}
    page = text(site.get("/s/creative/mods?q=a", maintainer()))
    assert "Modrinth cannot be reached right now" in page
    # Paused while Modrinth's limit holds: no call.
    fake.status = 200
    site.get("/s/creative/mods?q=b", maintainer())
    assert len(fake.calls) == 1


def test_each_person_searches_a_limited_number_of_times(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    for number in range(portal.SEARCHES_PER_MINUTE):
        site.get(f"/s/creative/mods?q=x{number}", maintainer())
    assert "Too many searches" in text(site.get("/s/creative/mods?q=more", maintainer()))


# The changes.


def test_a_manager_adds_a_mod_view_offered(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    assert add(site, SODIUM) == "/s/creative/mods?m=mod_added"
    content = listed(site)
    assert content["v"] == 1 and content["instance"] == INSTANCES["creative"] and content["by"] == "milo"
    assert content["mods"] == [
        {
            "project": "AANobbMI",
            "slug": "sodium",
            "title": "Sodium",
            "version": "",
            "version_number": "",
            "loader": "fabric",
            "minecraft": "1.21.4",
            "client": "required",
            "added_by": "milo",
            "added": stamp(NOW),
            "kind": "mod",
        }
    ]
    assert oct((site.root / "mods" / "creative" / "mods.json").stat().st_mode & 0o777) == "0o640"
    page = text(site.get("/s/creative/mods", family()))
    assert "Sodium" in page and "the newest version that fits" in page and "changes at its next start" in page
    assert add(site, SODIUM) == "/s/creative/mods?m=mod_present"


def test_a_forged_offer_is_refused(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    assert add(site, SODIUM, title="Free diamonds") == "/s/creative/mods?m=mod_stale"
    assert add(site, SODIUM, project="BBBBBBBB") == "/s/creative/mods?m=mod_stale"
    assert add(site, SODIUM, offer="1.abc") == "/s/creative/mods?m=mod_stale"
    assert add(site, SODIUM, project="../../x") == "/s/creative/mods?m=mod_invalid"
    assert add(site, SODIUM, title="a\nb") == "/s/creative/mods?m=mod_invalid"
    # An offer for another Minecraft version (the server moved on since the page).
    old = offer_form(SODIUM, target={"loader": "fabric", "minecraft": "1.21.3"})
    response = send(site, family("milo"), "add", old)
    assert response.headers["location"] == "/s/creative/mods?m=mod_stale"
    assert not (site.root / "mods" / "creative" / "mods.json").exists()


def test_only_managers_and_maintainers_change_the_list(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    form = offer_form(SODIUM)
    assert send(site, family(), "add", form).status == 403
    assert send(site, stranger(), "add", form).status == 403
    assert add(site, SODIUM, who=maintainer()) == "/s/creative/mods?m=mod_added"


def test_a_mod_is_pinned_and_removed(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    add(site, SODIUM)
    page = text(site.get("/s/creative/mods/AANobbMI", family("milo")))
    assert "mc1.21.4-0.6.5-fabric" in page and "neoforge only" not in page and "Use this version" in page
    pin = offer_form(SODIUM, "Yp8wLY1P", "mc1.21.4-0.6.5-fabric")
    response = send(site, family("milo"), "pin", pin)
    assert response.headers["location"] == "/s/creative/mods?m=mod_pinned"
    assert listed(site)["mods"][0]["version"] == "Yp8wLY1P"
    assert "version mc1.21.4-0.6.5-fabric" in text(site.get("/s/creative/mods", family()))
    # The server moves to another Minecraft version: the pin no longer counts.
    servers_status(site.root, creative={"mods": {"loader": "fabric", "minecraft": "1.21.5"}})
    assert "chosen for another Minecraft version" in text(site.get("/s/creative/mods", family()))
    response = send(site, family("milo"), "remove", {"project": "AANobbMI"})
    assert response.headers["location"] == "/s/creative/mods?m=mod_removed"
    assert listed(site)["mods"] == []
    response = send(site, family("milo"), "remove", {"project": "AANobbMI"})
    assert response.headers["location"] == "/s/creative/mods?m=mod_unknown"


def test_a_mod_page_adds_a_mod_with_a_version(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    page = text(site.get("/s/creative/mods/AANobbMI", maintainer()))
    assert "Add this version" in page and "Add the newest that fits" in page
    assert site.get("/s/creative/mods/AANobbMI", family()).status == 403
    assert site.get("/s/creative/mods/CCCCCCCC", maintainer()).status == 404
    assert site.get("/s/creative/mods/not-an-id", maintainer()).status == 404


def test_the_list_is_full_at_its_limit(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    entries = [
        {"project": f"{number:08d}", "slug": f"m{number}", "title": f"Mod {number}", "client": "unknown"}
        for number in range(mods.MODS_MAX)
    ]
    content = {"v": 1, "instance": INSTANCES["creative"], "mods": entries}
    (site.root / "mods" / "creative" / "mods.json").write_text(json.dumps(content))
    assert add(site, SODIUM) == "/s/creative/mods?m=mod_limit"


# What the host reports, what the players see.


def test_the_page_says_whether_the_server_runs_the_list(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    add(site, SODIUM)
    updated = listed(site)["updated"]
    entry = {"state": "online", "updated": stamp(NOW), "mods": {"applied": updated, "failed": ["AANobbMI", "bad id"]}}
    (site.root / "control-status" / "status.json").write_text(json.dumps({"servers": {"creative": {"server": entry}}}))
    page = text(site.get("/s/creative/mods", family()))
    assert "The server runs this list." in page and "could not install Sodium" in page
    assert "takes the changes at its next start" not in page


def test_the_join_page_lists_the_mods_players_need(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    add(site, SODIUM)
    add(site, LITHIUM | {"client_side": "unsupported"})
    page = text(site.get("/s/creative/join", family()))
    assert "Mods you need too" in page and 'href="https://modrinth.com/mod/sodium"' in page
    assert "Lithium" not in page
    assert "Mods you need too" not in text(site.get("/s/main/join", family()))


def test_a_list_of_another_instance_is_passed_over_and_a_broken_one_refused(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    path = site.root / "mods" / "creative" / "mods.json"
    path.write_text(json.dumps({"v": 1, "instance": "0" * 32, "mods": [{"project": "AANobbMI"}]}))
    assert "No extra mods yet." in text(site.get("/s/creative/mods", family()))
    for broken in (
        '{"v": 2}',
        "[]",
        "{",
        json.dumps({"v": 1, "instance": INSTANCES["creative"], "mods": [{"project": "x"}]}),
    ):
        path.write_text(broken)
        assert site.get("/s/creative/mods", family()).status == 503, broken


# The pieces.


def test_offers_hold_twelve_hours_for_their_server_alone() -> None:
    server, target = Server("creative", INSTANCES["creative"]), ModTarget("fabric", "1.21.4")
    offer = {key: "" for key in mods.OFFER_FIELDS} | {"project": "AANobbMI"}
    signature = mods.sign_offer(SECRET, server, target, offer, NOW)
    assert mods.offer_valid(SECRET, server, target, offer, signature, NOW + 3600)
    assert not mods.offer_valid(SECRET, server, target, offer, signature, NOW + mods.OFFER_SECONDS + 1)
    assert not mods.offer_valid(SECRET, Server("creative", "1" * 32), target, offer, signature, NOW)
    assert not mods.offer_valid(b"another secret of enough length......", server, target, offer, signature, NOW)
    assert not mods.offer_valid(SECRET, server, target, offer, "x." + signature, NOW)


def test_a_version_must_fit_the_target() -> None:
    target = ModTarget("fabric", "1.21.4")
    assert mods.version_of(VERSIONS[0], target) == mods.Version(
        "Yp8wLY1P", "mc1.21.4-0.6.5-fabric", "release", "2026-12-01"
    )
    assert mods.version_of(VERSIONS[1], target) is None
    assert mods.version_of(VERSIONS[0] | {"id": "short"}, target) is None


@pytest.mark.parametrize(
    "changes",
    [
        {"MODRINTH_API": "http://api.modrinth.com/v2"},
        {"MODRINTH_API": "https://api.modrinth.com/v2?x=1"},
        {"MODRINTH_CONTACT": "me (you)"},
        {"MODRINTH_CONTACT": "x" * 101},
    ],
)
def test_unusable_modrinth_settings_are_refused(tmp_path: pathlib.Path, changes: dict[str, str]) -> None:
    secret = tmp_path / "secret"
    secret.write_text("s" * 40)
    with pytest.raises(ConfigError):
        Config.from_env({"SECRET_FILE": str(secret)} | changes)


def test_the_mods_settings(tmp_path: pathlib.Path) -> None:
    secret = tmp_path / "secret"
    secret.write_text("s" * 40)
    config = Config.from_env({"SECRET_FILE": str(secret)})
    assert (config.mods_dir, config.modrinth_api, config.modrinth_contact) == (None, "https://api.modrinth.com/v2", "")
    config = Config.from_env(
        {"SECRET_FILE": str(secret), "MODS_DIR": "/data/mods", "MODRINTH_API": "https://mirror.example.org/v2/"}
    )
    assert (config.mods_dir, config.modrinth_api) == (pathlib.Path("/data/mods"), "https://mirror.example.org/v2")


def test_a_mod_without_a_version_that_fits_cannot_be_added(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    before = list(VERSIONS)
    VERSIONS[:] = [before[1]]
    try:
        page = text(site.get("/s/creative/mods/AANobbMI", maintainer()))
    finally:
        VERSIONS[:] = before
    assert "No version of it fits this server." in page and 'name="offer"' not in page


def test_the_mod_page_counts_against_the_persons_searches(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    for number in range(portal.SEARCHES_PER_MINUTE):
        site.get(f"/s/creative/mods?q=y{number}", maintainer())
    assert "Too many searches" in text(site.get("/s/creative/mods/AANobbMI", maintainer()))


def test_a_malformed_signature_or_offset_is_no_error(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    for signature in ("\u0663.abc", "1." + "\u00e9" * 64, "9" * 13 + "." + "0" * 64):
        assert add(site, SODIUM, offer=signature) == "/s/creative/mods?m=mod_stale", signature
    assert site.get("/s/creative/mods?offset=%D9%A3", maintainer()).status == 200


def test_a_pin_takes_modrinths_fields_as_of_now(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    add(site, SODIUM)
    newer = SODIUM | {"title": "Sodium Extra", "client_side": "optional"}
    response = send(site, family("milo"), "pin", offer_form(newer, "Yp8wLY1P", "mc1.21.4-0.6.5-fabric"))
    assert response.headers["location"] == "/s/creative/mods?m=mod_pinned"
    entry = listed(site)["mods"][0]
    assert (entry["title"], entry["client"], entry["added_by"]) == ("Sodium Extra", "optional", "milo")


def test_a_pause_is_never_shortened(fake: FakeModrinth) -> None:
    now = [100.0]
    client = mods.Modrinth("https://api.modrinth.test/v2", fetcher=fake, clock=lambda: now[0])
    target = ModTarget("fabric", "1.21.4")
    fake.status, fake.headers = 429, {"retry-after": "120"}
    with pytest.raises(mods.ModrinthFailed):
        client.search("a", target)
    assert client.paused_until == 220.0
    with pytest.raises(mods.ModrinthFailed):
        client.search("b", target)
    assert len(fake.calls) == 1

    # A call made before the pause, answered after it with a shorter reset: the pause holds.
    def late(url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
        racing.paused_until = 220.0
        return 429, {"x-ratelimit-reset": "5"}, url.encode() + headers["Accept"].encode()

    racing = mods.Modrinth("https://api.modrinth.test/v2", fetcher=late, clock=lambda: now[0])
    with pytest.raises(mods.ModrinthFailed):
        racing.search("c", target)
    assert racing.paused_until == 220.0


def test_a_kept_answer_costs_no_search(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    site.get("/s/creative/mods?q=sodium", maintainer())
    # The same search again and again: kept, so none of them counts toward the person's limit.
    for _ in range(portal.SEARCHES_PER_MINUTE + 2):
        page = text(site.get("/s/creative/mods?q=sodium", maintainer()))
        assert "Too many searches" not in page
    assert len(fake.calls) == 1
    # A kept answer is shown at once, also without q.
    site.get("/s/creative/mods?offset=0&results=1", maintainer())
    assert "data-results=" not in text(site.get("/s/creative/mods", maintainer()))


def test_the_results_alone_are_the_managers(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    assert site.get("/s/creative/mods?results=1", family()).status == 403
    assert not fake.calls


def test_the_search_form_says_it_is_searching(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    page = text(site.get("/s/creative/mods", maintainer()))
    assert 'role="search" data-pending="Searching Modrinth…"' in page
    script = (pathlib.Path(mods.__file__).parent / "static" / "portal.js").read_text()
    assert "form.dataset.pending" in script and "[data-results]" in script and "DOMParser" in script
    assert "!answer.redirected" in script and 'headers.get("X-Portal-Fragment") === "mods"' in script


def test_modrinths_pause_costs_the_person_nothing(site: Portal, fake: FakeModrinth) -> None:
    with_mods(site, fake)
    fake.status, fake.headers = 429, {"x-ratelimit-reset": "30"}
    site.get("/s/creative/mods?q=a", maintainer())
    fake.status = 200
    # Paused: no call is made, and none of these counts toward the person's limit.
    for number in range(portal.SEARCHES_PER_MINUTE + 2):
        assert "Too many searches" not in text(site.get(f"/s/creative/mods?q=p{number}", maintainer()))
    assert len(fake.calls) == 1
