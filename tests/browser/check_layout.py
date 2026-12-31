"""The lists' layout in a real browser (README.md, Browser test): Chromium, headless, driven by
Playwright against the portal of serve.py, on the host's files of files.py. A list's buttons keep
to one right edge whatever each row's text, on a desktop's width and a phone's; on a phone the top
bar keeps a server's pages behind a menu and scrolls away, and nothing is wider than the screen;
those who decide find the join page's decisions first; a busy server's long lists are folded;
every setting is on the options page, saved by one button in a card; a long list shows a page at a
time with its pager under it and a filter above, turned without the portal asked again, the page
kept through a reload and a form sent from the list, and another page asked for without script;
the tier is offered where the host says it takes one; the review's small fixes (a computer's nav
on its own row, one width for every server tab, the console's prompt, a phone's big button) hold; the
times are shown in the browser's zone; a mod's page marks what comes with the modpack and warns of
an incompatible one; a form's refusal looks apart from a success, and an upload not finished
shows in its upload card.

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

from browser.files import busy, control_status, lay_out, many, modpack, resource_pack, servers_status

PORTAL = os.environ.get("PORTAL", "http://portal:8080")
ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "/work")
# A desktop's window and a phone's.
SIZES = {"desktop": (1280, 900), "phone": (390, 844)}
# The mods list's rows (files.mods: three, with texts of different lengths), not the search's.
ROWS = '[aria-labelledby="h-mods"] ul.items.mods > li'
# A server page's main and server strip (left edge, width each) and the page's scroll width.
MEASURE = """() => {
    const main = document.querySelector('main#main').getBoundingClientRect();
    const strip = document.querySelector('main#main > .where').getBoundingClientRect();
    return [Math.round(main.left), Math.round(main.width), Math.round(strip.left), Math.round(strip.width),
            document.documentElement.scrollWidth];
}"""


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


class ResourcePack(Browsing):
    """The resource pack page and a pack's versions: the rows' buttons at the right edge."""

    def setUp(self) -> None:
        super().setUp()
        resource_pack(ROOT)

    def assert_right_edges(self, page: Page, rows: str, count: int) -> None:
        found = page.locator(rows)
        self.assertEqual(found.count(), count)
        for index in range(count):
            row, actions = found.nth(index).bounding_box(), found.nth(index).locator("> .actions").bounding_box()
            assert row and actions
            self.assertAlmostEqual(actions["x"] + actions["width"], row["x"] + row["width"], delta=1)
        # Nothing wider than the window.
        self.assertFalse(page.evaluate("document.documentElement.scrollWidth > window.innerWidth"))

    def test_the_versions_buttons_and_badges_share_one_right_edge(self) -> None:
        for name, size in SIZES.items():
            with self.subTest(name):
                page = self.open("oscar", "/s/main/resourcepack/Rpack001", size)
                self.assert_right_edges(page, "ul.items.mods > li", 3)
                self.assertIn("too large", page.locator("ul.items.mods > li").nth(1).inner_text().lower())

    def test_the_chosen_pack_s_buttons_are_at_the_right_edge(self) -> None:
        for name, size in SIZES.items():
            with self.subTest(name):
                page = self.open("oscar", "/s/main/resourcepack", size)
                self.assert_right_edges(page, '[aria-labelledby="h-resource-pack"] ul.items.mods > li', 1)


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
        # Its grass edge (::after, absolute) keeps to the bar's bottom, not the window's.
        edge = page.evaluate(
            "(() => { const bar = document.querySelector('header.topbar');"
            " return [getComputedStyle(bar).position, getComputedStyle(bar, '::after').top,"
            " bar.getBoundingClientRect().height]; })()"
        )
        self.assertNotEqual(edge[0], "static")
        self.assertAlmostEqual(float(edge[1].removesuffix("px")), edge[2], delta=4)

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


class Pages(Browsing):
    """Long lists: a page at a time, the pager under the list, the filter above it."""

    def visible(self, page: Page) -> list[str]:
        return page.locator("#list-backups > li:not(.group-head):visible > span.what > strong").all_inner_texts()

    def test_a_long_list_turns_its_pages_and_filters(self) -> None:
        many(ROOT)
        for name, size in SIZES.items():
            with self.subTest(name):
                page = self.open("oscar", "/s/main/backups", size)
                self.assertEqual(len(self.visible(page)), 25)
                pager = page.locator("nav.pager[data-pager=list-backups]")
                listed = page.locator("#list-backups").bounding_box()
                box = pager.bounding_box()
                assert listed and box
                # Under the list, whole on the screen; Previous disabled on the first page.
                self.assertGreaterEqual(box["y"], listed["y"] + listed["height"] - 1)
                self.assertLessEqual(box["x"] + box["width"], size[0])
                self.assertEqual(pager.locator(".pager-prev").get_attribute("aria-disabled"), "true")
                first = self.visible(page)[0]
                pager.get_by_role("link", name="Next").click()
                self.assertIn("backups-page=2", page.url)
                self.assertEqual(pager.locator("[aria-current=page]").inner_text(), "2")
                self.assertNotIn(first, self.visible(page))
                self.assertEqual(len(self.visible(page)), 25)
                self.assertEqual(page.evaluate("document.activeElement.id"), "list-backups")
                # Day heads: the 13th's rows run onto this page, so its head shows here too.
                self.assertTrue(page.locator("#list-backups > li.group-head:visible").first.is_visible())
                # A filter starts from the first page and says how many match.
                page.locator("#filter-backups").fill("2026-12-12")
                self.assertEqual(len(self.visible(page)), 20)
                self.assertNotIn("backups-page", page.url)
                self.assertIn("20 of 60 match", page.locator(".filter-count").inner_text())
                self.assertFalse(pager.is_visible())
                page.locator("#filter-backups").fill("nothing like it")
                self.assertTrue(page.get_by_text("Nothing matches the filter.").is_visible())

    def test_the_page_is_kept_through_a_reload_and_a_form_sent_from_the_list(self) -> None:
        many(ROOT)
        page = self.open("oscar", "/s/main", SIZES["desktop"])
        page.locator("details.fold > summary").filter(has_text=re.compile(r"^Banned\s+30$")).click()
        page.locator("nav.pager[data-pager=list-bans]").get_by_role("link", name="Page 2", exact=True).click()
        self.assertTrue(page.get_by_text("Griefer_27", exact=True).is_visible())
        page.reload()
        self.assertIn("bans-page=2", page.url)
        # A form sent from the list (its answer: the page again, without the page's number).
        page.evaluate(
            "document.querySelector('#list-bans form').dispatchEvent(new Event('submit', {cancelable: true}))"
        )
        page.goto(PORTAL + "/s/main?m=done")
        page.locator("details.fold > summary").filter(has_text=re.compile(r"^Banned\s+30$")).click()
        self.assertTrue(page.get_by_text("Griefer_27", exact=True).is_visible())
        self.assertFalse(page.get_by_text("Griefer_02", exact=True).is_visible())

    def test_without_script_the_pager_s_links_ask_for_the_page(self) -> None:
        many(ROOT)
        assert BROWSER is not None
        context = BROWSER.new_context(java_script_enabled=False)
        self.addCleanup(context.close)
        context.add_cookies([{"name": "as", "value": "oscar", "url": PORTAL}])
        page = context.new_page()
        page.goto(PORTAL + "/s/main/backups")
        self.assertFalse(page.locator(".list-filter").is_visible())
        page.locator("nav.pager").get_by_role("link", name="Page 3").click()
        self.assertIn("backups-page=3", page.url)
        self.assertEqual(len(self.visible(page)), 10)


class Confirmations(Browsing):
    """One confirmation pattern: Kick asks first, in the player's row, with a red button."""

    def test_kick_opens_a_confirmation_in_the_row(self) -> None:
        busy(ROOT)
        for name, size in SIZES.items():
            with self.subTest(name):
                page = self.open("oscar", "/s/main", size)
                page.locator("details.fold > summary").filter(has_text=re.compile(r"^Online now")).click()
                row = page.locator("li").filter(has=page.get_by_text("Player_03", exact=True)).last
                kick = row.locator("details.confirm > summary").filter(has_text="Kick")
                self.assertEqual(kick.inner_text().strip(), "Kick…")
                kick.click()
                button = row.get_by_role("button", name="Kick Player_03")
                self.assertTrue(button.is_visible())
                self.assertIn("danger", button.get_attribute("class") or "")
                box = button.bounding_box()
                assert box
                self.assertLessEqual(box["x"] + box["width"], size[0])
                self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), size[0])


