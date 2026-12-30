"""The live updates in a real browser (README.md, Browser test): Chromium, headless, driven by
Playwright against the portal of serve.py (view and the live mode at one address), the host's
files changed on disk (files.py) while a page is open. What changes shows within LIVE_MS, in
place (a server's new state: by the page loading itself again, as portal.js does for it); with the
live mode down, the polling still brings it; a stream that ends is opened again with Last-Event-ID
and misses no line; one person's stream carries nothing of another's server.

Runs in Playwright's image (compose.yml), on its Python: the standard library and Playwright."""

# pyright: basic, reportMissingImports=false
# Playwright is no package of the portal's tools (compose.yml installs it in the browser's image):
# its types are unknown to pyright and pylint here.
# pylint: disable=import-error,missing-function-docstring

from __future__ import annotations

import json
import os
import sys
import time
import unittest
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright

from browser.files import append_log, control_status, lay_out, stamp, usage, write

PORTAL = os.environ.get("PORTAL", "http://portal:8080")
ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "/work")
# How soon a change on disk shows on the page while the stream is open.
LIVE_MS = 2000
# How soon it shows by polling alone: the log's part asks every 5 s.
POLLED_MS = 9000
# The log page's lines.
LOG = '[data-topic="log"] [data-follow]'

# Every stream the page opens (window.sources) and every event it gets (and its open and errors),
# as window.recorded: [{source, type, data, id, state}], the page's own listeners left as they are.
RECORD = """
(() => {
  const Original = window.EventSource;
  const recorded = (window.recorded = []);
  const sources = (window.sources = []);
  window.EventSource = class extends Original {
    constructor(url, options) {
      super(url, options);
      const source = sources.push(this) - 1;
      this.addEventListener("open", () => recorded.push({ source, type: "open" }));
      this.addEventListener("error", () => recorded.push({ source, type: "error", state: this.readyState }));
      ["hello", "progress", "usage", "console", "log", "end"].forEach((type) =>
        this.addEventListener(type, (event) => recorded.push({ source, type, data: event.data, id: event.lastEventId }))
      );
    }
  };
})();
"""

# The tab hidden (false) or shown again (true), as the browser says it: document.hidden and
# its visibilitychange event (a headless page is never hidden by itself).
SHOWN = """
(shown) => {
  Object.defineProperty(document, "hidden", { configurable: true, get: () => !shown });
  Object.defineProperty(document, "visibilityState", { configurable: true, get: () => (shown ? "visible" : "hidden") });
  document.dispatchEvent(new Event("visibilitychange"));
}
"""


