"""The texts say what really runs (UI review 0.12.0, W1–W8): Paper and Purpur's plugins are on the
Mods page, a modpack is a Fabric one and switches the server a few minutes after it is the newest
upload, a change a server takes at its start applies at its "next start", the managers' zone is
not "for the maintainers", a maintainer is not told to tell a maintainer, an error's way back says
where it goes."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

from conftest import Portal, family, maintainer, text

from minecraft_portal import ui
from minecraft_portal.texts import TEXTS


def test_paper_and_purpur_say_where_their_plugins_are_added() -> None:
    for key in ("paper_current", "purpur_current"):
        assert "does not manage plugins" not in TEXTS[key] and "on the Mods page" in TEXTS[key]


def test_a_modpack_is_a_fabric_one_and_switches_the_server_as_an_upload_does() -> None:
    assert TEXTS["upload_hint"].startswith("A Fabric modpack (.mrpack)")
    intro = TEXTS["modpacks_intro"]
    assert "next start" not in intro and "switches to it a few minutes later, after a backup" in intro


def test_no_text_says_next_restart() -> None:
    assert [key for key, value in TEXTS.items() if "next restart" in value] == []


def test_the_managers_zone_is_for_everyone_who_manages() -> None:
    assert TEXTS["zone"] == "Managing the server"


def test_a_maintainer_is_told_where_to_look_instead_of_to_tell_a_maintainer() -> None:
    assert ui.Words()("unreadable") == "Something this page needs cannot be read; tell a maintainer."
    told = ui.Words(maintainer=True)
    assert (
        told.plain("unreadable")
        == "Something this page needs cannot be read; the portal's and the host's logs say why."
    )
    assert all(ui.TELL not in told.plain(key) for key, value in TEXTS.items() if "{" not in value)


def test_the_pages_speak_to_their_reader(site: Portal) -> None:
    assert "tell a maintainer" in text(site.get("/s/main/join?m=full", family()))
    shown = text(site.get("/s/main/join?m=full", maintainer()))
    assert "tell a maintainer" not in shown and "the portal&#39;s and the host&#39;s logs say why" in shown


def test_an_error_s_way_back_says_where_it_goes(site: Portal) -> None:
    assert ">Back to the servers</a>" in text(site.get("/s/nope", maintainer()))