class Tier(Browsing):
    """The tier control where the host says it takes a tier request (servers-status tier_change)."""

    def test_the_tier_is_offered_as_the_host_says(self) -> None:
        cases = (
            ({"kind": "role", "tier_change": True}, True),
            ({"kind": "role", "tier_change": False}, False),
            ({"kind": "role"}, False),
            ({"kind": "panel"}, True),
        )
        for fields, offered in cases:
            with self.subTest(str(fields)):
                servers_status(ROOT, main=fields)
                page = self.open("oscar", "/s/main/access", SIZES["phone"])
                self.assertEqual(page.locator("#set-tier").is_visible(), offered)
                self.assertEqual(page.get_by_role("button", name="Change the memory").count(), int(offered))


class Polish(Browsing):
    """The review's small fixes that show in the layout."""

    def test_a_server_s_pages_keep_their_own_row_below_the_person_on_a_computer(self) -> None:
        page = self.open("oscar", "/s/main", SIZES["desktop"])
        nav, user = page.locator("nav.nav").bounding_box(), page.locator("header .user").bounding_box()
        assert nav and user
        # The person (and what is under way beside them) on the first row, the pages below.
        self.assertGreaterEqual(nav["y"], user["y"] + user["height"] - 1)

    def test_every_tab_of_a_server_has_the_same_width(self) -> None:
        # Every tab of the server, whatever it shows (long rows, a form, a log): one content width
        # (portal.css --content-max), the server strip as wide, at one left edge.
        tabs = ("", "options", "resourcepack", "packs", "join", "import", "mods", "files", "log", "backups", "access")
        for size in (SIZES["desktop"], (800, 900), SIZES["phone"]):
            page = self.open("oscar", "/s/main/", size)
            boxes = {}
            for tab in tabs:
                page.goto(PORTAL + "/s/main/" + tab)
                boxes[tab] = tuple(page.evaluate(MEASURE))
            self.assertEqual(len(set(boxes.values())), 1, (size, boxes))
            # Never wider than the window (a phone too).
            self.assertLessEqual(boxes[""][4], size[0], size)

    def test_a_form_s_fields_keep_a_readable_width_and_the_console_its_row(self) -> None:
        # Fields at most --field-max (40rem) in the wide column; the console's field takes its row.
        page = self.open("oscar", "/new", SIZES["desktop"])
        name = page.locator("#new-name").bounding_box()
        assert name
        self.assertLessEqual(name["width"], 40 * 16 + 1)
        page = self.open("oscar", "/s/main/log", SIZES["desktop"])
        field = page.locator("#console-command").bounding_box()
        assert field
        self.assertGreater(field["width"], 40 * 16)

    def test_the_console_s_prompt_lines_up_with_its_field(self) -> None:
        page = self.open("oscar", "/s/main/log", SIZES["desktop"])
        prompt = page.locator(".console-line .prompt").bounding_box()
        field = page.locator("#console-command").bounding_box()
        assert prompt and field
        self.assertAlmostEqual(prompt["y"], field["y"], delta=1)
        self.assertAlmostEqual(prompt["height"], field["height"], delta=1)

    def test_a_phone_s_big_button_keeps_its_label_on_one_line(self) -> None:
        page = self.open("oscar", "/s/main/backups", SIZES["phone"])
        label = page.locator('button.big[name="download"]').bounding_box()
        assert label
        # One line of text: the button no higher than its minimum (3.75rem).
        self.assertLessEqual(label["height"], 3.75 * 16 + 1)


