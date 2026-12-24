"""The pages' HTML: the look of the pack page the family knows (File Browser with the start
page's icon): a header with the icon, cards, state badges, light and dark, fine on a phone.
No script and no external asset; the style is inline and allowed by its hash (CSP)."""

from __future__ import annotations

import base64
import datetime
import hashlib
import html
import urllib.parse
from collections.abc import Iterable

from . import i18n
from .packs import Pack, safe_name
from .signup import DECISIONS, NOTE_MAX, Json

STYLE = (
    ":root{color-scheme:light dark;--bg:#fafafa;--surface:#fff;--text:#212121;--muted:#5f6b73;"
    "--line:rgba(0,0,0,.12);--blue:#1976d2;--on-blue:#fff;--shadow:0 1px 3px rgba(0,0,0,.06),0 1px 2px rgba(0,0,0,.12);"
    "--pending-bg:#fff3e0;--pending:#9a4a06;--approved-bg:#e8f5e9;--approved:#1b5e20;"
    "--denied-bg:#ffebee;--denied:#b71c1c;--removed-bg:#eceff1;--removed:#37474f}"
    "@media (prefers-color-scheme:dark){:root{--bg:#141d24;--surface:#20292f;--text:rgba(255,255,255,.87);"
    "--muted:rgba(255,255,255,.62);--line:rgba(255,255,255,.14);--blue:#64b5f6;--on-blue:#0d1b24;"
    "--shadow:0 1px 3px rgba(0,0,0,.4);"
    "--pending-bg:rgba(255,152,0,.18);--pending:#ffcc80;--approved-bg:rgba(76,175,80,.18);--approved:#a5d6a7;"
    "--denied-bg:rgba(244,67,54,.18);--denied:#ef9a9a;--removed-bg:rgba(144,164,174,.18);--removed:#cfd8dc}}"
    "*{box-sizing:border-box}"
    "body{margin:0;background:var(--bg);color:var(--text);"
    "font:16px/1.5 Roboto,system-ui,-apple-system,'Segoe UI',sans-serif}"
    "header{position:sticky;top:0;z-index:1;display:flex;align-items:center;gap:.75rem;min-height:4rem;"
    "padding:.25rem 1rem;background:var(--surface);box-shadow:0 0 5px rgba(0,0,0,.1);"
    "border-bottom:1px solid var(--line);flex-wrap:wrap}"
    "header img{width:2rem;height:2rem}header .title{font-size:1.15rem;font-weight:500}"
    "header nav{margin-left:auto;display:flex;gap:.25rem}"
    "header nav a{color:var(--muted);text-decoration:none;padding:.45rem .75rem;border-radius:4px}"
    "header nav a[aria-current]{color:var(--blue);background:rgba(33,150,243,.12)}"
    "main{max-width:48rem;margin:0 auto;padding:1rem}"
    ".card{background:var(--surface);border-radius:5px;box-shadow:var(--shadow);margin:0 0 1rem;padding:1rem 1.25rem}"
    ".card h1,.card h2{margin:0 0 .5rem;font-size:1.1rem;font-weight:500}.card p{margin:.25rem 0 .75rem}"
    ".msg{border-left:4px solid var(--blue)}.muted,small{color:var(--muted)}"
    "a{color:var(--blue)}"
    "label{display:block;margin:.6rem 0}.choice{display:flex;flex-wrap:wrap;gap:.25rem 1.25rem}"
    ".choice label{display:inline-flex;align-items:center;gap:.4rem;margin:.2rem 0}"
    "input[type=text],input[type=file]{display:block;width:100%;margin-top:.25rem;padding:.55rem .65rem;"
    "font:inherit;color:inherit;background:var(--bg);border:1px solid var(--line);border-radius:4px}"
    "input:focus-visible,button:focus-visible,a:focus-visible,summary:focus-visible"
    "{outline:2px solid var(--blue);outline-offset:1px}"
    "button,.button{display:inline-block;font:inherit;font-weight:500;border:0;border-radius:4px;"
    "padding:.45rem 1rem;background:var(--blue);color:var(--on-blue);cursor:pointer;text-decoration:none}"
    "button.quiet,.button.quiet{background:transparent;color:var(--blue);box-shadow:inset 0 0 0 1px var(--line)}"
    "button.danger{background:var(--denied);color:var(--surface)}"
    "ul.items{list-style:none;margin:0;padding:0}"
    "ul.items li{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem 1rem;padding:.75rem 0;"
    "border-top:1px solid var(--line)}ul.items li:first-child{border-top:0}"
    ".what{flex:1 1 15rem;min-width:0;overflow-wrap:anywhere}.what small{display:block}"
    ".badge{display:inline-block;padding:.05rem .6rem;border-radius:1rem;font-size:.8rem;font-weight:500}"
    ".pending{background:var(--pending-bg);color:var(--pending)}"
    ".approved{background:var(--approved-bg);color:var(--approved)}"
    ".denied{background:var(--denied-bg);color:var(--denied)}"
    ".removed{background:var(--removed-bg);color:var(--removed)}"
    ".actions{display:flex;flex-wrap:wrap;gap:.5rem;align-items:center}.actions form{margin:0}"
    "details summary{cursor:pointer;color:var(--denied);list-style:none;padding:.45rem .25rem}"
    "details summary::-webkit-details-marker{display:none}details[open] summary{color:var(--muted)}"
    ".pack{font-size:1.05rem;font-weight:500}"
)
STYLE_HASH = base64.b64encode(hashlib.sha256(STYLE.encode()).digest()).decode()
CSP = (
    f"default-src 'none'; style-src 'sha256-{STYLE_HASH}'; img-src 'self'; form-action 'self'; "
    "frame-ancestors 'none'; base-uri 'none'"
)
# The messages a form's answer may name (?m=), each a text "m_<key>"; nothing else is shown.
MESSAGES = frozenset(key[2:] for key in i18n.TEXTS if key.startswith("m_"))
# Denials and removals shown to the maintainers for this many days.
RECENT_DAYS = 30
BADGE_CLASS = {"pending": "pending", "approved": "approved", "denied": "denied", "removed": "removed"}


