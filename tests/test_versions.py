"""Versions v1: Paper and Purpur beside vanilla where the host offers them (servers-status
"paper", "purpur"), chosen at creation and on the pack page (SOFTWARE.json; vanilla stays
VANILLA.json, at most one of the two), a switch of software or version confirmed by the server's
name typed and never older than the world, and what a Paper or Purpur server shows."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import os
from typing import Any

from conftest import Portal, family, maintainer, modpack, servers_status, text

from minecraft_portal import lifecycle, packs, servers, software, ui
from minecraft_portal.software import Software

STAMP = "2026-12-14T10:00:00Z"
VANILLA = {"versions": ["1.16.5", "1.21.11", "26.1"], "default": "26.1"}
PAPER = {"versions": ["1.13.2", "1.21.11", "26.1"], "default": "26.1"}
# The picker's options (one per software and version).
PICKED = tuple(f'<option value="{name}:' for name in servers.SOFTWARE)
PURPUR = {"versions": ["1.21.11"], "default": "1.21.11"}


def offered(site: Portal, **offers: Any) -> None:
    content = servers_status(site.root) | {"vanilla": VANILLA, "paper": PAPER, "purpur": PURPUR} | offers
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))


def control_status(site: Portal, **server: Any) -> None:
    entry: dict[str, Any] = {"state": "sleeping", "players": list[str](), "updated": STAMP} | server
    (site.root / "control-status" / "status.json").write_text(json.dumps({"servers": {"main": {"server": entry}}}))


def page(site: Portal, target: str, headers: dict[str, str] | None = None) -> str:
    response = site.get(target, headers or maintainer())
    assert response.status == 200
    return text(response)


def choose(site: Portal, choice: str, confirm: str = "main") -> str:
    response = site.post("/packs/software", maintainer(), action="choose", choice=choice, confirm=confirm)
    assert response.status == 303
    return str(response.headers["location"])


def files(site: Portal) -> list[str]:
    return sorted(path.name for path in site.packs_dir.iterdir())


# The offers and the picker.


def test_paper_and_purpur_offers_are_read() -> None:
    every = servers.Servers(paper=servers.read_offer(PAPER), purpur=servers.read_offer(PURPUR))
    assert every.offer("paper").versions == ("1.13.2", "1.21.11", "26.1")
    assert every.offer("purpur").default == "1.21.11"
    assert every.offer("forge") == servers.Offer()


def test_the_picker_groups_by_software_and_selects_the_running_softwares_default() -> None:
    offers = {name: servers.read_offer(value) for name, value in (("vanilla", VANILLA), ("paper", PAPER))}
    groups = ui.software_groups(offers, "1.21.11", "paper")
    assert [group.software for group in groups] == ["vanilla", "paper"]
    selected = [(g.software, c.version) for g in groups for c in g.choices if c.default]
    assert selected == [("paper", "26.1")]
    assert [c.refused for c in groups[1].choices] == [False, False, True]


def test_without_offers_the_picker_is_vanilla_the_newest() -> None:
    groups = ui.software_groups({}, "")
    assert [(g.software, [c.version for c in g.choices]) for g in groups] == [("vanilla", [""])]
    assert ui.any_allowed(groups)


def test_the_pack_page_offers_paper_and_purpur_in_groups(site: Portal) -> None:
    offered(site)
    body = page(site, "/s/main/packs")
    assert '<optgroup label="Paper">' in body and '<optgroup label="Purpur">' in body
    assert '<option value="paper:1.21.11">Paper 1.21.11</option>' in body
    assert 'name="confirm" required' in body


def test_a_host_without_paper_offers_none(site: Portal) -> None:
    offered(site, paper=None, purpur=None)
    body = page(site, "/s/main/packs")
    assert "Paper" not in body.split("h-vanilla")[1].split("</section>")[0]


# The choice.


def test_choosing_paper_writes_software_json_and_drops_vanilla_json(site: Portal) -> None:
    offered(site)
    (site.packs_dir / "VANILLA.json").write_text('{"v": 1, "version": ""}')
    assert choose(site, "paper:1.21.11").endswith("?m=vanilla_chosen")
    assert json.loads((site.packs_dir / "SOFTWARE.json").read_text()) == {
        "v": 1,
        "software": "paper",
        "version": "1.21.11",
    }
    assert "VANILLA.json" not in files(site)
    assert packs.chosen_software(site.packs_dir) == "paper"


def test_choosing_vanilla_drops_software_json(site: Portal) -> None:
    offered(site)
    choose(site, "purpur:1.21.11")
    choose(site, "vanilla:26.1")
    assert "SOFTWARE.json" not in files(site)
    assert json.loads((site.packs_dir / "VANILLA.json").read_text()) == {"v": 1, "version": "26.1"}


def test_paper_needs_a_version_the_host_offers(site: Portal) -> None:
    offered(site)
    assert choose(site, "paper:").endswith("?m=version_not_offered")
    assert choose(site, "purpur:26.1").endswith("?m=version_not_offered")
    offered(site, paper=None)
    assert choose(site, "paper:1.21.11").endswith("?m=version_not_offered")
    assert choose(site, "forge:1.21.11").endswith("?m=vanilla_bad")
    assert "SOFTWARE.json" not in files(site)


def test_a_switch_needs_the_servers_name_typed(site: Portal) -> None:
    offered(site)
    assert choose(site, "paper:1.21.11", confirm="creative").endswith("?m=switch_confirm_mismatch")
    assert choose(site, "paper:1.21.11", confirm="").endswith("?m=switch_confirm_mismatch")
    assert choose(site, "paper:1.21.11", confirm=" main ").endswith("?m=vanilla_chosen")


def test_a_version_older_than_the_world_is_refused_by_the_writer(site: Portal) -> None:
    offered(site)
    control_status(site, world_version="26.1")
    assert choose(site, "paper:1.21.11").endswith("?m=version_downgrade")
    assert "SOFTWARE.json" not in files(site)
    assert choose(site, "paper:26.1").endswith("?m=vanilla_chosen")


def test_taking_the_choice_back_removes_either_file(site: Portal) -> None:
    offered(site)
    choose(site, "paper:1.21.11")
    response = site.post("/packs/software", maintainer(), action="clear")
    assert response.headers["location"].endswith("?m=vanilla_cleared")
    assert "SOFTWARE.json" not in files(site)


def test_a_software_json_that_is_a_link_or_not_understood_names_nothing(site: Portal) -> None:
    target = site.root / "elsewhere.json"
    target.write_text('{"software": "paper"}')
    (site.packs_dir / "SOFTWARE.json").symlink_to(target)
    assert packs.chosen_software(site.packs_dir) == ""
    (site.packs_dir / "SOFTWARE.json").unlink()
    (site.packs_dir / "SOFTWARE.json").write_text('{"software": "forge"}')
    assert packs.chosen_software(site.packs_dir) == ""


def test_the_newest_choice_file_wins(site: Portal) -> None:
    (site.packs_dir / "VANILLA.json").write_text("{}")
    (site.packs_dir / "SOFTWARE.json").write_text('{"v": 1, "software": "purpur", "version": "1.21.11"}')
    os.utime(site.packs_dir / "VANILLA.json", (1_000, 1_000))
    assert packs.chosen_software(site.packs_dir) == "purpur"
    os.utime(site.packs_dir / "VANILLA.json", (4_000_000_000, 4_000_000_000))
    assert packs.chosen_software(site.packs_dir) == "vanilla"


# A Paper or Purpur server.


def test_current_txt_names_paper_and_purpur() -> None:
    assert software.current_software("paper 1.21.11") == Software("paper", "1.21.11")
    assert software.current_software("purpur 26.1") == Software("purpur", "26.1")
    assert software.current_software("paper 1.21.mrpack") == Software()
    assert software.current_software("spigot 1.21") == Software()


def test_the_pack_page_of_a_paper_server_says_plugins_not_mods(site: Portal) -> None:
    offered(site)
    (site.packs_dir / "CURRENT.txt").write_text("The server runs paper 1.21.11\n")
    (site.packs_dir / "Family.mrpack").write_bytes(modpack())
    body = page(site, "/s/main/packs")
    assert "The server runs Paper 1.21.11, without a modpack" in body
    assert "An upload switches the server to that modpack (Fabric)" in body
    selected = [line for line in body.splitlines() if " selected>" in line and line.startswith(PICKED)]
    assert selected == ['<option value="paper:26.1" selected>Paper 26.1</option>']


def test_the_server_page_names_paper_and_its_build(site: Portal) -> None:
    control_status(site, software="paper", version="1.21.11", loader_version="123")
    body = page(site, "/s/main/", family())
    assert "<dt>Software</dt><dd>Paper (build 123)</dd>" in body


def test_the_pack_page_says_the_server_switches_to_purpur(site: Portal) -> None:
    (site.packs_dir / "CURRENT.txt").write_text("The server runs Family.mrpack\n")
    (site.packs_dir / "Family.mrpack").write_bytes(modpack())
    os.utime(site.packs_dir / "Family.mrpack", (1_000, 1_000))
    (site.packs_dir / "SOFTWARE.json").write_text('{"v": 1, "software": "purpur", "version": "1.21.11"}')
    assert "The server switches to Purpur" in page(site, "/s/main/packs", family())


# A new server.


def test_a_new_paper_server_names_its_software_and_version(site: Portal) -> None:
    offered(site)
    body = page(site, "/new")
    assert '<option value="purpur:1.21.11">Purpur 1.21.11</option>' in body
    response = site.post(
        "/servers/create", maintainer(), server="skyblock", title="Sky", tier="small", choice="paper:1.21.11"
    )
    assert response.status == 303
    [request] = [json.loads(p.read_text()) for p in (site.root / "server-requests").glob("*.json")]
    assert (request["software"], request["version"]) == ("paper", "1.21.11")
    assert lifecycle.valid(request)


def test_a_new_server_on_vanilla_the_newest_names_no_software(site: Portal) -> None:
    site.post("/servers/create", maintainer(), server="skyblock", title="Sky", tier="small", choice="vanilla:")
    [request] = [json.loads(p.read_text()) for p in (site.root / "server-requests").glob("*.json")]
    assert "software" not in request


# Review findings: a choice without its separator, an earlier choice left behind, the running
# software from the control status, a SOFTWARE.json not of the contract, the other form's fields.


def test_a_choice_needs_its_separator_and_names_a_listed_vanilla_version(site: Portal) -> None:
    offered(site)
    control_status(site, world_version="27.1")
    assert choose(site, "vanilla").endswith("?m=vanilla_bad")
    assert choose(site, "vanilla:").endswith("?m=version_not_offered")
    assert files(site) == []


def test_a_new_choice_is_newer_than_an_earlier_one_left_behind(site: Portal) -> None:
    offered(site)
    (site.packs_dir / "VANILLA.json").write_text("{}")
    os.utime(site.packs_dir / "VANILLA.json", (4_000_000_000, 4_000_000_000))
    (site.packs_dir / "VANILLA.json").chmod(0o640)
    choose(site, "paper:1.21.11")
    assert os.stat(site.packs_dir / "SOFTWARE.json").st_mtime > 4_000_000_000


def test_the_picker_prefers_the_software_the_control_status_observes(site: Portal) -> None:
    offered(site)
    control_status(site, software="paper", version="1.21.11")
    body = page(site, "/s/main/packs")
    assert '<option value="paper:26.1" selected>Paper 26.1</option>' in body


def test_a_software_json_of_another_contract_or_without_a_version_names_nothing(site: Portal) -> None:
    for content in ('{"software": "paper", "version": "1.21"}', '{"v": 1, "software": "paper", "version": ""}'):
        (site.packs_dir / "SOFTWARE.json").write_text(content)
        assert packs.chosen_software(site.packs_dir) == ""


def test_paper_by_separate_fields_and_then_purpur_over_it(site: Portal) -> None:
    offered(site)
    response = site.post(
        "/packs/software", maintainer(), action="choose", software="paper", version="26.1", confirm="main"
    )
    assert response.headers["location"].endswith("?m=vanilla_chosen")
    choose(site, "purpur:1.21.11")
    assert packs.chosen_software(site.packs_dir) == "purpur"
    assert files(site) == ["SOFTWARE.json"]


def test_a_link_at_the_choice_files_names_is_replaced_not_followed(site: Portal) -> None:
    offered(site)
    target = site.root / "elsewhere.json"
    target.write_text("{}")
    (site.packs_dir / "SOFTWARE.json").symlink_to(target)
    (site.packs_dir / "VANILLA.json").symlink_to(target)
    choose(site, "paper:1.21.11")
    assert target.read_text() == "{}"
    assert not (site.packs_dir / "SOFTWARE.json").is_symlink()


def test_the_family_cannot_choose_paper(site: Portal) -> None:
    offered(site)
    response = site.post("/packs/software", family(), action="choose", choice="paper:1.21.11", confirm="main")
    assert response.status == 403
    assert files(site) == []
