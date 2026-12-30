"""A server's resource pack: its own page (the address fields moved there from the options page),
the pack chosen from Modrinth (a fake Modrinth here: no network) when servers-status says the host
applies one, the signed offers control writes, the file (resourcepack.json), the host's word on it
and what the server page tells everyone."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import ast
import collections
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
    text,
)

from minecraft_portal import app as portal
from minecraft_portal import mods, resourcepacks, texts
from minecraft_portal.imports import stamp
from minecraft_portal.servers import Server

PROJECT = "50dA9Sha"
FRESH = {
    "project_id": PROJECT,
    "slug": "fresh-animations",
    "title": "Fresh Animations",
    "description": "Animations for the game's creatures.",
    "icon_url": "https://cdn.modrinth.com/data/50dA9Sha/icon.png",
    "downloads": 41234567,
    "client_side": "required",
    "server_side": "unsupported",
}
SHA1 = "a" * 40
URL = f"https://cdn.modrinth.com/data/{PROJECT}/versions/Mhvuk1Hn/FreshAnimations_v1.11.3_1.20%2B.zip"


def version(vid: str, number: str, url: str, size: int = 743111, **changes: Any) -> dict[str, Any]:
    return (
        {
            "id": vid,
        "project_id": PROJECT,
        "version_number": number,
        "version_type": "release",
        "date_published": "2026-12-01T10:00:00.000Z",
        "loaders": ["minecraft"],
        "game_versions": ["1.21.4"],
        "files": [{"url": url, "size": size, "primary": True, "filename": url.rsplit("/", 1)[1],
                   "hashes": {"sha1": SHA1, "sha512": "b" * 128}}],  # fmt: skip
        }
        | changes
    )


VERSIONS = [
    version("Mhvuk1Hn", "1.11.3", URL),
    version("Big00000", "huge", f"https://cdn.modrinth.com/data/{PROJECT}/versions/Big00000/huge.zip", 300_000_000),
    version("Elsewher", "elsewhere", "https://evil.example.org/data/50dA9Sha/versions/Elsewher/pack.zip"),
    version("NotZip00", "jar", f"https://cdn.modrinth.com/data/{PROJECT}/versions/NotZip00/pack.jar"),
]


class FakeModrinth:  # pylint: disable=too-few-public-methods  # a callable, its answers and calls
    """Modrinth's API as the tests have it: answers by path, each call recorded."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def __call__(self, url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
        self.calls.append(url)
        path = urllib.parse.urlsplit(url).path
        if path.endswith("/search"):
            body: Any = {"hits": [FRESH], "total_hits": 1}
        elif path.endswith(f"/project/{PROJECT}/version"):
            body = VERSIONS
        elif path.endswith(f"/project/{PROJECT}"):
            body = FRESH | {"id": PROJECT, "project_type": "resourcepack"}
        else:
            return 404, {}, b""
        return 200, {}, json.dumps(body).encode()


@pytest.fixture(name="fake")
def fixture_fake() -> FakeModrinth:
    return FakeModrinth()


def with_packs(site: Portal, fake: FakeModrinth, on: bool = True, mods_dir: bool = True) -> Portal:
    """The site with MODS_DIR, the fake Modrinth, creative's mod target, and servers-status's
    resource_packs (on)."""
    folder = site.root / "mods"
    for server in INSTANCES:
        (folder / server).mkdir(parents=True, exist_ok=True)
    changes = {"mods_dir": folder} if mods_dir else {}
    site.view = portal.create_app(make_config(site.root, "view", **changes))
    site.control = portal.create_app(make_config(site.root, "control", **changes))
    site.view.extensions["portal"].modrinth = mods.Modrinth("https://api.modrinth.test/v2", "", fake)
    content = servers_status(site.root, creative={"mods": {"loader": "fabric", "minecraft": "1.21.4"}})
    status_file = site.root / "servers-status" / "status.json"
    status_file.write_text(json.dumps(content | ({"resource_packs": True} if on else {})))
    return site