class Words:  # pylint: disable=too-few-public-methods  # a language's texts
    """The texts in one language, filled in escaped."""

    def __init__(self, lang: str) -> None:
        self.lang = lang

    def __call__(self, key: str, **fields: object) -> str:
        """The text, HTML-escaped, with its fields escaped too."""
        text = i18n.text(self.lang, key)
        return html.escape(text).format(**{name: html.escape(str(value)) for name, value in fields.items()})


def esc(value: object) -> str:
    """Escapes for HTML text and quoted attributes."""
    return html.escape(str(value), quote=True)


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


def card(title: str, inner: str, extra_class: str = "", level: int = 2) -> str:
    """A card with a heading (title, escaped already); inner is HTML escaped already."""
    heading = f"<h{level}>{title}</h{level}>" if title else ""
    return f'<section class="card {extra_class}">{heading}{inner}</section>'


def badge(css: str, label: str) -> str:
    """A badge (label escaped already)."""
    return f'<span class="badge {esc(css)}">{label}</span>'


def layout(  # pylint: disable=too-many-arguments  # a page's parts
    words: Words, title: str, current: str, body: str, *, message: str = "", site: str = "Minecraft"
) -> str:
    """A whole page; title escaped already, body HTML escaped already; message a key of
    MESSAGES or nothing."""
    note = card("", f'<p role="status">{words("m_" + message)}</p>', "msg") if message in MESSAGES else ""
    links = "".join(
        f'<a href="{href}"{" aria-current=\"page\"" if key == current else ""}>{words(key)}</a>'
        for key, href in (("nav_pack", "/"), ("nav_join", "/join"))
    )
    return (
        f'<!doctype html><html lang="{esc(words.lang)}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="referrer" content="no-referrer">'
        f'<title>{title} · {esc(site)}</title><link rel="icon" href="/icon">'
        f"<style>{STYLE}</style></head><body>"
        f'<header><img src="/icon" alt="" width="32" height="32"><span class="title">{esc(site)}</span>'
        f'<nav aria-label="{esc(site)}">{links}</nav></header>'
        f"<main>{note}{body}</main></body></html>"
    )


def error_page(words: Words, key: str, site: str) -> str:
    """A short page saying what went wrong (a fixed text)."""
    return layout(
        words, words(key), "", card("", f'<p>{words(key)}</p><p><a href="/">{words("back")}</a></p>'), site=site
    )


def hidden(name: str, value: str) -> str:
    """A hidden form field."""
    return f'<input type="hidden" name="{esc(name)}" value="{esc(value)}">'


