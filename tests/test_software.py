"""What a server runs, as the host observes it (software.py): the control status's software,
loader and version first, then CURRENT.txt's vanilla line, the index of the upload it names and
the servers job's mod target; shown on the servers list, the server page, the pack page and (the
version alone) the public front page. A host that writes fewer fields shows less, never a guess."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import os
from typing import Any

from conftest import Portal, family, maintainer, modpack, servers_status, text

from minecraft_portal import software
from minecraft_portal.software import Software

STAMP = "2026-12-14T10:00:00Z"


def control_status(site: Portal, **server: Any) -> None:
    """main's entry in the control status: sleeping, with the fields given."""
    entry: dict[str, Any] = {"state": "sleeping", "players": list[str](), "updated": STAMP}
    entry.update(server)
    (site.root / "control-status" / "status.json").write_text(json.dumps({"servers": {"main": {"server": entry}}}))


def current(site: Portal, line: str) -> None:
    (site.packs_dir / "CURRENT.txt").write_text(line + "\n")


def upload(site: Portal, name: str, index: Any = None, mtime: float | None = None) -> None:
    path = site.packs_dir / name
    path.write_bytes(modpack(index))
    if mtime is not None:
        os.utime(path, (mtime, mtime))


def page(site: Portal, target: str, headers: dict[str, str] | None = None) -> str:
    response = site.get(target, headers or family())
    assert response.status == 200
    return text(response)


# The sources and their order.


def test_the_status_names_vanilla_and_its_version() -> None:
    found = software.observed(software.from_status("vanilla", "", "", "1.21.11"), None, None)
    assert found == Software("vanilla", "1.21.11")


def test_a_status_of_a_modpack_takes_the_loader_from_the_target_and_not_an_old_vanilla_line() -> None:
    reported = software.from_status("modpack", "", "", "1.21.11")
    found = software.observed(reported, "vanilla 1.21.4", None, Software("fabric", "1.21.11"), modpack=True)
    assert found == Software("fabric", "1.21.11")


def test_a_future_loader_field_is_taken_with_its_version() -> None:
    assert software.from_status("modpack", "fabric", "0.18.4", "1.21.11") == Software("fabric", "1.21.11", "0.18.4")
    assert software.from_status("paper", "", "", "1.21.11") == Software("paper", "1.21.11")


def test_values_that_are_not_as_described_are_left_out() -> None:
    assert software.from_status("bukkit", "vanilla", "<b>", "1.21 11") == Software()
    assert software.from_status(["vanilla"], 3, None, 1.21) == Software()


def test_current_txt_names_vanilla_for_a_host_that_reports_no_software() -> None:
    assert software.observed(Software(), "vanilla 26.1", None, Software("fabric", "26.1")) == Software(
        "vanilla", "26.1"
    )


def test_vanilla_has_no_loader_version_from_another_source() -> None:
    found = software.observed(software.from_status("vanilla", "fabric", "0.18.4", "1.21.11"), None, None)
    assert found == Software("vanilla", "1.21.11")


def test_the_uploads_index_fills_the_loader_and_its_version(site: Portal) -> None:
    upload(site, "Family 1.0.mrpack")
    found = software.observed(Software("", "1.21.11"), "Family 1.0.mrpack", site.packs_dir)
    assert found == Software("fabric", "1.21.11", "0.18.4")


def test_an_index_of_another_loader_or_none_is_read_as_it_is(site: Portal) -> None:
    index: dict[str, Any] = {
        "game": "minecraft",
        "files": [],
        "dependencies": {"minecraft": "1.20.1", "neoforge": "47.1.3"},
    }
    upload(site, "Neo.mrpack", index)
    upload(site, "Bare.mrpack", {"game": "minecraft", "files": []})
    upload(site, "Broken.mrpack", b"{not json")
    assert software.upload_software(site.packs_dir, "Neo.mrpack") == Software("neoforge", "1.20.1", "47.1.3")
    assert software.upload_software(site.packs_dir, "Bare.mrpack") == Software()
    assert software.upload_software(site.packs_dir, "Broken.mrpack") == Software()