def control_status(site: Portal, **server: Any) -> None:
    """creative's control status (stopped), with the server part's changes."""
    entry: dict[str, Any] = {"state": "stopped", "players": list[str](), "updated": stamp(NOW)} | server
    settings = entry.pop("settings", {})
    content = {"servers": {"creative": {"instance": INSTANCES["creative"], "server": entry, "settings": settings}}}
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))


def offer_form(
    vid: str = "Mhvuk1Hn", number: str = "1.11.3", url: str = URL, minecraft: str = "1.21.4"
) -> dict[str, str]:
    offer = {
        "project": PROJECT,
        "slug": "fresh-animations",
        "title": "Fresh Animations",
        "version": vid,
        "version_number": number,
        "url": url,
        "sha1": SHA1,
        "size": "743111",
    }
    server = Server("creative", INSTANCES["creative"])
    return offer | {"offer": resourcepacks.sign_offer(SECRET, server, minecraft, offer, NOW)}


def send(site: Portal, action: str, *who: dict[str, str], **form: str) -> Reply:
    """The form sent by who (milo, creative's manager, without one)."""
    person = who[0] if who else family("milo")
    return site.post("/server/mods?page=resourcepack", person, NOW, "mods", "creative", action=action, **form)


def chosen(site: Portal) -> dict[str, Any]:
    return json.loads((site.root / "mods" / "creative" / "resourcepack.json").read_text())


def choose(site: Portal, **changes: str) -> str:
    response = send(site, "pack_choose", **(offer_form() | changes))
    assert response.status == 303
    return response.headers["location"]


# The page and its tab.


def test_the_address_fields_moved_from_the_options_page_to_the_resource_pack_page(
    site: Portal, fake: FakeModrinth
) -> None:
    with_packs(site, fake, on=False)
    options = text(site.get("/s/creative/options", family("milo")))
    assert 'name="resource_pack"' not in options and 'href="/s/creative/resourcepack"' in options
    page = text(site.get("/s/creative/resourcepack", family("milo")))
    assert (
        'name="resource_pack"' in page
        and 'name="resource_pack_sha1"' in page
        and 'name="require_resource_pack"' in page
    )
    assert 'action="/server/settings?page=resourcepack"' in page
    # Without the host's resource packs: no choice, no call.
    assert "Chosen from Modrinth" not in page and "Find a resource pack" not in page and not fake.calls


def test_the_address_fields_send_back_to_the_resource_pack_page(site: Portal, fake: FakeModrinth) -> None:
    with_packs(site, fake, on=False)
    control_status(site)
    answer = site.post(
        "/server/settings?page=resourcepack",
        maintainer(),
        server="creative",
        resource_pack="https://example.org/pack.zip",
        shown_resource_pack="",
    )
    assert answer.headers["location"].startswith("/s/creative/resourcepack?m=options_asked")
    written = [json.loads(path.read_text()) for path in (site.root / "control").glob("*.json")]
    assert written[0]["settings"] == {"resource_pack": "https://example.org/pack.zip"}


def test_players_have_no_resource_pack_page(site: Portal, fake: FakeModrinth) -> None:
    with_packs(site, fake)
    assert site.get("/s/creative/resourcepack", family("alice")).status == 403
    assert 'href="/s/creative/resourcepack"' not in text(site.get("/s/creative/", family("alice")))


def test_the_managers_search_modrinths_resource_packs_for_the_servers_version(site: Portal, fake: FakeModrinth) -> None:
    with_packs(site, fake)
    page = text(site.get("/s/creative/resourcepack", family("milo")))
    assert "Find a resource pack" in page and "Fresh Animations" in page and "41,234,567 downloads" in page
    assert 'href="/s/creative/resourcepack/50dA9Sha"' in page and "None chosen." in page
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(fake.calls[0]).query)
    assert json.loads(query["facets"][0]) == [["project_type:resourcepack"], ["versions:1.21.4"]]
    csp = site.get("/s/creative/resourcepack", family("milo")).headers["content-security-policy"]
    assert "img-src 'self' https://cdn.modrinth.com;" in csp


