"""The pages' look (the approved mockup of 2026-12-24): the status card in each state with its
start button's words, the maintainers' area, every destructive action behind a confirmation,
the faces and the player bar, and the rules every page keeps (no inline style or script, one
h1, the current page marked once, labels for every input)."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from typing import Any

import pytest
from conftest import Portal, family, maintainer, text, world_zip, untimed

from minecraft_portal import ui

STAMP = "2026-12-14T10:00:00Z"


def status(site: Portal, state: str, players: tuple[str, ...] = ()) -> None:
    entry = {"state": state, "players": list(players), "max_players": 10, "updated": STAMP}
    content = {
        "servers": {"main": {"server": entry, "players": {"ops": [], "inventory_ops": ["Steve"], "bans": ["Griefer"]}}}
    }
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))


def page(site: Portal, target: str, headers: dict[str, str]) -> str:
    response = site.get(target, headers)
    assert response.status == 200, target
    return text(response)


@pytest.mark.parametrize(
    ("state", "word", "button"),
    [
        ("online", "Online", ""),
        ("starting", "Starting", ""),
        ("busy", "Being changed", ""),
        ("sleeping", "Sleeping", "Wake the server up"),
        ("stopped", "Stopped", "Start the server"),
        ("failed", "Not running right", "Try to start it"),
        ("", "Not known yet", "Start the server"),
    ],
)
def test_the_status_card_shows_each_state_and_its_start(site: Portal, state: str, word: str, button: str) -> None:
    status(site, state)
    shown = page(site, "/s/main/", family())
    scene = state or "unknown"
    assert f'<section class="card status is-{scene}" aria-labelledby="h-status">' in shown
    assert f'<span class="eyebrow">Server status</span><span class="state-word">{word}</span></h1>' in shown
    assert shown.count("<h1") == 1
    assert ('<span class="zzz">' in shown) == (state == "sleeping")
    if button:
        assert '<button class="go big"><svg class="px i-play"' in shown and f"</svg> {button}</button>" in shown
    else:
        assert 'action="/server/start"' not in shown


def test_a_family_member_not_let_in_sees_why_instead_of_a_button(site: Portal) -> None:
    status(site, "sleeping")
    shown = page(site, "/s/creative/", family())
    assert 'action="/server/start"' not in shown and '<p class="callout"><svg class="px i-lock"' in shown
    # The family gets "Play on it" with the address and the two steps; no maintainers' area.
    assert (
        '<h2 id="h-play">Play on it</h2>' in shown
        and '<code class="addr">creative.minecraft.example.org</code>' in shown
    )
    assert '<p class="zone">' not in shown


def test_the_maintainers_area_is_set_apart_below_the_status(site: Portal) -> None:
    status(site, "online", ("Alex_1", "Sunny_Builder"))
    shown = page(site, "/s/main/", maintainer())
    assert shown.index('class="card status') < shown.index('<p class="zone">Managing the server</p>')
    assert shown.index('<p class="zone">') < shown.index("Server controls") < shown.index("Settings")
    assert shown.index("Settings</h2>") < shown.index("Recent actions")
    assert "Play on it" not in shown
    # Faces for the players online, with their initials and colour.
    initials, colour = ui.face("Sunny_Builder")
    assert f'<span class="face {colour} lg" aria-hidden="true">{initials}</span>Sunny_Builder' in shown
    assert '<span class="xp x2" aria-hidden="true">' in shown
    # The settings as they are, changed on the options page; there, when each applies.
    assert '<a class="button quiet" href="/s/main/options">' in shown
    options = page(site, "/s/main/options", maintainer())
    assert '<span class="when now">' in options and "These apply at the server&#39;s next start." in options


class Confirmations(HTMLParser):
    """Each red (danger) button with the details.confirm around it, if any (or in a form that asks
    for the server's name typed: confirm); each details.confirm with what it holds (the summary's
    two texts, the explanation, its button)."""

    VOID = frozenset({"input", "img", "meta", "link", "br", "hr", "path"})

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[tuple[str, str]] = []
        self.dangers: list[bool] = []
        self.boxes: list[dict[str, bool]] = []
        self.open_boxes: list[int] = []
        self.typed: set[int] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        classes = dict(attrs).get("class") or ""
        inside = [index for index, (name, kind) in enumerate(self.stack) if name == "details" and "confirm" in kind]
        if inside:
            box = self.boxes[self.open_boxes[-1]]
            in_body = any(name == "div" and kind == "confirm-body" for name, kind in self.stack)
            box["closed"] = box["closed"] or "when-closed" in classes
            box["open"] = box["open"] or "when-open" in classes
            box["explained"] = box["explained"] or (tag == "p" and in_body)
            box["button"] = box["button"] or (tag == "button" and in_body and "danger" in classes.split())
        if tag == "details" and "confirm" in classes:
            self.boxes.append({"closed": False, "open": False, "explained": False, "button": False})
            self.open_boxes.append(len(self.boxes) - 1)
        forms = [index for index, (name, _) in enumerate(self.stack) if name == "form"]
        if tag == "input" and dict(attrs).get("name") == "confirm" and forms:
            self.typed.add(forms[-1])
        if tag == "button" and "danger" in classes.split():
            self.dangers.append(bool(inside) or bool(forms and forms[-1] in self.typed))
        if tag not in self.VOID:
            self.stack.append((tag, classes))

    def handle_endtag(self, tag: str) -> None:
        if tag not in (name for name, _ in self.stack):
            return
        while self.stack:
            name, kind = self.stack.pop()
            self.typed.discard(len(self.stack))
            if name == "details" and "confirm" in kind:
                self.open_boxes.pop()
            if name == tag:
                break


def confirmations(shown: str) -> Confirmations:
    found = Confirmations()
    found.feed(shown)
    return found


def every_destructive_page(site: Portal) -> dict[str, str]:
    """A maintainer's pages with every destructive action on them: the stop, restart and bans of
    a running server, a removal, a pack's deletion, a restore, an import's cancellation."""
    status(site, "online", ("Alex_1",))
    assert site.post("/join", family(), kind="self", name="Alice_1").status == 303
    request_id = str(site.states()[0]["id"])
    assert site.post("/join/decide", maintainer(), id=request_id, name="Alice_1", action="approve").status == 303
    (site.packs_dir / "old.mrpack").write_bytes(b"x")
    (site.packs_dir / "new.mrpack").write_bytes(b"x")
    (site.packs_dir / "CURRENT.txt").write_text("The server runs new.mrpack\n")
    (site.folder("backups") / "2026-12-13T100000Z-manual.tar.gz").write_bytes(b"\x1f\x8bw")
    assert site.import_upload(maintainer(), "w.zip", world_zip()).status == 303
    pages = ("/s/main/", "/s/main/join", "/s/main/packs", "/s/main/backups", "/s/main/import")
    return {target: page(site, target, maintainer()) for target in pages}


def test_every_destructive_action_waits_for_its_confirmation(site: Portal) -> None:
    pages = every_destructive_page(site)
    counts: dict[str, int] = {}
    for target, shown in pages.items():
        found = confirmations(shown)
        assert found.dangers and all(found.dangers), target
        for box in found.boxes:
            assert box == {"closed": True, "open": True, "explained": True, "button": True}, (target, box)
        counts[target] = len(found.boxes)
    # Restart, stop, a player's kick and ban, a typed name's ban; Remove; Delete; Restore; Cancel.
    assert counts == {"/s/main/": 5, "/s/main/join": 1, "/s/main/packs": 1, "/s/main/backups": 1, "/s/main/import": 1}
    join = pages["/s/main/join"]
    assert 'value="remove" class="danger">Remove Alice_1</button>' in join
    assert re.search(r'<button name="action" value="remove"(?![^>]*danger)', join) is None
    backups = pages["/s/main/backups"]
    assert "The world goes back to 2026-12-13 10:00 UTC." in untimed(backups)
    assert "it is backed up first and shows in this list" in backups


def test_the_safe_actions_need_no_confirmation(site: Portal) -> None:
    pages = every_destructive_page(site)
    server = pages["/s/main/"]
    for action in ("op", "pardon"):
        assert f'<button name="action" value="{action}" class="quiet small">' in server
    assert '<button class="go big"><svg class="px i-chest"' in pages["/s/main/backups"]
    assert re.search(r"value=\"kick\" class=\"danger\">Kick ", server)


def test_the_join_form_has_tiles_and_the_friends_note(site: Portal) -> None:
    shown = page(site, "/s/main/join", family())
    assert "<legend>Who is it for?</legend>" in shown and '<label class="tile">' in shown
    assert '<label for="join-note">Who is your friend?' in shown and 'id="join-note" name="note"' in shown
    assert shown.index('<div class="friend-note">') < shown.index('id="join-note"')


def test_the_current_modpack_is_highlighted_with_its_import_steps(site: Portal) -> None:
    (site.packs_dir / "a.mrpack").write_bytes(b"x")
    (site.packs_dir / "CURRENT.txt").write_text("The server runs a.mrpack\n")
    shown = page(site, "/s/main/packs", family())
    assert '<section class="card current" aria-labelledby="h-current">' in shown
    assert '<li class="is-current">' in shown and '<ol class="steps">' in shown
    assert '<a class="button go big" href="/s/main/packs/a.mrpack" download>' in shown


def every_page(site: Portal) -> dict[str, str]:
    pages = every_destructive_page(site)
    pages["/servers"] = page(site, "/servers", maintainer())
    pages["/s/main/ (family)"] = page(site, "/s/main/", family())
    pages["/s/main/join (family)"] = page(site, "/s/main/join", family())
    pages["/"] = page(site, "/", {})
    return pages


def test_every_page_keeps_the_rules(site: Portal) -> None:
    for target, shown in every_page(site).items():
        assert "style=" not in shown and "<style" not in shown, target
        # The one script is the portal's own file, never inline.
        assert shown.count("<script") == shown.count('<script src="/static/portal.js" defer></script>'), target
        assert shown.count("<h1") == 1, target
        assert shown.count('aria-current="page"') == (0 if target == "/" else 1), target
        assert '<a class="skip" href="#main">' in shown and '<main id="main"' in shown, target
        # Every visible input has its label (for its id); every icon is hidden from readers.
        ids = set(re.findall(r'<input type="(?:text|file)" id="([^"]+)"', shown))
        assert len(ids) == len(re.findall(r'<input type="(?:text|file)"', shown)), target
        assert all(f'<label for="{name}">' in shown for name in ids), target
        assert (
            shown.count("<svg")
            == shown.count('<svg class="')
            == len(re.findall(r'<svg [^>]*aria-hidden="true"', shown))
        )


@pytest.mark.parametrize(
    ("name", "initials"),
    [("Sunny_Builder", "SB"), ("KaiCraft", "KC"), ("Alex", "A"), ("alex_1", "A1"), ("", ""), ("bob", "B")],
)
def test_a_face_is_the_names_initials(name: str, initials: str) -> None:
    found, colour = ui.face(name)
    assert found == initials and re.fullmatch(r"f[0-7]", colour)
    assert ui.face(name) == (found, colour)


def test_the_face_colour_is_stable_across_processes() -> None:
    # crc32 of the name: the same in every process (hash() is salted per process).
    assert ui.face("Sunny_Builder")[1] == "f" + str(__import__("zlib").crc32(b"Sunny_Builder") % 8)


@pytest.mark.parametrize(
    ("online", "most", "fill"),
    [(0, 10, "x0"), (3, 10, "x3"), (10, 10, "x10"), (25, 10, "x10"), (1, 0, "x0"), (-1, 5, "x0")],
)
def test_the_player_bar_fills_in_tenths(online: int, most: int, fill: str) -> None:
    assert ui.xp_class(online, most) == fill


def test_the_state_helpers() -> None:
    assert [ui.scene_state(state) for state in ("online", "busy", "", "creating")] == [
        "online",
        "busy",
        "unknown",
        "unknown",
    ]
    assert [ui.start_key(state) for state in ("sleeping", "failed", "stopped", "")] == [
        "server_start_sleeping", "server_start_failed", "server_start", "server_start"
    ]  # fmt: skip
    assert [ui.server_state_icon(state) for state in ("online", "sleeping", "stopped", "")] == [
        "check",
        "bed",
        "stop",
        "clock",
    ]
    assert [ui.badge_icon(badge) for badge in ("approved", "pending", "denied", "removed")] == [
        "check",
        "clock",
        "cross",
        "cross",
    ]
    assert "start_asked" in ui.DONE and "taken" not in ui.DONE and ui.DONE <= ui.MESSAGES


def test_a_refusal_shows_a_cross_and_a_success_a_check(site: Portal) -> None:
    ok = page(site, "/s/main/join?m=requested", family())
    refused = page(site, "/s/main/join?m=taken", family())
    assert '<section class="card msg" role="status"><svg class="px i-check"' in ok
    # A refusal also in the warning's colours (portal.css .msg.refused), not the success's green.
    assert '<section class="card msg refused" role="status"><svg class="px i-cross"' in refused


def test_a_server_strip_names_the_server_and_the_role(site: Portal) -> None:
    shown: Any = page(site, "/s/creative/packs", family("milo"))
    assert '<div class="where"><svg class="block"' in shown
    assert '<span class="badge role"><svg class="px i-person"' in shown and "you manage it" in shown
    assert '<label for="switch-id">Server<select id="switch-id" name="id">' in shown


def test_a_server_s_many_pages_sit_behind_a_menu_on_a_phone(site: Portal) -> None:
    shown = page(site, "/s/main/backups", maintainer())
    # The checkbox before the links (the CSS shows them while it is ticked), its label naming the page.
    assert shown.index('<input type="checkbox" id="menu-open" class="menu-toggle" aria-controls="nav">') < shown.index(
        '<nav class="nav" id="nav"'
    )
    assert '<span>Menu<span class="menu-here">: Backups</span></span></label>' in shown
    # A page with few links shows them as they are.
    assert 'id="menu-open"' not in page(site, "/servers", maintainer())