def test_only_a_listed_upload_is_read(site: Portal) -> None:
    (site.packs_dir / "not-a-zip.mrpack").write_text("no zip")
    (site.packs_dir / ".hidden.mrpack").write_bytes(modpack())
    assert software.upload_software(site.packs_dir, "not-a-zip.mrpack") == Software()
    assert software.upload_software(site.packs_dir, ".hidden.mrpack") == Software()
    assert software.upload_software(site.packs_dir, "../packs/x.mrpack") == Software()
    assert software.upload_software(site.root / "missing", "Family.mrpack") == Software()


def test_an_upload_replaced_under_its_name_is_read_again(site: Portal) -> None:
    upload(site, "Family.mrpack", mtime=1_000_000)
    assert software.upload_software(site.packs_dir, "Family.mrpack").minecraft == "1.21.11"
    index: dict[str, Any] = {
        "game": "minecraft",
        "files": [],
        "dependencies": {"minecraft": "26.1", "fabric-loader": "0.19"},
    }
    upload(site, "Family.mrpack", index, mtime=2_000_000)
    assert software.upload_software(site.packs_dir, "Family.mrpack") == Software("fabric", "26.1", "0.19")


# The pages.


def test_the_servers_list_shows_the_version_and_loader(site: Portal) -> None:
    control_status(site, software="modpack", version="1.21.11", pack="family.mrpack")
    servers_status(site.root, main={"mods": {"loader": "fabric", "minecraft": "1.21.11"}})
    assert "Minecraft 1.21.11 · Fabric" in page(site, "/servers")


def test_the_servers_list_shows_vanilla_from_current_txt(site: Portal) -> None:
    control_status(site, version="1.21.11")
    current(site, "The server runs vanilla 1.21.11")
    assert "Minecraft 1.21.11 · Vanilla (Fabric)" in page(site, "/servers")


def test_the_servers_list_shows_nothing_when_nothing_is_known(site: Portal) -> None:
    control_status(site)
    body = page(site, "/servers")
    assert 'class="software"' not in body


def test_the_server_page_shows_the_version_software_and_loader_version(site: Portal) -> None:
    control_status(site, version="1.21.11", pack="Family_1.0.mrpack")
    current(site, "The server runs Family 1.0.mrpack")
    upload(site, "Family 1.0.mrpack")
    body = page(site, "/s/main/")
    assert "<dt>Minecraft</dt><dd>1.21.11</dd>" in body
    assert "<dt>Software</dt><dd>Fabric (loader 0.18.4)</dd>" in body


def test_the_server_page_says_vanilla_needs_no_mods(site: Portal) -> None:
    control_status(site, software="vanilla", version="26.1", pack="")
    body = page(site, "/s/main/")
    assert "<dt>Minecraft</dt><dd>26.1</dd>" in body
    assert "Vanilla (Fabric) (only the essentials: vanilla clients can join, Fabric mods can be added)" in body


def test_the_pack_page_names_vanilla_and_lets_every_upload_go(site: Portal) -> None:
    control_status(site, software="vanilla", version="1.21.11", pack="")
    current(site, "The server runs vanilla 1.21.11")
    upload(site, "Family 1.0.mrpack", mtime=1_000_000)
    (site.packs_dir / "VANILLA.json").write_text('{"v": 1, "version": ""}')
    os.utime(site.packs_dir / "VANILLA.json", (2_000_000, 2_000_000))
    body = page(site, "/s/main/packs", maintainer())
    assert "The server runs Vanilla (Fabric) 1.21.11, without a modpack" in body
    assert "badge_next" not in body and ">next<" not in body
    assert 'name="name" value="Family 1.0.mrpack"' in body


def test_the_pack_page_shows_the_next_upload_after_a_vanilla_choice(site: Portal) -> None:
    current(site, "The server runs vanilla 1.21.11")
    (site.packs_dir / "VANILLA.json").write_text('{"v": 1, "version": ""}')
    os.utime(site.packs_dir / "VANILLA.json", (1_000_000, 1_000_000))
    upload(site, "Family 1.0.mrpack", mtime=2_000_000)
    assert ">next<" in page(site, "/s/main/packs")


