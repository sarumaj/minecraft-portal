"""Long lists cut into pages (templates/pager.html): which rows a page shows, the numbers its
pager offers and their addresses. A list the portal has whole is cut here (every row is sent, the
rows of other pages hidden: portal.js turns the pages and filters without asking again, and
without script the pager's links ask for another page, ?<key>-page=N); a search the source pages
itself (Modrinth's offset) gets the same pager, its links asking for another offset."""

from __future__ import annotations

import dataclasses
import hashlib
import re
import urllib.parse
from collections.abc import Iterable, Mapping
from typing import Any

from markupsafe import Markup

# Rows on a page; a list of more gets a pager.
SIZE = 25
# A list of more rows than this gets a filter box (portal.js).
FILTER_ABOVE = 10
# A list's name: its element's id (list-<key>) and its address' parameter (<key>-page).
KEY = re.compile(r"[a-z][a-z0-9-]{0,31}")
# A page number or offset as an address gives it (an offset as the searches take it).
NUMBER = re.compile(r"[0-9]{1,6}")
OFFSET = re.compile(r"[0-9]{1,4}")
# The parameters a pager's link drops: a form's answer (its message, request) is not shown again.
DROPPED = frozenset({"m", "c", "r", "results"})


def folder_key(path: str) -> str:
    """A key for a list named by free text (a folder's path): f- and a short digest of it."""
    return "f-" + hashlib.sha256(path.encode()).hexdigest()[:10]


@dataclasses.dataclass(frozen=True)
class Row:
    """One row of a list as a page shows it: its item, whether it is on the page (first: the first
    row of a page after the first, which has no rule above it), and when it begins a group (head:
    the group's name), whether the group has a row on the page."""

    item: Any
    shown: bool
    head: str = ""
    head_shown: bool = False
    first: bool = False

    @property
    def hide(self) -> Markup:
        """The row's attributes: hidden when it is on another page, data-first when it begins one."""
        return Markup(" data-first" if self.first else "" if self.shown else " hidden")

    @property
    def hide_head(self) -> Markup:
        """The group head's hidden attribute when none of its rows is on the page."""
        return Markup("" if self.head_shown else " hidden")


@dataclasses.dataclass(frozen=True)
class Pages:  # pylint: disable=too-many-instance-attributes  # a pager's parts
    """A list of total rows on pages of size, the one asked for (page, from 1) shown. offset:
    the parameter a source's own paging takes (the search's offset), else the list is cut here."""

    key: str
    total: int
    page: int
    path: str
    args: tuple[tuple[str, str], ...]
    size: int = SIZE
    offset: str = ""
    last: int = 0

    @classmethod
    def of(  # pylint: disable=too-many-arguments  # the list and the request
        cls,
        args: Mapping[str, str],
        path: str,
        key: str,
        total: int,
        *,
        size: int = SIZE,
        offset: str = "",
        most: int = 0,
    ) -> Pages:
        """The pages of a list for a request (its path and parameters); offset: the parameter a
        searched source pages by (its value the first row's index), most: the highest it takes."""
        if not KEY.fullmatch(key):
            raise ValueError(f"bad list key {key!r}")
        size = max(1, size)
        count = max(1, -(-total // size))
        if offset:
            count = min(count, most // size + 1) if most else count
            asked = args.get(offset, "0")
            number = int(asked) // size + 1 if OFFSET.fullmatch(asked) else 1
        else:
            asked = args.get(f"{key}-page", "1")
            number = int(asked) if NUMBER.fullmatch(asked) else 1
        kept = tuple((name, value) for name, value in args.items() if name not in DROPPED)
        return cls(key, total, min(max(1, number), count), path, kept, size, offset, count)

    @property
    def count(self) -> int:
        """How many pages there are."""
        return self.last or max(1, -(-self.total // self.size))

    @property
    def paged(self) -> bool:
        """Whether there is more than one page (and so a pager)."""
        return self.count > 1

    @property
    def local(self) -> bool:
        """Whether portal.js turns the pages and filters (a list the portal has whole)."""
        return not self.offset

    @property
    def filtered(self) -> bool:
        """Whether the list gets a filter box (portal.js shows it)."""
        return self.local and self.total > FILTER_ABOVE

    def shown(self, index: int) -> bool:
        """Whether the row at index (from 0) is on the page shown."""
        if self.offset:
            return True
        return (self.page - 1) * self.size <= index < self.page * self.size

    def first(self, index: int) -> bool:
        """Whether the row at index begins a page after the first (no rule above it)."""
        return self.local and self.page > 1 and index == (self.page - 1) * self.size

    def hide(self, index: int) -> Markup:
        """The row's attributes: hidden when it is on another page, data-first when it begins one."""
        return Markup(" data-first" if self.first(index) else "" if self.shown(index) else " hidden")

    def rows(self, items: Iterable[Any], group: str = "", cut: int = 0) -> list[Row]:
        """The rows of the items, each marked shown or not; with group (an attribute of the items,
        which come in its order; cut: only its first characters, a time's day), the first row of
        each group carries the group's name as its head."""
        listed = list(items)
        names = [str(getattr(item, group))[: cut or None] if group else "" for item in listed]
        rows: list[Row] = []
        for index, item in enumerate(listed):
            head = names[index] if group and (index == 0 or names[index - 1] != names[index]) else ""
            on_page = False
            if head:
                end = index
                while end < len(listed) and names[end] == head:
                    end += 1
                on_page = any(self.shown(inner) for inner in range(index, end))
            rows.append(Row(item, self.shown(index), head, on_page, self.first(index)))
        return rows

    def numbers(self) -> list[int]:
        """The page numbers the pager offers: the first, the last and those around the shown
        one; 0 stands for a gap."""
        wanted = sorted({1, self.count, *range(self.page - 1, self.page + 2)} & set(range(1, self.count + 1)))
        out: list[int] = []
        for number in wanted:
            if out and number - out[-1] > 1:
                out.append(0)
            out.append(number)
        return out

    def href(self, number: int) -> str:
        """The address of page number: the request's parameters (no form answer's), the page's
        own changed; the list's anchor."""
        args = dict(self.args)
        if self.offset:
            args[self.offset] = str((number - 1) * self.size)
        else:
            args[f"{self.key}-page"] = str(number)
        return f"{self.path}?{urllib.parse.urlencode(args)}#list-{self.key}"
