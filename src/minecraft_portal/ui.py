"""What the pages (templates/) show, ready to render: the texts in the person's language, times
and sizes as the pages write them, and the rows of the pack page and of the maintainers' cards.
The templates escape everything (Jinja's autoescape); the texts come as Markup, their fields
escaped."""

from __future__ import annotations

import dataclasses
import datetime
import urllib.parse
from collections.abc import Iterable

from markupsafe import Markup, escape

from . import i18n
from .packs import Pack, safe_name
from .servers import Server
from .signup import DECISIONS, Json

# The messages a form's answer may name (?m=), each a text "m_<key>"; nothing else is shown.
MESSAGES = frozenset(key[2:] for key in i18n.TEXTS if key.startswith("m_"))
# Denials and removals shown to the maintainers for this many days.
RECENT_DAYS = 30
STATES = frozenset({"pending", "approved", "denied", "removed"})


class Words:  # pylint: disable=too-few-public-methods  # a language's texts
    """The texts in one language, as Markup with their fields escaped."""

    def __init__(self, lang: str) -> None:
        self.lang = lang

    def __call__(self, key: str, **fields: object) -> Markup:
        """The text, escaped, with its fields escaped too."""
        return escape(i18n.text(self.lang, key)).format(**fields)


def when(value: str | float) -> str:
    """A time as the pages show it: 2026-12-24 10:05 UTC."""
    if not isinstance(value, str):
        moment = datetime.datetime.fromtimestamp(value, datetime.UTC)
    else:
        try:
            moment = datetime.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            return value
    return moment.strftime("%Y-%m-%d %H:%M UTC")


def size(number: int, lang: str) -> str:
    """A file size in kB, MB or GB (decimal; a comma in German and Polish)."""
    value, unit = float(number), "B"
    for unit in ("B", "kB", "MB", "GB"):
        if value < 1000 or unit == "GB":
            break
        value /= 1000
    text = f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
    return text.replace(".", ",") if lang in ("de", "pl") else text


def download_href(server: Server, name: str) -> str:
    """A server's pack's download address."""
    return server.href("packs/" + urllib.parse.quote(name, safe=""))


def backup_href(server: Server, name: str) -> str:
    """A server's world backup's download address."""
    return server.href("backups/" + urllib.parse.quote(name, safe=""))


@dataclasses.dataclass(frozen=True)
class ServerCard:
    """A server as the servers page lists it: the host's entry, its state (the control
    status's, "" when not known), the person's role on it and its owner ("" for none)."""

    server: Server
    state: str
    role: str
    owner: str
    players: int = 0
    max_players: int = 0


@dataclasses.dataclass(frozen=True)
class PackRow:
    """A pack as the pack page lists it."""

    name: str
    href: str
    meta: Markup
    # The badge's state class and text key ("" for none).
    badge: str = ""
    badge_text: str = ""
    deletable: bool = False


@dataclasses.dataclass(frozen=True)
class PackPage:
    """The pack page's content: the server's pack (top, None for the states without one: top_key
    says which), every pack, the hint above them."""

    top: PackRow | None
    top_key: str
    rows: list[PackRow]
    hint: str


