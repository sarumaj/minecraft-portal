"""Content beyond mods (slice 13 of the Aternos roadmap): data packs and plugins on a server's
list as the host takes them (servers-status mods.kinds; Paper and Purpur as the loader), what a
mod's newest version needs shown before it is added, a newer version of a pinned one marked, and
Modrinth's Fabric modpacks fetched by the host on a maintainer's request (modpack_fetch,
packs/<id>/FETCH.json)."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import urllib.parse
from typing import Any

import pytest
from conftest import INSTANCES, NOW, SECRET, Portal, family, maintainer, text
from test_mods import LITHIUM, SODIUM, TARGET, FakeModrinth, listed, offer_form, send, with_mods

from minecraft_portal import modpacks, mods
from minecraft_portal.servers import ModTarget, Server, mod_target

SHA = "ab" * 64
PACK = {
    "project_id": "1ocGzRHv",
    "id": "1ocGzRHv",
    "slug": "vanilla-perfected",
    "title": "Vanilla Perfected",
    "description": "Vanilla, but better.",
    "downloads": 1200,
    "client_side": "required",
    "server_side": "required",
    "project_type": "modpack",
}


def pack_file(
    version: str = "IFYAmjXO", size: int = 27_137, name: str = "Vanilla%20Perfected%201.0.0%2B26.3"
) -> dict[str, Any]:
    url = f"https://cdn.modrinth.com/data/1ocGzRHv/versions/{version}/{name}.mrpack"
    return {"url": url, "size": size, "primary": True, "hashes": {"sha512": SHA, "sha1": "00"}}


PACK_VERSIONS = [
    {"id": "IFYAmjXO", "version_number": "1.0.0+26.3", "version_type": "release", "loaders": ["fabric"],
     "game_versions": ["26.3"], "date_published": "2026-12-20T10:00:00Z", "files": [pack_file()]},
    {"id": "TooBig00", "version_number": "0.9", "version_type": "release", "loaders": ["fabric"],
     "game_versions": ["26.2"], "files": [pack_file("TooBig00", 10**12)]},
    {"id": "Elsewhr0", "version_number": "0.8", "version_type": "release", "loaders": ["fabric"],
     "game_versions": ["26.2"], "files": [pack_file() | {"url": "https://evil.example.org/x.mrpack"}]},
    {"id": "Forge000", "version_number": "0.7", "version_type": "release", "loaders": ["forge"],
     "game_versions": ["26.2"], "files": [pack_file("Forge000")]},
]  # fmt: skip


class ContentModrinth(FakeModrinth):  # pylint: disable=too-few-public-methods  # answers by path
    """The fake Modrinth with versions that depend on others, project names, and a modpack."""

    def __init__(self) -> None:
        super().__init__()
        self.versions: list[dict[str, Any]] = [
            {
                "id": "Newer000",
                "version_number": "0.7.0",
                "version_type": "release",
                "loaders": ["fabric", "datapack", "paper"],
                "game_versions": ["1.21.4"],
                "dependencies": [
                    {"project_id": "P7dR8mSH", "dependency_type": "required"},
                    {"project_id": "gvQqBUqZ", "dependency_type": "incompatible"},
                    {"project_id": "Opt00000", "dependency_type": "optional"},
                    {"project_id": "Emb00000", "dependency_type": "embedded"},
                    {"version_id": "onlyver1", "dependency_type": "required"},
                ],
            },
            {"id": "Yp8wLY1P", "version_number": "0.6.5", "version_type": "release", "loaders": ["fabric"],
             "game_versions": ["1.21.4"]},
        ]  # fmt: skip

    def __call__(self, url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
        path = urllib.parse.urlsplit(url).path
        body: Any
        if path.endswith("/projects"):
            body = [{"id": "P7dR8mSH", "slug": "fabric-api", "title": "Fabric API"},
                    {"id": "gvQqBUqZ", "slug": "lithium", "title": "Lithium"}]  # fmt: skip
        elif path.endswith("/project/1ocGzRHv/version"):
            body = PACK_VERSIONS
        elif path.endswith("/project/1ocGzRHv"):
            body = PACK
        elif path.endswith("/version"):
            body = self.versions
        else:
            return super().__call__(url, headers)
        self.calls.append((url, headers))
        return 200, self.headers, json.dumps(body).encode()


@pytest.fixture(name="content")
def fixture_content() -> ContentModrinth:
    return ContentModrinth()


def facets(url: str) -> Any:
    return json.loads(urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["facets"][0])


# The kinds the host takes.


def test_the_kinds_are_the_hosts_as_fit_the_loader() -> None:
    assert mod_target({"loader": "fabric", "minecraft": "1.21.4"}) == ModTarget("fabric", "1.21.4", ("mod",))
    both = mod_target({"loader": "fabric", "minecraft": "1.21.4", "kinds": ["datapack", "mod", "x"]})
    assert both == ModTarget("fabric", "1.21.4", ("mod", "datapack"))
    assert mod_target({"loader": "paper", "minecraft": "1.21.4"}) == ModTarget("paper", "1.21.4", ("plugin",))
    # Plugins never on Fabric, mods never on Paper; kinds named but none usable: no mod browser.
    assert mod_target({"loader": "fabric", "minecraft": "1.21.4", "kinds": ["plugin"]}) is None
    assert mod_target({"loader": "purpur", "minecraft": "1.21.4", "kinds": ["mod"]}) is None
    assert mod_target({"loader": "fabric", "minecraft": "1.21.4", "kinds": []}) is None
    assert mod_target({"loader": "fabric", "minecraft": "1.21.4", "kinds": "mod"}) is None


def test_data_packs_are_searched_and_added_when_the_host_takes_them(site: Portal, content: ContentModrinth) -> None:
    with_mods(site, content, target=TARGET | {"kinds": ["mod", "datapack"]})  # type: ignore[arg-type]
    page = text(site.get("/s/creative/mods?kind=datapack&wait=1", maintainer()))
    assert "Find data packs" in page and 'href="/s/creative/mods?kind=mod"' in page
    assert facets(content.calls[-1][0]) == [
        ["project_type:datapack"],
        ["categories:datapack"],
        ["versions:1.21.4"],
        ["server_side:required", "server_side:optional"],
    ]
    # The search's Add opens the project's page (what it needs first), not a form.
    assert 'href="/s/creative/mods/AANobbMI?kind=datapack"' in page and 'action="/server/mods"' not in page
    aim = {"loader": "fabric", "minecraft": "1.21.4", "kinds": ["mod", "datapack"]}
    assert send(site, family("milo"), "add", offer_form(SODIUM, target=aim, kind="datapack")).status == 303
    [entry] = listed(site)["mods"]
    assert entry["kind"] == "datapack" and entry["loader"] == "datapack"
    shown = text(site.get("/s/creative/mods", family()))
    assert "data pack ·" in shown and "https://modrinth.com/datapack/sodium" in shown


def test_a_kind_the_host_does_not_take_is_refused_and_not_offered(site: Portal, content: ContentModrinth) -> None:
    with_mods(site, content)
    text(site.get("/s/creative/mods?kind=datapack&wait=1", maintainer()))
    assert facets(content.calls[-1][0])[0] == ["project_type:mod"]
    # Signed while the host took data packs; it no longer does.
    aim = {"loader": "fabric", "minecraft": "1.21.4", "kinds": ["mod", "datapack"]}
    reply = send(site, family("milo"), "add", offer_form(SODIUM, target=aim, kind="datapack"))
    assert reply.headers["location"] in ("/s/creative/mods?m=mod_stale", "/s/creative/mods?m=mod_invalid")
    assert not (site.root / "mods" / "creative" / "mods.json").exists()


@pytest.mark.parametrize(("loader", "expected"), [("paper", ["paper", "spigot", "bukkit"]),
                                                  ("purpur", ["paper", "spigot", "bukkit", "purpur"])])  # fmt: skip
def test_a_paper_or_purpur_server_searches_plugins(
    site: Portal, content: ContentModrinth, loader: str, expected: list[str]
) -> None:
    with_mods(site, content, target={"loader": loader, "minecraft": "1.21.4"})
    page = text(site.get("/s/creative/mods?wait=1", maintainer()))
    assert "Find plugins" in page
    assert facets(content.calls[-1][0])[:2] == [["project_type:plugin"], [f"categories:{name}" for name in expected]]
    text(site.get("/s/creative/mods/AANobbMI", maintainer()))
    version_call = next(url for url, _ in content.calls if url.split("?")[0].endswith("/version"))
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(version_call).query)
    assert json.loads(query["loaders"][0]) == expected


def test_an_old_list_without_kinds_reads_as_mods(site: Portal, content: ContentModrinth) -> None:
    with_mods(site, content)
    entry = {"project": "AANobbMI", "slug": "sodium", "title": "Sodium", "client": "required"}
    content_file = {"v": 1, "instance": INSTANCES["creative"], "mods": [entry]}
    (site.root / "mods" / "creative" / "mods.json").write_text(json.dumps(content_file))
    assert "https://modrinth.com/mod/sodium" in text(site.get("/s/creative/mods", family()))


# What a mod needs.


def test_the_mod_page_shows_what_the_newest_version_needs(site: Portal, content: ContentModrinth) -> None:
    with_mods(site, content)
    send(site, family("milo"), "add", offer_form(LITHIUM))
    page = text(site.get("/s/creative/mods/AANobbMI", family("milo")))
    assert "What the newest version needs" in page
    assert "Fabric API" in page and "comes with it" in page
    assert "optional: add it as well" in page and "a project Modrinth did not name (Opt00000)" in page
    assert "does not work with it" in page and "Lithium is on the list and does not work with this one" in page
    assert "Emb00000" not in page
    names_call = next(url for url, _ in content.calls if "/projects?" in url)
    ids = json.loads(urllib.parse.parse_qs(urllib.parse.urlsplit(names_call).query)["ids"][0])
    assert ids == ["P7dR8mSH", "gvQqBUqZ", "Opt00000"]
    assert 'action="/server/mods"' in page and "Add the newest that fits" in page


def test_without_the_names_of_what_it_needs_the_versions_still_show(site: Portal, content: ContentModrinth) -> None:
    with_mods(site, content)
    real = content.__call__

    def no_names(url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
        return (500, {}, b"") if "/projects?" in url else real(url, headers)

    site.view.extensions["portal"].modrinth.fetcher = no_names
    page = text(site.get("/s/creative/mods/AANobbMI", family("milo")))
    assert "a project Modrinth did not name (P7dR8mSH)" in page and "Add the newest that fits" in page


def test_an_entry_of_a_kind_the_host_no_longer_takes_is_removed_alone(site: Portal, content: ContentModrinth) -> None:
    with_mods(site, content, target=TARGET | {"kinds": ["mod", "datapack"]})  # type: ignore[arg-type]
    aim = {"loader": "fabric", "minecraft": "1.21.4", "kinds": ["mod", "datapack"]}
    send(site, family("milo"), "add", offer_form(SODIUM, "Yp8wLY1P", "0.6.5", target=aim, kind="datapack"))
    with_mods(site, content)
    calls = len(content.calls)
    page = text(site.get("/s/creative/mods", family("milo")))
    assert "Newer:" not in page and len(content.calls) == calls and "Remove Sodium" in page
    assert 'action="/server/mods"' not in text(site.get("/s/creative/mods/AANobbMI", family("milo")))


def test_a_version_needing_nothing_says_so(site: Portal, content: ContentModrinth) -> None:
    content.versions = content.versions[1:]
    with_mods(site, content)
    page = text(site.get("/s/creative/mods/AANobbMI", family("milo")))
    assert "It needs nothing else." in page and not any("/projects?" in url for url, _ in content.calls)


# Newer versions.


def test_a_pinned_mod_with_a_newer_release_is_marked(site: Portal, content: ContentModrinth) -> None:
    with_mods(site, content)
    send(site, family("milo"), "add", offer_form(SODIUM, "Yp8wLY1P", "0.6.5"))
    send(site, family("milo"), "add", offer_form(LITHIUM))
    page = text(site.get("/s/creative/mods", family("milo")))
    assert page.count("Newer: 0.7.0") == 1
    # Players see the list without asking Modrinth.
    calls = len(content.calls)
    assert "Newer:" not in text(site.get("/s/creative/mods", family()))
    assert len(content.calls) == calls


def test_an_older_release_than_a_pinned_beta_is_no_newer_version(site: Portal, content: ContentModrinth) -> None:
    content.versions = [
        {"id": "Beta0000", "version_number": "0.8.0-beta", "version_type": "beta", "loaders": ["fabric"],
         "game_versions": ["1.21.4"]},
        {"id": "Yp8wLY1P", "version_number": "0.6.5", "version_type": "release", "loaders": ["fabric"],
         "game_versions": ["1.21.4"]},
    ]  # fmt: skip
    with_mods(site, content)
    send(site, family("milo"), "add", offer_form(SODIUM, "Beta0000", "0.8.0-beta"))
    assert "Newer:" not in text(site.get("/s/creative/mods", family("milo")))


def test_newer_versions_are_asked_for_a_limited_number_of_pins(
    site: Portal, content: ContentModrinth, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(mods, "UPDATES_MAX", 1)
    with_mods(site, content)
    send(site, family("milo"), "add", offer_form(SODIUM, "Yp8wLY1P", "0.6.5"))
    send(site, family("milo"), "add", offer_form(LITHIUM, "Yp8wLY1P", "0.6.5"))
    page = text(site.get("/s/creative/mods?q=x", family("milo")))
    assert page.count("Newer: 0.7.0") == 1
    # Kept answers cost nothing: the second view marks no more (the limit is per page view).
    assert sum(1 for url, _ in content.calls if url.split("?")[0].endswith("/version")) == 1


# Modpacks from Modrinth.


def with_fetch(site: Portal, fake: FakeModrinth, on: bool = True) -> None:
    with_mods(site, fake)
    path = site.root / "servers-status" / "status.json"
    data = json.loads(path.read_text())
    path.write_text(json.dumps(data | {"modpack_fetch": on}))


def test_without_the_hosts_fetch_there_is_no_catalogue(site: Portal, content: ContentModrinth) -> None:
    with_fetch(site, content, on=False)
    assert site.get("/s/creative/modpacks", maintainer()).status == 404
    assert "Find a modpack on Modrinth" not in text(site.get("/s/creative/packs", maintainer()))
    reply = site.post("/packs/modrinth", maintainer(), NOW, None, "creative")
    assert reply.headers["location"] == "/s/creative/packs?m=fetch_off"


def test_the_catalogue_is_the_maintainers(site: Portal, content: ContentModrinth) -> None:
    with_fetch(site, content)
    assert site.get("/s/creative/modpacks", family("milo")).status == 403
    page = text(site.get("/s/creative/modpacks", maintainer()))
    assert "Sodium" in page and 'href="/s/creative/modpacks/AANobbMI"' in page
    assert facets(content.calls[-1][0]) == [
        ["project_type:modpack"],
        ["categories:fabric"],
        ["server_side:required", "server_side:optional"],
    ]
    assert "Browse Modrinth&#39;s modpacks" in text(site.get("/s/creative/packs", maintainer()))


def test_a_modpack_version_is_fetched_by_the_host(site: Portal, content: ContentModrinth) -> None:
    with_fetch(site, content)
    page = text(site.get("/s/creative/modpacks/1ocGzRHv", maintainer()))
    # Only the Fabric version with a file at Modrinth's CDN no bigger than the upload cap.
    assert "1.0.0+26.3" in page and "Minecraft 26.3" in page
    assert "TooBig00" not in page and "Elsewhr0" not in page and "Forge000" not in page
    form = {key: value for key, value in fields_of(page).items() if key not in ("token", "server", "instance")}
    reply = site.post("/packs/modrinth", maintainer(), NOW, None, "creative", **form)
    assert reply.headers["location"] == "/s/creative/packs?m=fetch_asked"
    request = json.loads((site.root / "packs" / "creative" / "FETCH.json").read_text())
    assert request == {
        "v": 1,
        "instance": INSTANCES["creative"],
        "by": "oscar",
        "at": request["at"],
        "project": "1ocGzRHv",
        "version": "IFYAmjXO",
        "title": "Vanilla Perfected",
        "version_number": "1.0.0+26.3",
        "url": "https://cdn.modrinth.com/data/1ocGzRHv/versions/IFYAmjXO/Vanilla%20Perfected%201.0.0%2B26.3.mrpack",
        "sha512": SHA,
        "size": 27_137,
        "name": "Vanilla Perfected 1.0.0+26.3.mrpack",
    }
    shown = text(site.get("/s/creative/packs", maintainer()))
    assert "Fetching Vanilla Perfected 1.0.0+26.3 from Modrinth (asked by oscar)." in shown
    # A changed field breaks the signature.
    forged = form | {"url": "https://cdn.modrinth.com/data/1ocGzRHv/versions/IFYAmjXO/other.mrpack"}
    reply = site.post("/packs/modrinth", maintainer(), NOW, None, "creative", **forged)
    assert reply.headers["location"] == "/s/creative/packs?m=mod_stale"


def test_the_hosts_result_is_shown(site: Portal, content: ContentModrinth) -> None:
    with_fetch(site, content)
    result = site.root / "packs" / "creative" / "FETCH.result.json"
    result.write_text(json.dumps({"v": 1, "result": "failed", "reason": "hash", "at": "2026-12-28T10:00:00Z"}))
    assert "was not the one it named" in text(site.get("/s/creative/packs", maintainer()))
    result.write_text(json.dumps({"v": 1, "result": "done", "name": "Pack 1.mrpack"}))
    assert "Pack 1.mrpack was fetched from Modrinth" in text(site.get("/s/creative/packs", maintainer()))


def test_an_upload_of_the_name_is_not_fetched_over(site: Portal, content: ContentModrinth) -> None:
    with_fetch(site, content)
    (site.root / "packs" / "creative" / "Vanilla Perfected 1.0.0+26.3.mrpack").write_bytes(b"x")
    form = fields_of(text(site.get("/s/creative/modpacks/1ocGzRHv", maintainer())))
    form = {key: value for key, value in form.items() if key not in ("token", "server", "instance")}
    reply = site.post("/packs/modrinth", maintainer(), NOW, None, "creative", **form)
    assert reply.headers["location"] == "/s/creative/packs?m=fetch_exists"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Vanilla%20Perfected%201.0.0%2B26.3.mrpack", "Vanilla Perfected 1.0.0+26.3.mrpack"),
        ("..%2F..%2Fetc%2Fpasswd.mrpack", "etc_passwd.mrpack"),
        ("a..b.mrpack", "a.b.mrpack"),
        ("%00.mrpack", ""),
    ],
)
def test_a_files_name_becomes_a_safe_upload_name(name: str, expected: str) -> None:
    assert modpacks.upload_name(name) == expected


def test_an_offer_holds_for_its_server_alone() -> None:
    server = Server("creative", INSTANCES["creative"])
    hit = mods.hit_of(PACK)
    version = modpacks.version_of(PACK_VERSIONS[0], "1ocGzRHv", 10**9)
    assert hit is not None and version is not None
    offer = modpacks.offer_of_version(hit, version)
    form = offer | {"offer": modpacks.sign(SECRET, server, offer, NOW)}
    assert modpacks.offer_valid(SECRET, server, form, NOW, 10**9) == offer
    assert modpacks.offer_valid(SECRET, Server("main", INSTANCES["main"]), form, NOW, 10**9) is None
    assert modpacks.offer_valid(SECRET, server, form, NOW + 13 * 3600, 10**9) is None
    assert modpacks.offer_valid(SECRET, server, form, NOW, 1000) is None


def fields_of(page: str) -> dict[str, str]:
    """The hidden fields of the page's first form to /packs/modrinth."""
    form = page.split('action="/packs/modrinth"', 1)[1].split("</form>", 1)[0]
    found: dict[str, str] = {}
    for part in form.split("<input")[1:]:
        name = part.split('name="', 1)[1].split('"', 1)[0]
        value = part.split('value="', 1)[1].split('"', 1)[0]
        found[name] = value.replace("&#43;", "+").replace("&amp;", "&").replace("&#39;", "'")
    return found
