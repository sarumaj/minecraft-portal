"""Vanilla chosen in the portal: "Run without a modpack" on the pack page (the packs mode writes
VANILLA.json with a version servers-status offers, or takes it back), a vanilla version on /new
(the create request's software and version), the versions older than the world's refused and
explained, and the world's version shown. A host that offers no versions leaves "the newest"."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import os
import re
from typing import Any

from conftest import Portal, family, maintainer, modpack, servers_status, text

from minecraft_portal import lifecycle, servers, software, ui

STAMP = "2026-12-14T10:00:00Z"
OFFER = {"versions": ["1.20.1", "1.21.11", "26.1"], "default": "26.1"}


def offered(site: Portal, offer: Any = None, **parts: Any) -> None:
    """servers-status with vanilla's offer (kept fresh)."""
    content = servers_status(site.root) | {"vanilla": OFFER if offer is None else offer} | parts
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))


def control_status(site: Portal, **server: Any) -> None:
    entry: dict[str, Any] = {"state": "sleeping", "players": list[str](), "updated": STAMP} | server
    (site.root / "control-status" / "status.json").write_text(json.dumps({"servers": {"main": {"server": entry}}}))


def choice(site: Portal) -> dict[str, Any]:
    return json.loads((site.packs_dir / "VANILLA.json").read_text())


def page(site: Portal, target: str, headers: dict[str, str] | None = None) -> str:
    response = site.get(target, headers or maintainer())
    assert response.status == 200
    return text(response)


# The offer and the downgrade rule.


def test_the_offer_is_read_checked_and_its_default_one_of_it() -> None:
    assert servers.read_offer(OFFER) == servers.Offer(("1.20.1", "1.21.11", "26.1"), "26.1")
    found = servers.read_offer({"versions": ["1.21", "1.21", "../x", 5, "26.1"], "default": "9.9"})
    assert found == servers.Offer(("1.21", "26.1"), "26.1")
    assert servers.read_offer(None) == servers.Offer()
    assert servers.read_offer({"versions": [f"1.{n}" for n in range(80)]}).versions[-1] == "1.49"


def test_a_version_older_than_the_world_is_refused() -> None:
    assert software.refused_for_world("1.21.11", "26.1")
    assert software.refused_for_world("1.21.9", "1.21.11")
    assert not software.refused_for_world("1.21.11", "1.21.11")
    assert not software.refused_for_world("26.1", "1.21.11")
    assert not software.refused_for_world("1.20", "")
    # A world of a snapshot takes its own version alone.
    assert software.refused_for_world("26.1", "25w45a")


def test_the_picker_lists_the_newest_first_and_defaults_to_the_newest_allowed() -> None:
    found = ui.version_choices(("1.20.1", "1.21.11", "26.1"), "26.1", "1.21.11")
    assert [(c.version, c.refused, c.default) for c in found] == [
        ("26.1", False, True),
        ("1.21.11", False, False),
        ("1.20.1", True, False),
    ]


# The pack page.


def test_the_pack_page_offers_vanilla_with_the_hosts_versions_and_greys_out_older_ones(site: Portal) -> None:
    offered(site)
    control_status(site, world_version="1.21.11", software="modpack", version="1.21.11")
    body = page(site, "/s/main/packs")
    assert "Run without a modpack" in body
    assert 'action="/packs/software"' in body
    assert '<option value="vanilla:26.1" selected>Vanilla (Fabric) 26.1</option>' in body
    # What "Vanilla (Fabric)" is, beside the picker.
    assert "Fabric with only the essentials. Vanilla clients can join, and you can add Fabric mods." in body
    assert '<option value="vanilla:1.20.1" disabled>Vanilla (Fabric) 1.20.1 (older than the world)</option>' in body
    assert "The world was last saved by Minecraft 1.21.11" in body


def test_without_an_offer_the_pack_page_offers_the_newest(site: Portal) -> None:
    body = page(site, "/s/main/packs")
    assert '<option value="vanilla:" selected>Vanilla (Fabric), the newest the server supports</option>' in body


def test_the_family_gets_no_vanilla_form(site: Portal) -> None:
    offered(site)
    assert 'action="/packs/software"' not in page(site, "/s/main/packs", family())