class Live(unittest.TestCase):  # pylint: disable=too-many-public-methods  # a test each
    """Each test on the folders laid out anew (both servers online), in a context of its own."""

    playwright: Any
    browser: Browser

    @classmethod
    def setUpClass(cls) -> None:
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.browser.close()
        cls.playwright.stop()

    def setUp(self) -> None:
        lay_out(ROOT)
        self.contexts: list[BrowserContext] = []
        # Each page's asks for /live: their address and Last-Event-ID ("" without).
        self.asked: dict[Page, list[tuple[str, str]]] = {}

    def tearDown(self) -> None:
        for context in self.contexts:
            context.close()

    def open(self, person: str, path: str, live: str = "") -> Page:
        """The page signed in as the person (the cookie "as", serve.py), its streams recorded,
        once the page's stream said hello (unless live is "down")."""
        context = self.browser.new_context()
        self.contexts.append(context)
        cookies = [{"name": "as", "value": person, "url": PORTAL}]
        if live:
            cookies.append({"name": "live", "value": live, "url": PORTAL})
        context.add_cookies(cookies)
        context.add_init_script(RECORD)
        page = context.new_page()
        asked = self.asked[page] = []
        page.on(
            "request",
            lambda found: found.url.startswith(f"{PORTAL}/live?")
            and asked.append((found.url, found.header_value("last-event-id") or "")),
        )
        page.goto(PORTAL + path)
        if live != "down":
            self.got(page, "hello", 30000)
        # Gone with a reload.
        page.evaluate("() => (window.kept = true)")
        return page

    def events(self, page: Page, kind: str) -> list[dict[str, Any]]:
        return page.evaluate("(kind) => window.recorded.filter((event) => event.type === kind)", kind)

    def assert_kept(self, page: Page) -> None:
        self.assertTrue(page.evaluate("() => window.kept === true"), "the page was loaded again")

    def log_lines(self, page: Page) -> list[str]:
        return page.locator(f"{LOG} li").all_inner_texts()

    @staticmethod
    def shows(page: Page, part: str, text: str, timeout: float = LIVE_MS) -> None:
        """Waits until the page's part (a selector) holds the text, at most timeout ms."""
        page.wait_for_function(
            "([part, text]) => (document.querySelector(part)?.textContent || '').includes(text)",
            arg=[part, text],
            timeout=timeout,
        )

    @staticmethod
    def got(page: Page, kind: str, timeout: float = LIVE_MS) -> None:
        """Waits until the page's stream had an event of the kind, at most timeout ms."""
        page.wait_for_function(
            "(kind) => window.recorded.some((event) => event.type === kind)", arg=kind, timeout=timeout
        )

    def test_a_usage_sample_shows_at_once_in_place(self) -> None:
        page = self.open("oscar", "/s/creative/")
        usage(ROOT, "creative", 73.0)
        self.shows(page, '[data-topic="usage"]', "73 %")
        self.assert_kept(page)
        self.assertTrue(self.events(page, "usage"))

    def test_a_start_s_progress_moves_its_bar_in_place(self) -> None:
        progress = {"stage": "start", "percent": 10}
        status_file = ROOT / "control-status" / "status.json"
        control_status(ROOT, {"creative": "starting"})
        self.set_progress(status_file, progress)
        page = self.open("oscar", "/s/creative/")
        shown = page.locator('[data-op="server-creative"] progress')
        self.assertEqual(shown.get_attribute("value"), "10")
        self.set_progress(status_file, progress | {"percent": 60})
        page.wait_for_function(
            "() => document.querySelector('[data-op=\"server-creative\"] progress').value === 60", timeout=LIVE_MS
        )
        self.assert_kept(page)
        self.assertTrue(self.events(page, "progress"))

    @staticmethod
    def set_progress(status_file: Path, progress: dict[str, Any]) -> None:
        content = json.loads(status_file.read_text())
        content["servers"]["creative"]["server"]["progress"] = progress
        write(status_file, content)

    def test_a_server_stopped_elsewhere_shows_at_once(self) -> None:
        page = self.open("oscar", "/s/creative/")
        began = time.monotonic()
        # The page watches the state: it loads itself again to show the outcome (portal.js, Progress).
        with page.expect_navigation(timeout=LIVE_MS):
            control_status(ROOT, {"creative": "stopped"})
        self.assertLess(time.monotonic() - began, LIVE_MS / 1000)
        self.assertIn("=active/stopped", page.locator("#main").get_attribute("data-watch") or "")

    def test_new_log_lines_are_appended_at_once(self) -> None:
        page = self.open("oscar", "/s/creative/log")
        self.assertEqual(self.log_lines(page), ["[10:00:00] [Server thread/INFO]: creative started"])
        append_log(ROOT, "creative", "[10:00:01] [Server thread/INFO]: Alex joined", "[10:00:02] ERROR: boom")
        self.shows(page, LOG, "ERROR: boom")
        self.assertEqual(
            self.log_lines(page)[1:], ["[10:00:01] [Server thread/INFO]: Alex joined", "[10:00:02] ERROR: boom"]
        )
        last = page.locator(f"{LOG} li").last
        self.assertEqual((last.get_attribute("class"), last.get_attribute("data-n")), ("error", "3"))
        self.assert_kept(page)

    def test_more_lines_than_the_page_keeps_load_the_log_anew(self) -> None:
        page = self.open("oscar", "/s/creative/log")
        append_log(ROOT, "creative", *(f"line {number}" for number in range(1, 602)))
        # A reset: the log's part asked again, the stream opened again from where it ends.
        self.shows(page, f"{LOG} li:last-child", "line 601")
        self.assertTrue(json.loads(self.events(page, "log")[-1]["data"])["reset"])
        self.assertEqual(page.evaluate("() => window.sources.length"), 2)
        lines = self.log_lines(page)
        self.assertLessEqual(len(lines), 500)
        self.assertEqual(lines[-2:], ["line 600", "line 601"])
        append_log(ROOT, "creative", "after the reset")
        self.shows(page, LOG, "after the reset", LIVE_MS)
        self.assertEqual(self.log_lines(page)[-2:], ["line 601", "after the reset"])
        self.assert_kept(page)

    def test_a_console_answer_shows_at_once(self) -> None:
        page = self.open("oscar", "/s/creative/log")
        answer = {
            "action": "command",
            "by": "oscar",
            "created": stamp(),
            "state": "done",
            "message": "done",
            "command": "list",
            "output": ["There are 0 of a max of 20 players online"],
        }
        control_status(ROOT, requests={time.strftime("%Y%m%dT%H%M%SZ-0123abcd", time.gmtime()): answer})
        self.shows(page, '[data-topic="console"]', "There are 0 of a max of 20 players online")
        self.assertTrue(self.events(page, "console"))
        self.assert_kept(page)

    def test_the_log_and_the_console_keep_their_height_as_lines_and_answers_come(self) -> None:
        page = self.open("oscar", "/s/creative/log")

        def answers(count: int) -> dict[str, dict[str, Any]]:
            """count answered commands, the newest first (ids by the second they were made)."""
            start = time.time() - 600
            return {
                time.strftime(f"%Y%m%dT%H%M%SZ-{n:08x}", time.gmtime(start + n)): {
                    "action": "command",
                    "by": "oscar",
                    "created": stamp(start + n),
                    "state": "done",
                    "message": "done",
                    "command": "list",
                    "output": [f"answer {n}", "There are 0 of a max of 20 players online"],
                }
                for n in range(count)
            }

        control_status(ROOT, requests=answers(1))
        self.shows(page, '[data-topic="console"]', "answer 0")
        height = page.evaluate("() => document.documentElement.scrollHeight")
        control_status(ROOT, requests=answers(12))
        append_log(ROOT, "creative", *(f"[10:00:{n:02}] [Server thread/INFO]: line {n}" for n in range(80)))
        self.shows(page, '[data-topic="console"]', "answer 11")
        self.shows(page, LOG, "line 79")
        # Nothing below them moved: the page is as high as before; the log still at its end.
        self.assertAlmostEqual(page.evaluate("() => document.documentElement.scrollHeight"), height, delta=2)
        self.assertTrue(
            page.locator(LOG).evaluate("(list) => list.scrollHeight - list.scrollTop - list.clientHeight < 2")
        )
        self.assert_kept(page)

    def test_a_reset_while_scrolled_up_is_put_in_place_back_at_the_end(self) -> None:
        page = self.open("oscar", "/s/creative/log")
        append_log(ROOT, "creative", *(f"early {number}" for number in range(1, 101)))
        self.shows(page, f"{LOG} li:last-child", "early 100")
        page.locator(LOG).evaluate("(list) => (list.scrollTop = 0)")
        append_log(ROOT, "creative", *(f"line {number}" for number in range(1, 602)))
        self.got(page, "log")
        page.wait_for_function(
            "() => window.recorded.some((event) => event.type === 'log' && JSON.parse(event.data).reset)"
        )
        # Scrolled up: the lines stay where the reader is.
        page.wait_for_timeout(500)
        self.assertEqual(self.log_lines(page)[-1], "early 100")
        append_log(ROOT, "creative", "while scrolled up")
        page.wait_for_timeout(500)
        # Back at the end: the log as it is now, nothing left out.
        page.locator(LOG).evaluate("(list) => (list.scrollTop = list.scrollHeight)")
        self.shows(page, f"{LOG} li:last-child", "while scrolled up")
        self.assertEqual(self.log_lines(page)[-2:], ["line 601", "while scrolled up"])
        append_log(ROOT, "creative", "after")
        self.shows(page, f"{LOG} li:last-child", "after")
        self.assert_kept(page)

    def test_a_stream_lost_for_good_leaves_the_polling_at_its_pace(self) -> None:
        page = self.open("oscar", "/s/creative/log", live="short")
        # The live mode goes down: the stream ends, its reconnect is refused.
        page.context.add_cookies([{"name": "live", "value": "down", "url": PORTAL}])
        page.wait_for_function(
            "() => window.recorded.some((event) => event.type === 'error' && event.state === 2)", timeout=20000
        )
        append_log(ROOT, "creative", "polled after the stream")
        self.shows(page, LOG, "polled after the stream", POLLED_MS)
        self.assert_kept(page)

    def test_without_the_live_mode_polling_still_updates(self) -> None:
        page = self.open("oscar", "/s/creative/log", live="down")
        page.wait_for_function("() => window.recorded.some((event) => event.type === 'error' && event.state === 2)")
        append_log(ROOT, "creative", "[10:00:03] [Server thread/INFO]: polled")
        self.shows(page, LOG, "polled", POLLED_MS)
        self.assert_kept(page)
        self.assertFalse(self.events(page, "hello"))

    def test_an_ended_stream_goes_on_from_its_last_event(self) -> None:
        # Streams of serve.LIVE_SHORT seconds: each ends, and the browser opens it again.
        page = self.open("oscar", "/s/creative/log", live="short")
        append_log(ROOT, "creative", "one")
        self.got(page, "log")
        position = self.events(page, "log")[-1]["id"]
        self.got(page, "end", 15000)
        # While no stream is open: the next one must bring it.
        append_log(ROOT, "creative", "two")
        self.shows(page, LOG, "two", 6000)
        # The browser's own reconnect, on the same EventSource (no new one: the page's ?last= stays).
        # The log's polling (every 5 s) may bring "two" before the reconnect is asked for on a
        # busy runner, so the reconnect is awaited rather than taken as already made.
        asked = self.asked[page]
        for _ in range(60):
            if len(asked) >= 2:
                break
            page.wait_for_timeout(250)
        self.assertEqual([last for _, last in asked], ["", position])
        self.assertEqual({event["source"] for event in self.events(page, "open")}, {0})
        self.assertEqual(self.log_lines(page)[1:], ["one", "two"])
        self.assert_kept(page)

    def test_a_tab_shown_again_goes_on_from_where_its_log_was(self) -> None:
        page = self.open("oscar", "/s/creative/log")
        append_log(ROOT, "creative", "seen")
        self.got(page, "log")
        position = self.events(page, "log")[-1]["id"]
        # Hidden: the stream is closed (portal.js asks nothing while hidden).
        page.evaluate(SHOWN, False)
        append_log(ROOT, "creative", "while hidden")
        page.wait_for_timeout(500)
        self.assertNotIn("while hidden", "\n".join(self.log_lines(page)))
        self.assertTrue(page.evaluate("() => window.sources.length === 1 && window.sources[0].readyState === 2"))
        page.evaluate(SHOWN, True)
        self.shows(page, LOG, "while hidden", LIVE_MS)
        # A new stream, from the last line the page has (?last=).
        self.assertEqual(page.evaluate("() => window.sources.length"), 2)
        self.assertIn(f"last={position}", self.asked[page][-1][0])
        self.assertEqual(self.log_lines(page)[1:], ["seen", "while hidden"])
        self.assert_kept(page)

    def test_a_second_person_s_stream_gets_nothing_of_the_first_s_server(self) -> None:
        first = self.open("oscar", "/s/creative/log")
        # alice plays (every server: a player) but may not follow creative's log.
        second = self.open("alice", "/s/main/")
        refused = second.evaluate("""() => new Promise((done) => {
              const source = new EventSource("/live?s=creative&on=log");
              source.addEventListener("error", () => (source.close(), done(source.readyState)));
            })""")
        self.assertEqual(refused, 2)
        self.assertEqual(
            second.evaluate("() => window.recorded.filter((event) => event.source === 1)"),
            [{"source": 1, "type": "error", "state": 2}],
        )
        before = second.evaluate("() => window.recorded.length")
        usage(ROOT, "creative", 55.0)
        append_log(ROOT, "creative", "[10:00:04] [Server thread/INFO]: only for oscar")
        self.shows(first, LOG, "only for oscar")
        # A change of alice's own server, after: once she has it, she would have had the others.
        usage(ROOT, "main", 44.0)
        self.shows(second, '[data-topic="usage"]', "44 %")
        later = second.evaluate("(before) => window.recorded.slice(before)", before)
        self.assertEqual([event["type"] for event in later], ["usage"])
        self.assertNotIn("only for oscar", second.content())

    def test_the_files_tree_keeps_its_open_folders_when_the_page_loads_again(self) -> None:
        page = self.open("oscar", "/s/main/files", live="down")
        folder = 'details[data-folder="{}"]'.format

        def is_open(path: str) -> bool:
            return page.locator(folder(path)).evaluate("(element) => element.open")

        def kept(opened: list[str]) -> None:
            """Waits until the tab keeps these folders open (portal.js keeps them on each toggle)."""
            page.wait_for_function(
                "(opened) => sessionStorage.getItem('files-open:main') === JSON.stringify(opened)", arg=opened
            )

        self.assertTrue(is_open("config") and is_open("world/datapacks"))
        self.assertFalse(is_open("config/voicechat") or is_open("config/a/b"))
        # By the keyboard: the folder's summary focused, Enter opens it; a top folder clicked shut.
        page.locator(f'{folder("config/voicechat")} > summary').focus()
        page.keyboard.press("Enter")
        page.locator(f'{folder("world/datapacks")} > summary').click()
        self.assertTrue(is_open("config/voicechat"))
        kept(["config", "config/voicechat"])
        page.reload()
        self.assertTrue(is_open("config") and is_open("config/voicechat"))
        self.assertFalse(is_open("world/datapacks") or is_open("config/a/b"))
        page.get_by_role("button", name="Open all folders").click()
        self.assertTrue(all(is_open(path) for path in ("config", "config/a/b", "config/voicechat", "world/datapacks")))
        page.get_by_role("button", name="Close all folders").click()
        kept([])
        page.reload()
        self.assertFalse(any(is_open(path) for path in ("config", "config/a/b", "config/voicechat", "world/datapacks")))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0], "-v"])