def download_href(name: str) -> str:
    """A pack's download address."""
    return "/packs/" + urllib.parse.quote(name, safe="")


def pack_page(  # pylint: disable=too-many-arguments,too-many-locals  # what the page shows
    words: Words,
    *,
    packs: list[Pack],
    current: str | None,
    failed: str,
    maintainer: str,
    max_upload: int,
    message: str,
    site: str,
) -> str:
    """The pack page: the server's modpack with its download, every uploaded pack, and for a
    maintainer (maintainer: the packs form's token, "" for anyone else) the upload form and the
    deletion of every pack but the server's. failed: the server's copy's name of the pack the
    server did not become healthy with (minecraft-pack's marker), or ""."""
    lang = words.lang
    newest = packs[0] if packs else None
    by_name = {pack.name.casefold(): pack for pack in packs}
    key = current.casefold() if current else ""
    if current is None:
        top = f'<p class="muted">{words("unknown_current")}</p>'
    elif not current or key not in by_name:
        top = f'<p class="muted">{words("no_current")}</p>' if not current else f'<p class="pack">{esc(current)}</p>'
    else:
        pack = by_name[key]
        top = (
            f'<p class="pack">{esc(pack.name)}</p>'
            f'<p class="muted">{words("pack_meta", size=size(pack.size, lang), date=when(pack.mtime))}</p>'
            f'<p><a class="button" href="{esc(download_href(pack.name))}" download>{words("download")}</a></p>'
        )
    body = card(words("pack_title"), f"<p>{words('pack_intro')}</p>", level=1)
    body += card(words("current_heading"), top)
    upcoming = newest is not None and current is not None and newest.name.casefold() != key
    is_failed = upcoming and newest is not None and failed and safe_name(newest.name) == failed
    rows: list[str] = []
    for pack in packs:
        badges = ""
        if current and pack.name.casefold() == key:
            badges = badge("approved", words("badge_current"))
        elif pack is newest and upcoming:
            badges = badge("denied", words("badge_failed")) if is_failed else badge("pending", words("badge_next"))
        actions = f'<a class="button quiet" href="{esc(download_href(pack.name))}" download>{words("download")}</a>'
        if maintainer and current is not None and pack.name.casefold() != key:
            actions += (
                f'<details><summary>{words("delete")}</summary><form method="post" action="/packs/delete">'
                f'{hidden("token", maintainer)}{hidden("name", pack.name)}'
                f'<button class="danger">{words("delete_confirm")}</button></form></details>'
            )
        rows.append(
            f'<li><span class="what">{esc(pack.name)}'
            f'<small>{words("pack_meta", size=size(pack.size, lang), date=when(pack.mtime))}</small></span>'
            f'{badges}<span class="actions">{actions}</span></li>'
        )
    hint = ""
    if is_failed:
        hint = f'<p class="muted">{words("failed_hint")}</p>'
    elif upcoming:
        hint = f'<p class="muted">{words("next_hint")}</p>'
    listing = f'{hint}<ul class="items">{"".join(rows)}</ul>' if rows else f'<p class="muted">{words("no_packs")}</p>'
    body += card(words("all_packs"), listing)
    if maintainer:
        form = (
            f'<p class="muted">{words("upload_hint", size=size(max_upload, lang))}</p>'
            '<form method="post" action="/packs/upload" enctype="multipart/form-data">'
            f'{hidden("token", maintainer)}'
            f'<label>{words("file_label")} <input type="file" name="file" accept=".mrpack" required></label>'
            f'<button>{words("upload_button")}</button></form>'
        )
        body += card(words("upload_heading"), form)
    return layout(words, words("pack_title"), "nav_pack", body, message=message, site=site)


