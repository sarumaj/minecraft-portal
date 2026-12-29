"""A mod's page and the modpack the server runs: what comes with the modpack (its index's files
downloaded from Modrinth, by their project's id) is marked "in the modpack" among what a mod
needs, an incompatible one with a warning, and a mod the modpack has already says so."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from typing import Any

from conftest import Portal, family, modpack, text
from test_content import ContentModrinth, fixture_content
from test_mods import with_mods

from minecraft_portal import software

__all__ = ["fixture_content"]


def cdn(project: str, name: str) -> dict[str, object]:
    url = f"https://cdn.modrinth.com/data/{project}/versions/Ver00000/{name}.jar"
    return {"path": f"mods/{name}.jar", "hashes": {}, "downloads": [url], "fileSize": 1}


def runs_pack(site: Portal, *files: dict[str, object]) -> None:
    """creative runs a modpack of these files (CURRENT.txt names it)."""
    index: dict[str, Any] = {"formatVersion": 1, "game": "minecraft", "versionId": "1.0.0", "name": "Ours"}
    index["files"] = list(files)
    index["dependencies"] = {"minecraft": "1.21.4", "fabric-loader": "0.18.4"}
    folder = site.root / "packs" / "creative"
    (folder / "ours.mrpack").write_bytes(modpack(index))
    (folder / "CURRENT.txt").write_text("The server runs ours.mrpack\n")


def mod_page(site: Portal) -> str:
    answer = site.get("/s/creative/mods/AANobbMI", family("milo"))
    assert answer.status == 200
    return text(answer)


def test_what_comes_with_the_modpack_is_marked_and_an_incompatible_one_warned(
    site: Portal, content: ContentModrinth
) -> None:
    with_mods(site, content)
    runs_pack(site, cdn("gvQqBUqZ", "lithium"), cdn("P7dR8mSH", "fabric-api"))
    page = mod_page(site)
    # Fabric API (required) and Lithium (incompatible) are in the modpack, neither on the list.
    assert page.count("<span>in the modpack</span>") == 2 and "<span>on the list</span>" not in page
    assert '<span class="badge bad"><svg class="px i-cross"' in page.split("Lithium</a>")[1].split("</li>")[0]
    assert '<p class="callout danger"><svg class="px i-cross"' in page
    assert "Lithium comes with the server&#39;s modpack and does not work with this one" in page
    assert "It comes with the server&#39;s modpack already" not in page


def test_without_a_modpack_nothing_is_marked(site: Portal, content: ContentModrinth) -> None:
    with_mods(site, content)
    page = mod_page(site)
    assert "in the modpack" not in page and "comes with the server&#39;s modpack" not in page
    assert "does not work with it" in page


def test_a_mod_the_modpack_has_already_says_so(site: Portal, content: ContentModrinth) -> None:
    with_mods(site, content)
    runs_pack(site, cdn("AANobbMI", "sodium"))
    assert "It comes with the server&#39;s modpack already" in mod_page(site)


def test_the_modpack_s_projects_come_from_its_modrinth_downloads_alone() -> None:
    index = {
        "files": [
            cdn("gvQqBUqZ", "lithium"),
            {"path": "mods/x.jar", "downloads": ["https://evil.example.org/data/AAAAAAAA/versions/x/x.jar"]},
            {"path": "mods/y.jar", "downloads": ["https://cdn.modrinth.com/data/short/versions/x/y.jar"]},
            {"path": "mods/z.jar", "downloads": "not a list"},
            # A client's mod alone: the server does not load it.
            cdn("YL57xq9U", "iris") | {"env": {"client": "required", "server": "unsupported"}},
            cdn("P7dR8mSH", "fabric-api") | {"env": {"client": "required", "server": "required"}},
            "not an entry",
        ]
    }
    assert software.projects_of(json.dumps(index).encode()) == frozenset({"gvQqBUqZ", "P7dR8mSH"})
    assert software.projects_of(b"{") == frozenset() and software.projects_of(b"[]") == frozenset()