def test_choosing_vanilla_writes_the_hosts_contract(site: Portal) -> None:
    offered(site)
    response = site.post(
        "/packs/software", maintainer(), action="choose", software="vanilla", confirm="main", version="1.21.11"
    )
    assert response.status == 303
    assert response.headers["location"].endswith("/s/main/packs?m=vanilla_chosen")
    assert choice(site) == {"v": 1, "version": "1.21.11"}
    assert os.stat(site.packs_dir / "VANILLA.json").st_mode & 0o777 == 0o640
    assert [p.name for p in site.packs_dir.iterdir() if p.name.startswith(".")] == []


def test_choosing_the_newest_writes_an_empty_version(site: Portal) -> None:
    response = site.post(
        "/packs/software", maintainer(), action="choose", software="vanilla", confirm="main", version=""
    )
    assert response.status == 303
    assert choice(site) == {"v": 1, "version": ""}


def test_a_version_the_host_does_not_offer_is_refused(site: Portal) -> None:
    offered(site)
    response = site.post(
        "/packs/software", maintainer(), action="choose", software="vanilla", confirm="main", version="1.8.9"
    )
    assert response.headers["location"].endswith("?m=version_not_offered")
    assert not (site.packs_dir / "VANILLA.json").exists()


def test_a_family_member_cannot_choose_vanilla(site: Portal) -> None:
    response = site.post("/packs/software", family(), action="choose", software="vanilla", confirm="main", version="")
    assert response.status == 403
    assert not (site.packs_dir / "VANILLA.json").exists()


def test_choosing_again_makes_the_choice_newer_than_an_upload(site: Portal) -> None:
    site.post("/packs/software", maintainer(), action="choose", software="vanilla", confirm="main", version="")
    os.utime(site.packs_dir / "VANILLA.json", (1_000, 1_000))
    (site.packs_dir / "Family.mrpack").write_bytes(modpack())
    site.post("/packs/software", maintainer(), action="choose", software="vanilla", confirm="main", version="")
    assert os.stat(site.packs_dir / "VANILLA.json").st_mtime > os.stat(site.packs_dir / "Family.mrpack").st_mtime


def test_back_to_the_newest_modpack_removes_the_choice(site: Portal) -> None:
    (site.packs_dir / "Family.mrpack").write_bytes(modpack())
    site.post("/packs/software", maintainer(), action="choose", software="vanilla", confirm="main", version="")
    assert "Back to the newest modpack" in page(site, "/s/main/packs")
    response = site.post("/packs/software", maintainer(), action="clear")
    assert response.headers["location"].endswith("?m=vanilla_cleared")
    assert not (site.packs_dir / "VANILLA.json").exists()
    again = site.post("/packs/software", maintainer(), action="clear")
    assert again.headers["location"].endswith("?m=vanilla_missing")


def test_a_link_in_place_of_the_choice_is_not_removed_and_not_followed(site: Portal) -> None:
    target = site.root / "elsewhere.json"
    target.write_text("{}")
    (site.packs_dir / "VANILLA.json").symlink_to(target)
    response = site.post("/packs/software", maintainer(), action="clear")
    assert response.headers["location"].endswith("?m=vanilla_missing")
    site.post("/packs/software", maintainer(), action="choose", software="vanilla", confirm="main", version="")
    assert target.read_text() == "{}"
    assert not (site.packs_dir / "VANILLA.json").is_symlink()


def test_another_action_or_software_is_no_choice(site: Portal) -> None:
    response = site.post("/packs/software", maintainer(), action="drop", version="")
    assert response.headers["location"].endswith("?m=vanilla_bad")
    response = site.post("/packs/software", maintainer(), action="choose", software="forge", version="")
    assert response.headers["location"].endswith("?m=vanilla_bad")
    assert not (site.packs_dir / "VANILLA.json").exists()


# The server page.


def test_the_server_page_shows_the_worlds_version(site: Portal) -> None:
    control_status(site, world_version="1.21.11")
    assert "<dt>World</dt><dd>last saved by Minecraft 1.21.11</dd>" in page(site, "/s/main/", family())


# A new server.


def created(site: Portal) -> list[dict[str, Any]]:
    return [json.loads(p.read_text()) for p in sorted((site.root / "server-requests").glob("*.json"))]


def create(site: Portal, **form: str) -> Any:
    fields: dict[str, Any] = {"title": "Sky Island", "tier": "small"} | form
    return site.post("/servers/create", maintainer(), server="skyblock", **fields)