class LocalTimes(Browsing):
    """The times in the browser's zone; UTC without the script."""

    def first_time(self, zone: str, script: bool = True) -> tuple[str, str]:
        assert BROWSER is not None
        context = BROWSER.new_context(timezone_id=zone, java_script_enabled=script)
        self.addCleanup(context.close)
        context.add_cookies([{"name": "as", "value": "oscar", "url": PORTAL}])
        page = context.new_page()
        page.goto(PORTAL + "/s/main/backups")
        shown = page.locator("#list-backups > li:not(.group-head) time").first
        return shown.inner_text(), shown.get_attribute("title") or ""

    def test_a_time_is_shown_in_the_browser_s_zone(self) -> None:
        many(ROOT)
        # The newest backup: 2026-12-14 23:00 UTC, the next day in Berlin (UTC+1 in winter).
        self.assertEqual(self.first_time("Europe/Berlin"), ("2026-12-15 00:00", "2026-12-14 23:00 UTC"))
        self.assertEqual(self.first_time("America/New_York"), ("2026-12-14 18:00", "2026-12-14 23:00 UTC"))
        self.assertEqual(self.first_time("Europe/Berlin", script=False), ("2026-12-14 23:00 UTC", ""))


class ModInModpack(Browsing):
    """A mod's page names what comes with the server's modpack and warns of an incompatible one."""

    def test_an_incompatible_mod_of_the_modpack_is_marked_and_warned(self) -> None:
        folder = modpack(ROOT)
        self.addCleanup(lambda: [(folder / name).unlink(missing_ok=True) for name in ("ours.mrpack", "CURRENT.txt")])
        for name, size in SIZES.items():
            with self.subTest(name):
                page = self.open("oscar", "/s/main/mods/Pack0001", size)
                row = page.locator("section[aria-labelledby=h-needs] ul.items > li").filter(has_text="Pack Library")
                self.assertTrue(row.locator(".badge.bad").filter(has_text="in the modpack").is_visible())
                warning = page.locator("p.callout").filter(has_text="comes with the server's modpack")
                self.assertTrue(warning.is_visible())


class States(Browsing):
    """States few pages reach: a form's refusal and an upload not finished."""

    def test_a_refusal_s_card_is_coloured_apart_from_a_success_s(self) -> None:
        colours = []
        for path in ("/s/main/access?m=confirm_mismatch", "/servers?m=create_asked"):
            page = self.open("oscar", path, SIZES["phone"])
            card = page.locator("section.card.msg").first
            colours.append(card.evaluate("element => getComputedStyle(element).backgroundColor"))
        self.assertNotEqual(colours[0], colours[1])

    def test_an_unfinished_upload_shows_in_its_upload_card(self) -> None:
        partial = ROOT / "packs" / "main" / f".resume-{'ab' * 16}-1000.mrpack"
        partial.write_bytes(b"\0" * 720)
        self.addCleanup(partial.unlink, missing_ok=True)
        for name, size in SIZES.items():
            with self.subTest(name):
                page = self.open("oscar", "/s/main/packs", size)
                shown = page.locator("section[aria-labelledby=h-upload] .unfinished-uploads progress")
                self.assertTrue(shown.is_visible())
                self.assertEqual(shown.get_attribute("value"), "72")
                self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), size[0])


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0], "-v"])