def test_without_mods_dir_nothing_is_chosen_from_modrinth(site: Portal, fake: FakeModrinth) -> None:
    with_packs(site, fake, mods_dir=False)
    page = text(site.get("/s/creative/resourcepack", family("milo")))
    assert "Find a resource pack" not in page and 'name="resource_pack"' in page and not fake.calls
    assert send(site, "pack_choose", **offer_form()).headers["location"] == "/s/creative/resourcepack?m=pack_off"


def test_a_packs_page_offers_its_versions_that_minecraft_takes(site: Portal, fake: FakeModrinth) -> None:
    with_packs(site, fake)
    page = text(site.get("/s/creative/resourcepack/50dA9Sha", family("milo")))
    assert "Versions for Minecraft 1.21.4" in page and "1.11.3" in page and "Choose this version" in page
    # Too large: shown, not offered; a file elsewhere or no .zip: not listed.
    assert "huge" in page and "too large for Minecraft" in page and 'value="Big00000"' not in page
    assert "elsewhere" not in page and "evil.example.org" not in page and "pack.jar" not in page
    assert f'value="{URL}"' in page and f'value="{SHA1}"' in page
    loaders = urllib.parse.parse_qs(urllib.parse.urlsplit(fake.calls[-1]).query)["loaders"]
    assert json.loads(loaders[0]) == ["minecraft"]


def test_a_mod_is_no_resource_pack(site: Portal, fake: FakeModrinth) -> None:
    with_packs(site, fake)
    assert site.get("/s/creative/resourcepack/AANobbMI", family("milo")).status == 404


# The changes.


def test_a_manager_chooses_a_version_view_offered(site: Portal, fake: FakeModrinth) -> None:
    with_packs(site, fake)
    assert choose(site) == "/s/creative/resourcepack?m=pack_chosen"
    content = chosen(site)
    assert content["v"] == 1 and content["instance"] == INSTANCES["creative"] and content["by"] == "milo"
    assert content["pack"] == {
        "project": PROJECT,
        "slug": "fresh-animations",
        "title": "Fresh Animations",
        "version": "Mhvuk1Hn",
        "version_number": "1.11.3",
        "minecraft": "1.21.4",
        "url": URL,
        "sha1": SHA1,
        "size": 743111,
        "required": False,
        "prompt": "",
        "chosen_by": "milo",
        "chosen": stamp(NOW),
    }


@pytest.mark.parametrize(
    "changes",
    [
        {"sha1": "b" * 40},
        {"url": URL.replace("FreshAnimations", "Other")},
        {"size": "743112"},
        {"offer": "1.00"},
    ],
)
def test_an_offer_changed_on_the_way_is_refused(site: Portal, fake: FakeModrinth, changes: dict[str, str]) -> None:
    with_packs(site, fake)
    assert choose(site, **changes) == "/s/creative/resourcepack?m=pack_stale"
    assert not (site.root / "mods" / "creative" / "resourcepack.json").exists()


@pytest.mark.parametrize(
    "changes",
    [
        {"url": "https://evil.example.org/data/50dA9Sha/versions/Mhvuk1Hn/pack.zip"},
        {"url": f"https://cdn.modrinth.com/data/{PROJECT}/versions/Mhvuk1Hn/pack.jar"},
        {"url": "https://cdn.modrinth.com/data/zzzzzzzz/versions/Mhvuk1Hn/pack.zip"},
        {"sha1": "A" * 40},
        {"size": "300000000"},
    ],
)
def test_an_offer_that_is_none_is_refused(site: Portal, fake: FakeModrinth, changes: dict[str, str]) -> None:
    with_packs(site, fake)
    form = offer_form() | changes
    assert send(site, "pack_choose", **form).headers["location"] == "/s/creative/resourcepack?m=pack_invalid"


