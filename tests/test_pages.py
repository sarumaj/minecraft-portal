"""Long lists on pages (pages.py, pager.html): a list of more than a page's rows shows one page
and a pager under it (Previous, the numbers, Next; ?<key>-page=N without script), a filter box
above it for portal.js; a search Modrinth pages itself gets the same pager by offset; the backups
are grouped by day, the mods by kind."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import re
import urllib.parse
from typing import Any

import pytest
from conftest import INSTANCES, NOW, Portal, maintainer, servers_status, text
from test_mods import FakeModrinth, with_mods

from minecraft_portal import pages
from minecraft_portal.imports import stamp


def make(total: int, **args: str) -> pages.Pages:
    return pages.Pages.of(args, "/s/main/backups", "backups", total)


def test_a_list_of_a_page_or_less_has_no_pager() -> None:
    assert not make(25).paged and make(26).paged and make(26).count == 2
    assert make(0).count == 1 and not make(0).paged


def test_the_page_asked_for_is_shown_and_kept_in_range() -> None:
    assert make(60, **{"backups-page": "3"}).page == 3
    assert make(60, **{"backups-page": "9"}).page == 3
    for bad in ("0", "-1", "x", "٣", "99999999"):
        assert make(60, **{"backups-page": bad}).page == 1
    shown = [index for index in range(60) if make(60, **{"backups-page": "2"}).shown(index)]
    assert shown == list(range(25, 50))


def test_the_numbers_have_the_ends_and_the_neighbours_with_gaps() -> None:
    assert make(250, **{"backups-page": "5"}).numbers() == [1, 0, 4, 5, 6, 0, 10]
    assert make(250).numbers() == [1, 2, 0, 10]
    assert make(75, **{"backups-page": "2"}).numbers() == [1, 2, 3]


def test_a_page_s_address_keeps_the_query_but_not_a_form_s_answer() -> None:
    pg = pages.Pages.of({"q": "a b", "m": "done", "c": "x", "kind": "mod"}, "/s/main/mods", "mods", 60)
    assert pg.href(2) == "/s/main/mods?q=a+b&kind=mod&mods-page=2#list-mods"


def test_a_searched_source_pages_by_its_offset() -> None:
    pg = pages.Pages.of({"offset": "40", "q": "x"}, "/s/main/mods", "search", 5000, size=20, offset="offset", most=1000)
    assert (pg.page, pg.count, pg.local, pg.filtered) == (3, 51, False, False)
    assert pg.href(4) == "/s/main/mods?offset=60&q=x#list-search"
    assert all(pg.shown(index) for index in range(20))


def test_a_bad_key_is_refused() -> None:
    with pytest.raises(ValueError):
        pages.Pages.of({}, "/", "Bad key", 1)


def test_groups_carry_their_head_while_a_row_is_on_the_page() -> None:
    class Item:  # pylint: disable=too-few-public-methods  # a row's item
        """A backup's time alone."""

        def __init__(self, time: str) -> None:
            self.time = time

    items = [Item("2026-12-14T10:00:00Z")] * 20 + [Item("2026-12-13T10:00:00Z")] * 20
    first = make(40).rows(items, "time", 10)
    assert [row.head for row in first if row.head] == ["2026-12-14", "2026-12-13"]
    assert first[0].head_shown and first[20].head_shown
    second = make(40, **{"backups-page": "2"}).rows(items, "time", 10)
    assert not second[0].head_shown and second[20].head_shown
    assert second[25].first and str(second[25].hide) == " data-first" and str(second[0].hide) == " hidden"


def backups(site: Portal, count: int) -> None:
    entry: dict[str, Any] = {"state": "online", "players": [], "updated": stamp(NOW)}
    content = {"servers": {"main": {"instance": INSTANCES["main"], "server": entry}}}
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))
    for number in range(count):
        day, hour = 14 - number // 20, 23 - number % 20
        (site.root / "backups" / "main" / f"2026-12-{day:02d}T{hour:02d}0000Z-manual.tar.gz").write_bytes(b"x")


def shown_rows(page: str, list_id: str) -> list[str]:
    listed = page[page.index(f'id="{list_id}"') :]
    listed = listed[: listed.index("</ul>")]
    return re.findall(r"<li(?! class=\"group-head)([^>]*)>", listed)