def join_page(  # pylint: disable=too-many-arguments  # what the page shows
    words: Words,
    *,
    user: str,
    states: list[Json],
    request_token: str,
    decide_token: str,
    accounts: Json,
    now: float,
    message: str,
    site: str,
) -> str:
    """The join page: for the family (request_token set) the form and their own requests; for a
    maintainer (decide_token set) also the requests waiting, the names let in and the recent
    denials and removals, with the buttons for what may follow."""
    body = ""
    if request_token:
        form = (
            f"<p>{words('join_intro')}</p>"
            f'<form method="post" action="/join">{hidden("token", request_token)}'
            '<div class="choice">'
            f'<label><input type="radio" name="kind" value="self" checked> {words("for_me")}</label>'
            f'<label><input type="radio" name="kind" value="friend"> {words("for_friend")}</label></div>'
            f'<label>{words("name_label")} <input type="text" name="name" required minlength="3" maxlength="16" '
            'pattern="[A-Za-z0-9_]{3,16}" autocomplete="off" autocapitalize="off" spellcheck="false"></label>'
            f'<label>{words("note_label")} <input type="text" name="note" maxlength="{NOTE_MAX}"></label>'
            f'<button>{words("send")}</button></form>'
        )
        body += card(words("join_title"), form, level=1)
        mine = [s for s in newest_first(states, "created") if s["requested_by"] == user]
        rows = "".join(
            f'<li><span class="what">{esc(s["name"])}'
            f'<small>{words("mine_friend" if s["kind"] == "friend" else "mine_self", date=when(s["created"]))}'
            f'</small></span>{state_badge(words, s["status"])}</li>'
            for s in mine
        )
        if rows:
            body += card(words("your_requests"), f'<ul class="items">{rows}</ul>')
    if decide_token:
        body += decisions_cards(words, states, decide_token, accounts, now, first=not request_token)
    return layout(words, words("join_title"), "nav_join", body, message=message, site=site)


def newest_first(states: Iterable[Json], key: str) -> list[Json]:
    """The requests, the newest (by key, a time) first."""
    if key == "created":
        return sorted(states, key=lambda s: str(s["created"]), reverse=True)
    return sorted(states, key=lambda s: str(s["history"][-1]["at"]), reverse=True)


def state_badge(words: Words, status: str) -> str:
    """A request's state as a badge."""
    return badge(BADGE_CLASS.get(status, "removed"), words("state_" + status if status in BADGE_CLASS else "none"))


def decisions_cards(  # pylint: disable=too-many-arguments,too-many-positional-arguments  # the cards' parts
    words: Words, states: list[Json], token: str, accounts: Json, now: float, first: bool
) -> str:
    """The maintainers' cards: waiting, let in, and the recent denials and removals."""
    recent = datetime.datetime.fromtimestamp(now - RECENT_DAYS * 86400, datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    def row(s: Json) -> str:
        buttons = "".join(
            f'<form method="post" action="/join/decide">{hidden("token", token)}{hidden("id", s["id"])}'
            f'{hidden("name", s["name"])}<button name="action" value="{action}"'
            f'{" class=\"quiet\"" if action == "deny" else " class=\"danger\"" if action == "remove" else ""}>'
            f"{words(action)}</button></form>"
            for action, (allowed, _) in DECISIONS.items()
            if s["status"] in allowed
        )
        last = s["history"][-1]
        action_text = i18n.text(words.lang, "act_" + str(last["action"]))
        account = str(accounts.get(str(s["name"]).casefold(), ""))
        note = f"<small>{esc(s['note'])}</small>" if s.get("kind") == "friend" and s.get("note") else ""
        return (
            f'<li><span class="what">{esc(s["name"])}'
            f'<small>{words("who_friend" if s["kind"] == "friend" else "who_self", user=s["requested_by"])}</small>'
            f"{note}"
            f'{"<small>" + words("account", account=account) + "</small>" if account else ""}'
            f"<small>{words('last', action=action_text, user=last['by'], date=when(str(last['at'])))}</small>"
            f'</span>{state_badge(words, s["status"])}<span class="actions">{buttons}</span></li>'
        )

    ordered = newest_first(states, "decided")
    groups = (
        (words("waiting"), [s for s in ordered if s["status"] == "pending"], words("nobody_waiting")),
        (words("let_in"), [s for s in ordered if s["status"] == "approved"], words("nobody_yet")),
        (
            words("recent", days=RECENT_DAYS),
            [s for s in ordered if s["status"] in ("denied", "removed") and str(s["history"][-1]["at"]) >= recent],
            words("none"),
        ),
    )
    intro = f'<p class="muted">{words("maint_intro")}</p>'
    return "".join(
        card(
            title,
            (intro if index == 0 else "")
            + (
                f'<ul class="items">{"".join(row(s) for s in items)}</ul>' if items else f'<p class="muted">{empty}</p>'
            ),
            level=1 if first and index == 0 else 2,
        )
        for index, (title, items, empty) in enumerate(groups)
    )
