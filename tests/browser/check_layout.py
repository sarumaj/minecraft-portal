"""The lists' layout in a real browser (README.md, Browser test): Chromium, headless, driven by
Playwright against the portal of serve.py, on the host's files of files.py. A list's buttons keep
to one right edge whatever each row's text, on a desktop's width and a phone's; on a phone the top
bar keeps a server's pages behind a menu and scrolls away, and nothing is wider than the screen;
those who decide find the join page's decisions first; a busy server's long lists are folded;
every setting is on the options page, saved by one button in a card.

Runs in Playwright's image (compose.yml), on its Python: the standard library and Playwright."""

# pyright: basic, reportMissingImports=false
# Playwright is no package of the portal's tools (compose.yml installs it in the browser's image):
# its types are unknown to pyright and pylint here.
# pylint: disable=import-error,missing-function-docstring

from __future__ import annotations

import os
import re
import sys
import unittest
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Page, sync_playwright

from browser.files import busy, control_status, lay_out

PORTAL = os.environ.get("PORTAL", "http://portal:8080")
ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "/work")
# A desktop's window and a phone's.
SIZES = {"desktop": (1280, 900), "phone": (390, 844)}
# The mods list's rows (files.mods: three, with texts of different lengths), not the search's.
ROWS = '[aria-labelledby="h-mods"] ul.items.mods > li'


# Chromium, started once for the module's tests.
PLAYWRIGHT: Any = None
BROWSER: Browser | None = None


def setUpModule() -> None:  # pylint: disable=invalid-name  # unittest's name
    global PLAYWRIGHT, BROWSER  # pylint: disable=global-statement
    PLAYWRIGHT = sync_playwright().start()
    BROWSER = PLAYWRIGHT.chromium.launch()


def tearDownModule() -> None:  # pylint: disable=invalid-name  # unittest's name
    if BROWSER is not None:
        BROWSER.close()
    PLAYWRIGHT.stop()


class Browsing(unittest.TestCase):
    """Each test on the folders laid out anew, in a context of its own per window size."""

    def setUp(self) -> None:
        lay_out(ROOT)

    def open(self, person: str, path: str, size: tuple[int, int]) -> Page:
        """The page signed in as the person (the cookie "as", serve.py) in a window of the size."""
        assert BROWSER is not None
        context = BROWSER.new_context(viewport={"width": size[0], "height": size[1]})
        self.addCleanup(context.close)
        context.add_cookies([{"name": "as", "value": person, "url": PORTAL}])
        # The mods page's search results, which portal.js asks after the page, would ask Modrinth.
        context.route("**/*results=1*", lambda route: route.abort())
        page = context.new_page()
        page.goto(PORTAL + path)
        return page


class Layout(Browsing):
    """The lists' rows."""

    def test_the_mods_list_s_buttons_share_one_right_edge(self) -> None:
        for name, size in SIZES.items():
            with self.subTest(name):
                page = self.open("oscar", "/s/main/mods", size)
                rows = page.locator(ROWS)
                self.assertEqual(rows.count(), 3)
                boxes = [rows.nth(index).bounding_box() for index in range(3)]
                actions = [rows.nth(index).locator("> .actions").bounding_box() for index in range(3)]
                versions = [rows.nth(index).locator("> .actions > a.button").bounding_box() for index in range(3)]
                for row, box, button in zip(boxes, actions, versions):
                    assert row and box and button
                    # The actions end at the row's right edge, the versions button at one place.
                    self.assertAlmostEqual(box["x"] + box["width"], row["x"] + row["width"], delta=1)
                    first = versions[0]
                    assert first
                    self.assertAlmostEqual(button["x"], first["x"], delta=1)
                    self.assertAlmostEqual(button["width"], first["width"], delta=1)
                # The button is still reached by the keyboard.
                button = rows.first.locator("> .actions > a.button")
                button.focus()
                self.assertTrue(button.evaluate("(element) => element === document.activeElement"))

    def test_a_confirmation_opened_in_a_row_keeps_the_row_s_buttons_together(self) -> None:
        for name, size in SIZES.items():
            with self.subTest(name):
                page = self.open("oscar", "/s/main/mods", size)
                row = page.locator(ROWS).first
                versions = row.locator("> .actions > a.button")
                summary = row.locator("details.confirm > summary")
                summary.click()
                body = row.locator(".confirm-body")
                self.assertTrue(body.is_visible())
                edge, box, button, opened = (
                    row.bounding_box(),
                    summary.bounding_box(),
                    versions.bounding_box(),
                    body.bounding_box(),
                )
                assert edge and box and button and opened
                # "Versions" and "Keep it" on one line at the row's right edge, the question below.
                self.assertAlmostEqual(box["y"], button["y"], delta=1)
                self.assertLess(button["x"], box["x"])
                self.assertAlmostEqual(box["x"] + box["width"], edge["x"] + edge["width"], delta=1)
                self.assertGreaterEqual(opened["y"], box["y"] + box["height"])
                # Closed again by the keyboard.
                summary.focus()
                page.keyboard.press("Enter")
                self.assertFalse(body.is_visible())