def test_sixty_backups_show_twenty_five_with_a_pager_and_a_filter(site: Portal) -> None:
    backups(site, 60)
    page = text(site.get("/s/main/backups", maintainer()))
    rows = shown_rows(page, "list-backups")
    assert len(rows) == 60 and sum("hidden" not in row for row in rows) == 25
    assert 'data-pages="25" data-page="1"' in page
    assert '<nav class="pager" aria-label="Pages of Backups" data-pager="list-backups"' in page
    assert 'aria-current="page" aria-label="Page 1"' in page
    assert '<span class="button quiet small pager-prev" aria-disabled="true">Previous</span>' in page
    assert 'href="/s/main/backups?backups-page=2#list-backups" rel="next"' in page
    assert '<div class="list-filter" data-filter="list-backups"' in page and 'aria-controls="list-backups"' in page
    # Grouped by day: the 14th's 20, then the 13th's (on both pages), the 12th's later.
    assert re.findall(r'<li class="group-head"( hidden)?><h3>([0-9-]+)</h3>', page) == [
        ("", "2026-12-14"),
        ("", "2026-12-13"),
        (" hidden", "2026-12-12"),
    ]


def test_the_last_page_of_backups_without_script(site: Portal) -> None:
    backups(site, 60)
    page = text(site.get("/s/main/backups?backups-page=3&m=backup_done", maintainer()))
    rows = shown_rows(page, "list-backups")
    assert sum("hidden" not in row for row in rows) == 10 and rows[50] == " data-first"
    assert 'aria-current="page" aria-label="Page 3"' in page
    assert '<span class="button quiet small pager-next" aria-disabled="true">Next</span>' in page
    assert 'href="/s/main/backups?backups-page=2#list-backups" rel="prev"' in page


def test_a_short_list_has_neither_pager_nor_filter(site: Portal) -> None:
    backups(site, 8)
    page = text(site.get("/s/main/backups", maintainer()))
    assert "data-pages" not in page and 'class="pager"' not in page and "list-filter" not in page


def test_a_list_of_some_has_a_filter_but_no_pages(site: Portal) -> None:
    backups(site, 12)
    page = text(site.get("/s/main/backups", maintainer()))
    assert "list-filter" in page and 'data-pages="25"' in page
    assert re.search(r'<nav class="pager"[^>]*data-pager="list-backups"[^>]* hidden>', page)


class ManyHits(FakeModrinth):  # pylint: disable=too-few-public-methods  # a callable
    """Modrinth with 95 hits for every search, answering for the offset asked."""

    def __call__(self, url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
        status, more, body = super().__call__(url, headers)
        if urllib.parse.urlsplit(url).path.endswith("/search"):
            answer = json.loads(body)
            offset = int(urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get("offset", ["0"])[0])
            answer.update(total_hits=95, offset=offset)
            body = json.dumps(answer).encode()
        return status, more, body


def test_the_search_s_pager_asks_modrinth_for_another_offset(site: Portal) -> None:
    with_mods(site, ManyHits())
    page = text(site.get("/s/creative/mods?q=lamp&offset=40", maintainer()))
    assert '<nav class="pager" aria-label="Pages of the results">' in page and "data-pager" not in page
    assert 'aria-current="page" aria-label="Page 3"' in page
    assert 'href="/s/creative/mods?q=lamp&amp;offset=20#list-search" rel="prev"' in page
    assert 'href="/s/creative/mods?q=lamp&amp;offset=80#list-search" aria-label="Page 5"' in page
    # An offset between two pages asks for the page it is on.
    page = text(site.get("/s/creative/mods?q=lamp&offset=45", maintainer()))
    assert 'aria-current="page" aria-label="Page 3"' in page


def test_the_mods_list_is_grouped_by_kind(site: Portal) -> None:
    with_mods(site, FakeModrinth())
    servers_status(
        site.root, creative={"mods": {"loader": "fabric", "minecraft": "1.21.4", "kinds": ["mod", "datapack"]}}
    )
    listed = [
        {
            "project": f"P{n:07d}",
            "slug": f"m{n}",
            "title": f"Thing {n}",
            "version": "",
            "version_number": "",
            "loader": "fabric",
            "minecraft": "1.21.4",
            "client": "optional",
            "kind": "datapack" if n % 3 == 0 else "mod",
        }
        for n in range(30)
    ]
    content = {"v": 1, "instance": INSTANCES["creative"], "updated": stamp(NOW), "by": "oscar", "mods": listed}
    (site.root / "mods" / "creative" / "mods.json").write_text(json.dumps(content))
    page = text(site.get("/s/creative/mods", maintainer()))
    assert re.findall(r'<li class="group-head"( hidden)?><h3>([^<]+)</h3>', page) == [
        ("", "Mods"),
        ("", "Data packs"),
    ]
    assert len(re.findall(r'<li hidden><span class="lead">', page)) == 5