def pack_page(  # pylint: disable=too-many-locals,too-many-arguments,too-many-positional-arguments  # what it shows
    words: Words, server: Server, packs: list[Pack], current: str | None, failed: str, maintainer: bool
) -> PackPage:
    """The pack page for a person: the server's pack, every uploaded pack (the newest marked
    next, or failed when the server's copy of it did not start: failed is minecraft-pack's
    marker), and for a maintainer the deletion of every pack but the server's (and none while
    which one that is is not known)."""

    def meta(pack: Pack) -> Markup:
        return words("pack_meta", size=size(pack.size, words.lang), date=when(pack.mtime))

    key = current.casefold() if current else ""
    by_name = {pack.name.casefold(): pack for pack in packs}
    newest = packs[0] if packs else None
    upcoming = newest is not None and current is not None and newest.name.casefold() != key
    is_failed = upcoming and newest is not None and bool(failed) and safe_name(newest.name) == failed
    rows: list[PackRow] = []
    for pack in packs:
        badge, badge_text = "", ""
        if current and pack.name.casefold() == key:
            badge, badge_text = "approved", "badge_current"
        elif pack is newest and upcoming:
            badge, badge_text = ("denied", "badge_failed") if is_failed else ("pending", "badge_next")
        deletable = maintainer and current is not None and pack.name.casefold() != key
        rows.append(PackRow(pack.name, download_href(server, pack.name), meta(pack), badge, badge_text, deletable))
    top: PackRow | None = None
    if current is None:
        top_key = "unknown_current"
    elif not current:
        top_key = "no_current"
    elif key in by_name:
        pack = by_name[key]
        top, top_key = PackRow(pack.name, download_href(server, pack.name), meta(pack)), ""
    else:
        # A pack the server runs that is no longer listed: its name alone.
        top, top_key = PackRow(current, "", Markup()), ""
    hint = "failed_hint" if is_failed else "next_hint" if upcoming else ""
    return PackPage(top, top_key, rows, hint)


def newest_first(states: Iterable[Json], key: str) -> list[Json]:
    """The requests, the newest (by key: "created", else the last decision) first."""
    if key == "created":
        return sorted(states, key=lambda s: str(s["created"]), reverse=True)
    return sorted(states, key=lambda s: str(s["history"][-1]["at"]), reverse=True)


def state_class(status: str) -> str:
    """A request state's badge class (an unknown one's as removed)."""
    return status if status in STATES else "removed"


def state_text(status: str) -> str:
    """A request state's text key (an unknown one's "none")."""
    return "state_" + status if status in STATES else "none"


@dataclasses.dataclass(frozen=True)
class DecisionRow:
    """A request as the maintainers see it, with the decisions its state allows."""

    state: Json
    actions: list[str]
    account: str
    last: Markup


@dataclasses.dataclass(frozen=True)
class DecisionCard:
    """One of the maintainers' cards: its title, its rows, its text when empty."""

    title: Markup
    rows: list[DecisionRow]
    empty: Markup


def decision_cards(words: Words, states: list[Json], accounts: Json, now: float) -> list[DecisionCard]:
    """The maintainers' cards: waiting, let in, and the recent denials and removals."""
    recent = datetime.datetime.fromtimestamp(now - RECENT_DAYS * 86400, datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    def row(s: Json) -> DecisionRow:
        last = s["history"][-1]
        action = i18n.text(words.lang, "act_" + str(last["action"]))
        return DecisionRow(
            s,
            [action for action, (allowed, _) in DECISIONS.items() if s["status"] in allowed],
            str(accounts.get(str(s["name"]).casefold(), "")),
            words("last", action=action, user=last["by"], date=when(str(last["at"]))),
        )

    ordered = newest_first(states, "decided")
    recently = [s for s in ordered if s["status"] in ("denied", "removed") and str(s["history"][-1]["at"]) >= recent]
    return [
        DecisionCard(words("waiting"), [row(s) for s in ordered if s["status"] == "pending"], words("nobody_waiting")),
        DecisionCard(words("let_in"), [row(s) for s in ordered if s["status"] == "approved"], words("nobody_yet")),
        DecisionCard(words("recent", days=RECENT_DAYS), [row(s) for s in recently], words("none")),
    ]


# An import's state as a badge class (the colours of the request states).
IMPORT_BADGES = {"queued": "pending", "running": "pending", "done": "approved", "failed": "denied"}


def import_state_class(state: str) -> str:
    """An import state's badge class (cancelled and an unknown one's as removed)."""
    return IMPORT_BADGES.get(state, "removed")


# The server's state as a badge class.
SERVER_BADGES = {"online": "approved", "starting": "pending", "busy": "pending", "failed": "denied"}


def server_state_class(state: str) -> str:
    """The server state's badge class (sleeping, stopped and an unknown one's as removed)."""
    return SERVER_BADGES.get(state, "removed")