def test_the_new_server_form_offers_vanilla_versions(site: Portal) -> None:
    offered(site)
    body = page(site, "/new")
    assert '<select id="new-version" name="choice">' in body
    assert re.search(
        r'<option value="vanilla:26.1" selected>Vanilla \(Fabric\) 26.1</option>\s*<option value="vanilla:1.21.11">',
        body,
    )
    assert "Fabric with only the essentials. Vanilla clients can join, and you can add Fabric mods." in body


def test_without_an_offer_the_new_server_form_has_no_version(site: Portal) -> None:
    assert 'name="version"' not in page(site, "/new")


def test_a_new_vanilla_server_names_its_software_and_version(site: Portal) -> None:
    offered(site)
    response = create(site, version="1.21.11")
    assert response.status == 303
    [request] = created(site)
    assert (request["software"], request["version"]) == ("vanilla", "1.21.11")
    assert lifecycle.valid(request)


def test_a_new_server_copying_a_modpack_names_no_version(site: Portal) -> None:
    offered(site)
    create(site, version="1.21.11", pack_from="main")
    [request] = created(site)
    assert "software" not in request and "version" not in request and request["pack_from"] == "main"


def test_a_new_server_on_a_version_not_offered_is_refused(site: Portal) -> None:
    offered(site)
    response = create(site, version="1.8.9")
    assert response.headers["location"] == "/new?m=version_not_offered"
    assert not created(site)


def test_a_request_with_a_software_beside_a_modpack_is_no_contracts() -> None:
    base = {"v": 1, "id": "20261214T100000Z-0123abcd", "action": "create", "by": "oscar", "created": STAMP}
    base |= {"server": "skyblock", "title": "Sky", "tier": "small"}
    assert lifecycle.valid(base | {"software": "vanilla", "version": "26.1"})
    assert not lifecycle.valid(base | {"software": "vanilla"})
    assert not lifecycle.valid(base | {"software": "forge", "version": "26.1"})
    both = base | {"software": "vanilla", "version": "26.1", "pack_from": "main", "pack_from_instance": "0" * 32}
    assert not lifecycle.valid(both)


# Review findings: a picker with nothing allowed, no version sent, an upload stamped in the future,
# a server's folder that is a link, a choice an upload after it overrides.


def test_a_world_newer_than_every_offer_gets_no_vanilla_form(site: Portal) -> None:
    offered(site)
    control_status(site, world_version="27.1")
    body = page(site, "/s/main/packs")
    assert "Every version offered is older than the world" in body
    assert 'action="/packs/software"' not in body.split("h-vanilla")[1].split("</section>")[0]


def test_a_choice_without_a_version_field_is_no_choice(site: Portal) -> None:
    response = site.post("/packs/software", maintainer(), action="choose", software="vanilla")
    assert response.headers["location"].endswith("?m=vanilla_bad")
    assert not (site.packs_dir / "VANILLA.json").exists()


def test_the_choice_is_newer_than_an_upload_stamped_in_the_future(site: Portal) -> None:
    (site.packs_dir / "Family.mrpack").write_bytes(modpack())
    future = 4_000_000_000.0
    os.utime(site.packs_dir / "Family.mrpack", (future, future))
    site.post("/packs/software", maintainer(), action="choose", software="vanilla", confirm="main", version="")
    assert os.stat(site.packs_dir / "VANILLA.json").st_mtime > future


def test_a_servers_packs_folder_that_is_a_link_is_not_written(site: Portal) -> None:
    other = site.root / "packs" / "creative"
    site.packs_dir.rmdir()
    site.packs_dir.symlink_to(other)
    response = site.post(
        "/packs/software", maintainer(), action="choose", software="vanilla", confirm="main", version=""
    )
    assert response.status >= 400 or "VANILLA" not in str(response.headers.get("location", ""))
    assert not (other / "VANILLA.json").exists()


def test_a_choice_an_upload_overrides_offers_no_way_back(site: Portal) -> None:
    site.post("/packs/software", maintainer(), action="choose", software="vanilla", confirm="main", version="")
    os.utime(site.packs_dir / "VANILLA.json", (1_000, 1_000))
    (site.packs_dir / "Family.mrpack").write_bytes(modpack())
    assert "Back to the newest modpack" not in page(site, "/s/main/packs")