def test_the_pack_page_says_the_server_goes_to_vanilla(site: Portal) -> None:
    control_status(site, software="modpack", version="1.21.11", pack="Family_1.0.mrpack")
    current(site, "The server runs Family 1.0.mrpack")
    upload(site, "Family 1.0.mrpack", mtime=1_000_000)
    (site.packs_dir / "VANILLA.json").write_text('{"v": 1, "version": ""}')
    os.utime(site.packs_dir / "VANILLA.json", (2_000_000, 2_000_000))
    body = page(site, "/s/main/packs")
    assert "The server switches to Vanilla (Fabric)" in body
    assert "Minecraft 1.21.11 · Fabric" in body


def test_the_front_page_shows_the_version_alone(site: Portal) -> None:
    control_status(site, software="modpack", version="1.21.11", loader="fabric", loader_version="0.18.4")
    body = text(site.get("/"))
    assert "Minecraft 1.21.11" in body
    assert "Fabric" not in body and "0.18.4" not in body


# Review findings: an upload named like vanilla, a link, a stale vanilla line, a tie, a failure.


def test_an_upload_named_like_vanilla_is_an_upload(site: Portal) -> None:
    upload(site, "vanilla 1.21.mrpack")
    current(site, "The server runs vanilla 1.21.mrpack")
    assert software.vanilla_version("vanilla 1.21.mrpack") == ""
    assert software.vanilla_version("vanilla 1.21.MRPACK") == ""
    body = page(site, "/s/main/packs")
    assert "The server runs vanilla" not in body
    assert ">current<" in body


def test_an_upload_behind_a_link_is_not_read(site: Portal) -> None:
    upload(site, "Real.mrpack")
    (site.packs_dir / "Link.mrpack").symlink_to(site.packs_dir / "Real.mrpack")
    assert software.upload_software(site.packs_dir, "Link.mrpack") == Software()


def test_a_failed_read_is_not_kept(site: Portal) -> None:
    (site.packs_dir / "Late.mrpack").write_text("not yet a zip")
    assert software.upload_software(site.packs_dir, "Late.mrpack") == Software()
    upload(site, "Late.mrpack")
    assert software.upload_software(site.packs_dir, "Late.mrpack").loader == "fabric"


def test_a_replacement_with_the_same_size_and_time_is_read_again(site: Portal) -> None:
    fabric: dict[str, Any] = {
        "game": "minecraft",
        "files": [],
        "dependencies": {"minecraft": "1.21.11", "fabric-loader": "0.18.4"},
    }
    upload(site, "Same.mrpack", fabric, mtime=1_000_000)
    first = software.upload_software(site.packs_dir, "Same.mrpack")
    index: dict[str, Any] = {
        "game": "minecraft",
        "files": [],
        "dependencies": {"minecraft": "1.21.11", "quilt-loader": "0.18.40"},
    }
    replacement = site.packs_dir / "replacement"
    replacement.write_bytes(modpack(index))
    os.utime(replacement, (1_000_000, 1_000_000))
    assert replacement.stat().st_size == (site.packs_dir / "Same.mrpack").stat().st_size
    replacement.replace(site.packs_dir / "Same.mrpack")
    assert first.loader == "fabric"
    assert software.upload_software(site.packs_dir, "Same.mrpack").loader == "quilt"


def test_a_vanilla_line_the_status_contradicts_offers_no_deletion(site: Portal) -> None:
    control_status(site, software="modpack", version="1.21.11", pack="Family_1.0.mrpack")
    current(site, "The server runs vanilla 1.21.11")
    upload(site, "Family 1.0.mrpack")
    body = page(site, "/s/main/packs", maintainer())
    assert "The server runs vanilla" not in body
    assert 'name="name" value="Family 1.0.mrpack"' not in body


def test_a_vanilla_choice_as_old_as_the_newest_upload_leaves_the_upload_next(site: Portal) -> None:
    current(site, "The server runs vanilla 1.21.11")
    upload(site, "Family 1.0.mrpack", mtime=1_000_000)
    (site.packs_dir / "VANILLA.json").write_text('{"v": 1, "version": ""}')
    os.utime(site.packs_dir / "VANILLA.json", (1_000_000, 1_000_000))
    assert ">next<" in page(site, "/s/main/packs")
