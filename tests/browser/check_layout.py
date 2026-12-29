"""The lists' layout in a real browser (README.md, Browser test): Chromium, headless, driven by
Playwright against the portal of serve.py, on the host's files of files.py. A list's buttons keep
to one right edge whatever each row's text, on a desktop's width and a phone's.

Runs in Playwright's image (compose.yml), on its Python: the standard library and Playwright."""

# pyright: basic, reportMissingImports=false
# Playwright is no package of the portal's tools (compose.yml installs it in the browser's image):
# its types are unknown to pyright and pylint here.
# pylint: disable=import-error,missing-function-docstring

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Page, sync_playwright

from browser.files import lay_out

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


class Layout(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0], "-v"])