def test_players_may_not_choose(site: Portal, fake: FakeModrinth) -> None:
    with_packs(site, fake)
    assert send(site, "pack_choose", family("alice"), **offer_form()).status == 403


def test_the_managers_say_whether_players_must_accept_it_and_what_they_are_asked(
    site: Portal, fake: FakeModrinth
) -> None:
    with_packs(site, fake)
    choose(site)
    answer = send(site, "pack_options", required="true", prompt="  Our  look: please accept  ")
    assert answer.headers["location"] == "/s/creative/resourcepack?m=pack_saved"
    pack = chosen(site)["pack"]
    assert pack["required"] is True and pack["prompt"] == "Our look: please accept" and pack["url"] == URL
    # Another version keeps them.
    choose(site)
    assert chosen(site)["pack"]["required"] is True
    assert send(site, "pack_options", prompt="back\\slash").headers["location"].endswith("m=pack_prompt")
    assert send(site, "pack_options", prompt="x" * 161).headers["location"].endswith("m=pack_prompt")


def test_a_removal_leaves_the_file_without_a_pack(site: Portal, fake: FakeModrinth) -> None:
    with_packs(site, fake)
    assert send(site, "pack_remove").headers["location"].endswith("m=pack_none")
    choose(site)
    assert send(site, "pack_remove").headers["location"] == "/s/creative/resourcepack?m=pack_removed"
    assert chosen(site)["pack"] is None
    assert "Removed." in text(site.get("/s/creative/resourcepack", family("milo")))


def test_changing_the_options_keeps_who_chose_the_pack_and_each_write_is_later(
    site: Portal, fake: FakeModrinth
) -> None:
    with_packs(site, fake)
    choose(site)
    first = chosen(site)
    send(site, "pack_options", maintainer(), required="true")
    second = chosen(site)
    assert second["pack"]["chosen_by"] == "milo" and second["pack"]["chosen"] == first["pack"]["chosen"]
    assert second["by"] == "oscar"
    # The same second (the clock stands still here): still a later updated, for the host's report.
    assert second["updated"] > first["updated"]


def test_a_removal_says_what_comes_at_the_next_start(site: Portal, fake: FakeModrinth) -> None:
    with_packs(site, fake)
    choose(site)
    send(site, "pack_remove")
    page = text(site.get("/s/creative/resourcepack", family("milo")))
    assert "takes the removal" in page and "checks the file" not in page
    control_status(site, resource_pack={"updated": chosen(site)["updated"], "state": "ready"})
    page = text(site.get("/s/creative/resourcepack", family("milo")))
    assert "what it had before a pack was chosen here" in page and "offers it from its next start" not in page


@pytest.mark.parametrize("prompt", ["Accept \u202eit", "zero\u200bwidth"])
def test_a_prompt_of_characters_not_shown_is_refused(site: Portal, fake: FakeModrinth, prompt: str) -> None:
    with_packs(site, fake)
    choose(site)
    assert send(site, "pack_options", prompt=prompt).headers["location"].endswith("m=pack_prompt")


@pytest.mark.parametrize("name", ["..%2F..%2Fa.zip", "a%zz.zip", "a%5Cb.zip", "a%00.zip"])
def test_a_file_name_with_a_dangerous_escape_is_no_cdn_file(name: str) -> None:
    base = "https://cdn.modrinth.com/data/AbCd1234/versions/EfGh5678/"
    assert resourcepacks.cdn_ok(base + "Pack%2B1.zip", "AbCd1234", "EfGh5678")
    assert not resourcepacks.cdn_ok(base + name, "AbCd1234", "EfGh5678")


# The host's word, and what the server offers.