class PhoneChrome(Browsing):
    """The top bar and the server strip on a phone and on a desktop."""

    def test_the_phone_s_top_bar_keeps_the_pages_behind_a_menu_and_scrolls_away(self) -> None:
        page = self.open("oscar", "/s/main", SIZES["phone"])
        nav, button = page.locator("nav.nav"), page.locator("label.menu-button")
        self.assertTrue(button.is_visible())
        self.assertIn("Server", button.inner_text())
        self.assertFalse(nav.is_visible())
        top = page.locator("header.topbar").bounding_box()
        assert top
        self.assertLess(top["height"], 0.2 * SIZES["phone"][1])
        # Opened by a tap and by the keyboard (the checkbox behind the button), closed again.
        button.click()
        self.assertTrue(nav.get_by_role("link", name="Mods").is_visible())
        button.click()
        self.assertFalse(nav.is_visible())
        page.locator("#menu-open").focus()
        page.keyboard.press("Space")
        self.assertTrue(nav.is_visible())
        # Not sticky: scrolled with the page.
        page.evaluate("window.scrollTo(0, 600)")
        page.wait_for_function("window.scrollY >= 600")
        top = page.locator("header.topbar").bounding_box()
        assert top
        self.assertLess(top["y"] + top["height"], 0)

    def test_a_desktop_shows_the_pages_without_a_menu(self) -> None:
        page = self.open("oscar", "/s/main", SIZES["desktop"])
        self.assertFalse(page.locator("label.menu-button").is_visible())
        self.assertTrue(page.locator("nav.nav").get_by_role("link", name="Mods").is_visible())

    def test_nothing_is_wider_than_a_phone_s_screen(self) -> None:
        control_status(ROOT, pending=True)
        for path in ("/s/main", "/s/creative", "/s/main/options"):
            with self.subTest(path):
                page = self.open("oscar", path, SIZES["phone"])
                width = page.evaluate("document.documentElement.clientWidth")
                self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                go = page.locator("form.switch button").bounding_box()
                assert go
                self.assertLessEqual(go["x"] + go["width"], width)
        # The long badge wraps inside the settings card instead of running off the screen.
        page = self.open("oscar", "/s/main", SIZES["phone"])
        card = page.locator("section[aria-labelledby=h-settings]")
        badge = card.locator(".badge.pending")
        box, edge = badge.bounding_box(), card.bounding_box()
        assert box and edge
        self.assertLessEqual(box["x"] + box["width"], edge["x"] + edge["width"])


class JoinPage(Browsing):
    """The join page of those who decide: what waits for them first."""

    def test_the_decisions_come_before_one_s_own_form_and_the_whitelist(self) -> None:
        asking = self.open("alice", "/s/main/join", SIZES["phone"])
        # The portal's pages send no referrer, so over the harness's http (no Sec-Fetch-Site there)
        # a form's Origin is "null"; the header Chromium sends over https stands in.
        asking.context.set_extra_http_headers({"Sec-Fetch-Site": "same-origin"})
        asking.locator("#join-name").fill("Steve_22")
        asking.locator("form[action='/join'] button.go").click()
        asking.wait_for_load_state()
        self.assertIn("m=requested", asking.url, asking.content()[:3000])
        for name, size in SIZES.items():
            with self.subTest(name):
                page = self.open("oscar", "/s/main/join", size)
                waiting = page.get_by_role("heading", name="Waiting for a decision").bounding_box()
                direct = page.locator("#h-direct").bounding_box()
                assert waiting and direct
                self.assertLess(waiting["y"], direct["y"])
                self.assertTrue(page.get_by_role("button", name="Approve").is_visible())
                # Their own request form folded away, opened on asking.
                self.assertFalse(page.locator("#join-name").is_visible())
                page.get_by_text("Ask for a name to be let in").click()
                self.assertTrue(page.locator("#join-name").is_visible())


class ServerPage(Browsing):
    """A busy server's page: its long lists folded with their counts."""

    def test_long_lists_are_folded_and_open_on_asking(self) -> None:
        busy(ROOT)
        for name, size in SIZES.items():
            with self.subTest(name):
                page = self.open("oscar", "/s/main", size)
                # Ten faces, then how many more.
                self.assertEqual(page.locator("ul.faces > li").count(), 10)
                self.assertIn("and 5 more", page.locator("ul.faces + p.hint").inner_text())
                # The bans folded with their count; opened by a tap.
                bans = page.locator("details.fold > summary").filter(has_text=re.compile(r"^Banned\s+12$"))
                self.assertEqual(bans.count(), 1)
                self.assertFalse(page.get_by_text("Griefer_3", exact=True).is_visible())
                bans.click()
                self.assertTrue(page.get_by_text("Griefer_3", exact=True).is_visible())
                # Five recent requests, the 15 earlier ones folded.
                recent = page.locator("section[aria-labelledby=h-recent]")
                self.assertEqual(recent.locator("> ul.items > li").count(), 5)
                self.assertFalse(recent.locator("details.fold li").first.is_visible())
                self.assertIn("15 earlier", recent.locator("details.fold > summary").inner_text())


class Options(Browsing):
    """Every setting on the options page, saved by one button inside the last card."""

    def test_every_setting_is_on_the_options_page_with_one_save_in_a_card(self) -> None:
        for name, size in SIZES.items():
            with self.subTest(name):
                page = self.open("oscar", "/s/main/options", size)
                self.assertTrue(page.locator("#set-difficulty").is_visible())
                saves = page.get_by_role("button", name="Save the settings")
                self.assertEqual(saves.count(), 1)
                # Inside a card, not between two.
                self.assertTrue(saves.evaluate("(button) => button.closest('section.card') !== null"))
                server = self.open("oscar", "/s/main", size)
                self.assertEqual(server.locator("#set-difficulty").count(), 0)
                server.get_by_role("link", name="Change them on Options").click()
                server.wait_for_url("**/s/main/options")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0], "-v"])