def test_the_page_shows_where_the_host_stands(site: Portal, fake: FakeModrinth) -> None:
    with_packs(site, fake)
    choose(site)
    updated = chosen(site)["updated"]
    page = text(site.get("/s/creative/resourcepack", family("milo")))
    assert "waiting for the host" in page and "checks the file from Modrinth within a few minutes" in page
    control_status(site, resource_pack={"updated": updated, "state": "ready", "checked": stamp(NOW)})
    page = text(site.get("/s/creative/resourcepack", family("milo")))
    assert "checked, at the next start" in page and "the server offers it from its next start" in page
    control_status(site, resource_pack={"updated": updated, "state": "refused", "reason": "hash"})
    page = text(site.get("/s/creative/resourcepack", family("milo")))
    assert "refused" in page and "not the one Modrinth names" in page
    control_status(site, resource_pack={"updated": updated, "state": "refused", "reason": "something"})
    assert "The host refused it." in text(site.get("/s/creative/resourcepack", family("milo")))
    # A word about an earlier file: still waiting.
    control_status(site, resource_pack={"updated": stamp(NOW - 60), "state": "applied"})
    assert "waiting for the host" in text(site.get("/s/creative/resourcepack", family("milo")))


def test_everyone_sees_on_the_server_page_that_a_pack_is_offered(site: Portal, fake: FakeModrinth) -> None:
    with_packs(site, fake)
    choose(site)
    send(site, "pack_options", required="true")
    properties = {"resource-pack": URL, "require-resource-pack": "true"}
    control_status(site, settings={"properties": properties | {"difficulty": "easy"}})
    page = text(site.get("/s/creative/", family("alice")))
    assert "Fresh Animations" in page and "players must accept it when they join" in page
    page = text(site.get("/s/creative/resourcepack", family("milo")))
    assert "What the server offers now" in page and "players must accept it" in page


def test_a_pack_of_the_servers_own_is_shown_and_may_be_kept_or_replaced(site: Portal, fake: FakeModrinth) -> None:
    with_packs(site, fake)
    own = "https://example.org/modpack-look.zip"
    control_status(site, settings={"properties": {"resource-pack": own, "require-resource-pack": "false"}})
    page = text(site.get("/s/creative/resourcepack", family("milo")))
    assert own in page and "own pack, choose nothing here" in page
    assert "own: offered when players join" in text(site.get("/s/creative/", family("alice")))
    choose(site)
    page = text(site.get("/s/creative/resourcepack", family("milo")))
    assert "own pack from its next start; removing it brings that back" in page


def test_no_pack_on_the_server_says_nothing_on_its_page(site: Portal, fake: FakeModrinth) -> None:
    with_packs(site, fake)
    control_status(site, settings={"properties": {"resource-pack": ""}})
    assert "Resource pack</dt>" not in text(site.get("/s/creative/", family("alice")))


def test_a_file_not_as_it_should_be_is_no_pack() -> None:
    assert resourcepacks.pack_of({"project": PROJECT}) is None
    good = {
        "project": PROJECT, "slug": "s", "title": "T", "version": "Mhvuk1Hn", "version_number": "1",
        "minecraft": "1.21.4", "url": URL, "sha1": SHA1, "size": 1,
    }  # fmt: skip
    assert resourcepacks.pack_of(good) is not None
    assert resourcepacks.pack_of(good | {"size": True}) is None
    assert resourcepacks.pack_of(good | {"required": "yes"}) is None
    assert resourcepacks.pack_of(good | {"url": URL.replace("Mhvuk1Hn", "Other000")}) is None


def test_no_text_key_is_given_twice() -> None:
    """A key given twice in texts.py silently replaces the first (the modpack page was once titled
    "Resource pack" so)."""
    tree = ast.parse((pathlib.Path(texts.__file__)).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            keys = [key.value for key in node.keys if isinstance(key, ast.Constant) and isinstance(key.value, str)]
            assert not [key for key, count in collections.Counter(keys).items() if count > 1]
