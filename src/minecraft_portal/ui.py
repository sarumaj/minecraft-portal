"""What the pages (templates/) show, ready to render: the texts (texts.TEXTS), times
and sizes as the pages write them, and the rows of the pack page and of the maintainers' cards.
The templates escape everything (Jinja's autoescape); the texts come as Markup, their fields
escaped."""

from __future__ import annotations

import dataclasses
import datetime
import re
import urllib.parse
import zlib
from collections.abc import Iterable

from markupsafe import Markup, escape

from .texts import TEXTS
from .control import parse_time
from .logs import Excerpt
from .packs import Pack, safe_name
from .progress import MOD_DETAILS, Progress, Result
from .servers import SOFTWARE, Limits, Offer, Server
from .signup import DECISIONS, Json
from .software import Software, current_software, refused_for_world

# The messages a form's answer may name (?m=), each a text "m_<key>"; nothing else is shown.
MESSAGES = frozenset(key[2:] for key in TEXTS if key.startswith("m_"))
# The messages that say a form did what it asked (a check beside them; the others a cross).
DONE = frozenset(
    {
        "requested",
        "decided",
        "uploaded",
        "deleted",
        "vanilla_chosen",
        "vanilla_cleared",
        "fetch_asked",
        "file_asked",
        "import_uploaded",
        "resume_aborted",
        "import_cancelled",
        "profile_saved",
        "mod_added",
        "mod_removed",
        "mod_pinned",
        "pack_chosen",
        "pack_changed",
        "pack_saved",
        "pack_removed",
        "role_granted",
        "role_revoked",
        "passkey_ready",
        "account_revoke_invite",
        "account_rename",
        "account_disable",
        "account_enable",
        "account_remove",
        "account_revoke_passkeys",
        "account_revoke_password",
        "account_revoke_totp",
        "account_remove_email",
        "account_unlink_provider",
        "provider_linked",
        "provider_unlinked",
        "password_ready",
        "password_changed",
        "totp_added",
        "totp_removed",
        "email_sent",
        "email_check",
        "email_verified",
        "icon_saved",
        "icon_removed",
        "share_done",
        "share_removed",
        "notify_saved",
        "notify_stopped",
    }
) | frozenset(key for key in MESSAGES if key.endswith("_asked"))
# Denials and removals shown to the maintainers for this many days.
RECENT_DAYS = 30
STATES = frozenset({"pending", "approved", "denied", "removed"})


@dataclasses.dataclass(frozen=True)
class Outcome:
    """The host's answer to a lifecycle request just made: its state (queued, running, done,
    failed, or unseen while the host does not report it yet) and its message key ("" for none or
    one the pages do not know)."""

    state: str
    message: str = ""


def lifecycle_message(action: str, message: str) -> str:
    """The text key (srv_<key>) of the host's message for a lifecycle request: a tier the host
    refused (not_allowed) says why it does not change this server's memory."""
    return "not_allowed_tier" if action == "tier" and message == "not_allowed" else message


# Where the texts send a person who cannot fix something, and what a maintainer reads instead.
TELL = "tell a maintainer"
MAINTAINER_SAYS = "the portal's and the host's logs say why"


class Words:  # pylint: disable=too-few-public-methods  # the texts, as the templates call them
    """The texts, as Markup with their fields escaped; {group} is the configured word for the
    people of FAMILY_GROUP (GROUP_NOUN)."""

    def __init__(self, group: str = "friends", maintainer: bool = False) -> None:
        self.group = group
        # For the maintainers, "tell a maintainer" says where to look instead (MAINTAINER_SAYS).
        self.maintainer = maintainer

    def text(self, key: str) -> str:
        """The text of key, as the reader is told it."""
        found = TEXTS[key]
        return found.replace(TELL, MAINTAINER_SAYS) if self.maintainer else found

    def __call__(self, key: str, **fields: object) -> Markup:
        """The text, escaped, with its fields escaped too."""
        return escape(self.text(key)).format(**{"group": self.group, **fields})

    def plain(self, key: str, **fields: object) -> str:
        """The text as plain text, for what is escaped where it is shown (an operation's texts: by
        the template, and by portal.js setting them as text)."""
        return self.text(key).format(**{"group": self.group, **fields})


def role_key(role: str) -> str:
    """A policy role's text key suffix (role_<key>): the admin's is the maintainer's; "" for none."""
    return "maintainer" if role == "admin" else role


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


def clock(value: float) -> str:
    """A time of today as the pages show it beside a countdown: 10:05 UTC."""
    return datetime.datetime.fromtimestamp(value, datetime.UTC).strftime("%H:%M UTC")


def time_tag(value: str | float, short: bool = False) -> Markup:
    """A time as a page's HTML shows it: when's text (clock's when short) in a <time> whose
    datetime portal.js shows in the browser's own zone (the UTC text stays without the script,
    and as its title); the text alone for what is no time."""
    if isinstance(value, str):
        try:
            moment = datetime.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.UTC)
        except ValueError:
            return escape(value)
    else:
        moment = datetime.datetime.fromtimestamp(value, datetime.UTC)
    text = clock(moment.timestamp()) if short else when(moment.timestamp())
    kind = "clock" if short else "date"
    return Markup('<time datetime="{}" data-time="{}">{}</time>').format(
        moment.strftime("%Y-%m-%dT%H:%M:%SZ"), kind, text
    )


@dataclasses.dataclass(frozen=True)
class Sleep:
    """When an empty server goes to sleep: at (clock's form), in how many minutes, and until
    when a keep-awake holds it ("" none); the same two in seconds (0: none), for the page's
    <time>s (time_tag)."""

    at: str
    minutes: int
    awake_until: str = ""
    at_time: float = 0.0
    awake_time: float = 0.0


def memory(number: int) -> str:
    """An amount of memory in MiB or GiB (binary, as a memory limit is set)."""
    if number < 1 << 30:
        return f"{number / (1 << 20):.0f} MiB"
    return f"{number / (1 << 30):.1f} GiB"


# What a tier's memory suits, roughly (GiB below which each guide applies; the last one above):
# no host says it, so the texts say "about" and name no modpack.
TIER_GUIDES = ((3, "tier_guide_vanilla"), (5, "tier_guide_light"), (8, "tier_guide_most"))


def tier_text(words: Words, limits: Limits, tier: str) -> str:
    """A tier as its choice names it: its name, its memory and roughly what it suits where the
    host says its memory; its name alone otherwise. Plain text (an option holds no markup)."""
    mib = limits.memory_mib(tier)
    if mib is None:
        return tier
    amount = f"{mib // 1024} GB" if mib % 1024 == 0 else f"{mib / 1024:.1f} GB" if mib >= 1024 else f"{mib} MB"
    guide = next((key for most, key in TIER_GUIDES if mib < most * 1024), "tier_guide_large")
    return words.plain("tier_option", name=tier, memory=amount, guide=words.plain(guide))


def size(number: int) -> str:
    """A file size in kB, MB or GB (decimal)."""
    value, unit = float(number), "B"
    for unit in ("B", "kB", "MB", "GB"):
        if value < 1000 or unit == "GB":
            break
        value /= 1000
    return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"


def download_href(server: Server, name: str) -> str:
    """A server's pack's download address."""
    return server.href("packs/" + urllib.parse.quote(name, safe=""))


def backup_href(server: Server, name: str) -> str:
    """A server's world backup's download address."""
    return server.href("backups/" + urllib.parse.quote(name, safe=""))


@dataclasses.dataclass(frozen=True)
class Conflict:
    """Another server that runs while a person looks at one that does not (one runs at a time):
    that server, how many play on it (None: not known), whether the person may stop it for this
    one (section 8's replace rule), after how many minutes without players it sleeps (0: not
    known) and about when ("": not known, or somebody plays)."""

    other: Server
    players: int | None
    may_replace: bool
    sleep_minutes: int = 0
    sleeps_at: str = ""


@dataclasses.dataclass(frozen=True)
class ServerCard:  # pylint: disable=too-many-instance-attributes  # what a card shows
    """A server as the servers page lists it: the host's entry, its state (the control
    status's, "" when not known), the person's role on it and its owner ("" for none); the start's
    token ("" for no start) and the server that runs instead (None: none)."""

    server: Server
    state: str
    role: str
    owner: str
    players: int = 0
    max_players: int = 0
    start_token: str = ""
    conflict: Conflict | None = None
    # What it runs as the host observes it.
    software: Software = Software()


@dataclasses.dataclass(frozen=True)
class PublicCard:
    """A server as the public front page shows it: its title, address, state, how many play and
    its modpack's download, nothing about people."""

    title: str
    address: str
    state: str
    players: int = 0
    max_players: int = 0
    # The server's current modpack's public download ("" for none).
    pack_href: str = ""
    # Its Minecraft version ("" not known).
    version: str = ""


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
class PackPage:  # pylint: disable=too-many-instance-attributes  # what the page shows, part by part
    """The pack page's content: the server's pack (top, None for the states without one: top_key
    says which), every pack, the hint above them."""

    top: PackRow | None
    top_key: str
    rows: list[PackRow]
    hint: str
    # What the server runs as the host observes it (the caller's), and the Minecraft version of
    # vanilla when it runs no modpack ("" when it runs one, or that is not known).
    software: Software = Software()
    vanilla: str = ""
    # Which software runs without a modpack (vanilla, paper, purpur; "" a modpack or not known),
    # and the one a choice newer than every upload switches to ("" none).
    plain: str = ""
    switching_to: str = ""


def pack_page(  # pylint: disable=too-many-locals,too-many-arguments,too-many-positional-arguments  # what it shows
    words: Words,
    server: Server,
    packs: list[Pack],
    current: str | None,
    failed: str,
    maintainer: bool,
    vanilla_chosen: float | None = None,
    chosen_software: str = "vanilla",
) -> PackPage:
    """The pack page for a person: the server's pack, every uploaded pack (the newest marked
    next, or failed when the server's copy of it did not start: failed is the pack job's
    marker), and for a maintainer the deletion of every pack but the server's (and none while
    which one that is is not known). current may be CURRENT.txt's vanilla line ("vanilla
    <version>": no upload is the server's); vanilla_chosen: when vanilla was chosen
    (packs.vanilla_chosen), which wins over an older upload; chosen_software: what that choice
    names (packs.chosen_software)."""

    def meta(pack: Pack) -> Markup:
        return words("pack_meta", size=size(pack.size), date=time_tag(pack.mtime))

    key = current.casefold() if current else ""
    by_name = {pack.name.casefold(): pack for pack in packs}
    newest = packs[0] if packs else None
    plain = current_software(current)
    vanilla = plain.minecraft
    # Vanilla chosen after the newest upload: the server goes (or stays) there, not to the upload.
    to_vanilla = vanilla_chosen is not None and (newest is None or vanilla_chosen > newest.mtime)
    upcoming = newest is not None and current is not None and newest.name.casefold() != key and not to_vanilla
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
    elif vanilla:
        top_key = f"{plain.loader}_current"
    elif not current:
        top_key = "no_current"
    elif key in by_name:
        pack = by_name[key]
        top, top_key = PackRow(pack.name, download_href(server, pack.name), meta(pack)), ""
    else:
        # A pack the server runs that is no longer listed: its name alone.
        top, top_key = PackRow(current, "", Markup()), ""
    hint = "failed_hint" if is_failed else "next_hint" if upcoming else ""
    switching_to = chosen_software if to_vanilla and current is not None and chosen_software != plain.loader else ""
    if switching_to:
        hint = f"{switching_to}_next_hint"
    return PackPage(top, top_key, rows, hint, vanilla=vanilla, plain=plain.loader, switching_to=switching_to)


@dataclasses.dataclass(frozen=True)
class VersionChoice:
    """A Minecraft version a picker offers: the version, whether the host would refuse it for
    the world (older than the world's: software.refused_for_world), whether it is the default."""

    version: str
    refused: bool = False
    default: bool = False


def version_choices(offered: tuple[str, ...], default: str, world: str) -> list[VersionChoice]:
    """The picker's versions, newest first, each marked refused for the world (world: the
    control status's world_version, "" not known) and the default (the newest not refused)."""
    found = [VersionChoice(version, refused_for_world(version, world)) for version in reversed(offered)]
    allowed = [choice.version for choice in found if not choice.refused]
    chosen = default if default in allowed else (allowed[0] if allowed else "")
    return [dataclasses.replace(choice, default=choice.version == chosen) for choice in found]


@dataclasses.dataclass(frozen=True)
class SoftwareGroup:
    """A software's versions in a picker (an optgroup): its key (servers.SOFTWARE) and choices."""

    software: str
    choices: list[VersionChoice]


def software_groups(offers: dict[str, Offer], world: str, running: str = "") -> list[SoftwareGroup]:
    """The picker of software and version: vanilla (with no versions offered, "the newest" alone),
    then Paper and Purpur while the host offers versions for them, each newest first with those
    older than the world refused. One choice is selected: the default of the software running
    (running: vanilla, paper, purpur), else vanilla's, else the first allowed."""
    groups: list[SoftwareGroup] = []
    for name in SOFTWARE:
        offer = offers.get(name, Offer())
        if offer.versions:
            groups.append(SoftwareGroup(name, version_choices(offer.versions, offer.default, world)))
        elif name == "vanilla":
            groups.append(SoftwareGroup(name, [VersionChoice("")]))
    preferred = [group for group in groups if group.software == running] + groups
    chosen = next(
        ((group.software, choice.version) for group in preferred for choice in group.choices if choice.default),
        next(((g.software, c.version) for g in groups for c in g.choices if not c.refused), None),
    )
    return [
        SoftwareGroup(
            group.software,
            [dataclasses.replace(c, default=(group.software, c.version) == chosen) for c in group.choices],
        )
        for group in groups
    ]


def any_allowed(groups: list[SoftwareGroup]) -> bool:
    """Whether a picker has a choice that is not refused."""
    return any(not choice.refused for group in groups for choice in group.choices)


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


# A list longer than this is shown folded (a <details> with its count) where a page folds lists.
FOLD_ABOVE = 10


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
        action = TEXTS["act_" + str(last["action"])]
        return DecisionRow(
            s,
            [action for action, (allowed, _) in DECISIONS.items() if s["status"] in allowed],
            str(accounts.get(str(s["name"]).casefold(), "")),
            # The request itself is said once, with its date, in the row's "asked by" line.
            (
                Markup("")
                if last["action"] == "requested"
                else words("last", action=action, user=last["by"], date=time_tag(str(last["at"])))
            ),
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


# The server's state as a badge class and the icon beside its word.
SERVER_BADGES = {
    "online": "approved",
    "starting": "pending",
    "busy": "pending",
    "failed": "denied",
    "sleeping": "sleep",
}
SERVER_ICONS = {
    "online": "check",
    "starting": "clock",
    "busy": "clock",
    "failed": "cross",
    "sleeping": "bed",
    "stopped": "stop",
}
# The game server's states (control.STATES), each with its scene (portal.css: .is-<state>).
SCENES = frozenset({"online", "starting", "sleeping", "stopped", "failed", "busy"})
# The start button's text by the state it starts from.
START_KEYS = {"sleeping": "server_start_sleeping", "failed": "server_start_failed"}
# A face's colour sets (portal.css: .face.f0 to .f7).
FACES = 8


def server_state_class(state: str) -> str:
    """The server state's badge class (stopped and an unknown one's as removed)."""
    return SERVER_BADGES.get(state, "removed")


# A badge's icon by its class (the request, import and pack states).
BADGE_ICONS = {"approved": "check", "ok": "check", "pending": "clock", "warn": "clock", "sleep": "bed"}


def badge_icon(badge: str) -> str:
    """The icon beside a badge's word, by its class (denied, removed and the others a cross)."""
    return BADGE_ICONS.get(badge, "cross")


def server_state_icon(state: str) -> str:
    """The icon beside the server state's word (icons.html)."""
    return SERVER_ICONS.get(state, "clock")


def scene_state(state: str) -> str:
    """The status scene's state (the card's is-<state> class): a game server state, else unknown."""
    return state if state in SCENES else "unknown"


def start_key(state: str) -> str:
    """The start button's text key: waking a sleeping server, trying a failed one, else a start."""
    return START_KEYS.get(state, "server_start")


def face(name: str) -> tuple[str, str]:
    """A player's blocky face: the initials (the first character, and the first after an _ or the
    next capital letter, if any: Sunny_Builder SB, KaiCraft KC, Alex A) and the colour class,
    the same for the name in every process (crc32, not hash(), which each process salts)."""
    found = re.search(r"_([^_])|(?<=.)([A-Z])", name)
    second = (found.group(1) or found.group(2)) if found else ""
    return (name[:1] + second).upper(), f"f{zlib.crc32(name.encode()) % FACES}"


def xp_class(online: int, most: int) -> str:
    """The player bar's fill in tenths (portal.css: .xp.x0 to .x10)."""
    return f"x{min(10, max(0, online) * 10 // most)}" if most > 0 else "x0"


@dataclasses.dataclass(frozen=True)
class Op:  # pylint: disable=too-many-instance-attributes  # what a bar and the header's list show
    """A long operation under way as a page shows it (progress.html) and /progress reports it: its
    key on the page (server-<id>, import-<id>, request-<id>), the stage's text (with its step when
    known), how far in percent (None: an indeterminate bar), how long it has taken ("" not known), a
    detail ("" none: the host's message, the units done, the time left); for the header's list of
    what is under way (base.html) whose it is (label, a server's title) and the page that shows it
    (href)."""

    key: str
    stage: str
    percent: int | None = None
    elapsed: str = ""
    detail: str = ""
    label: str = ""
    href: str = ""
    # No word from the host for longer than its step may take (detail says since when).
    stale: bool = False
    # Not under way but ended badly (a failure: stage its text), shown until dismissed.
    failed: bool = False
    # Waiting for the person: an upload stopped, which goes on when they choose its file again.
    paused: bool = False
    # The page shows it otherwise in this many seconds (a sent request late, then too old): it
    # is made again then (portal.js, data-refresh); None never.
    refresh: int | None = None
    # The seconds left of a step that ends by itself (a countdown, counted down by portal.js).
    ends: int | None = None
    # A failure's: what to do ("" the generic text), and the host's log lines around it (for
    # those who may read the server's log; None: none shown). Pages alone, not /progress.
    advice: str = ""
    excerpt: Excerpt | None = None

    def as_json(self) -> dict[str, object]:
        """What /progress reports of it (the texts already made)."""
        return {
            "stage": self.stage,
            "percent": self.percent,
            "elapsed": self.elapsed,
            "detail": self.detail,
            "label": self.label,
            "href": self.href,
            "stale": self.stale,
            "failed": self.failed,
            "paused": self.paused,
            "ends": self.ends,
        }


def duration(seconds: float) -> str:
    """A time taken as the pages show it: 40 s, 3 min, 1 h 05 min."""
    seconds = max(0, int(seconds))
    if seconds < 60:
        return f"{seconds} s"
    minutes = seconds // 60
    return f"{minutes} min" if minutes < 60 else f"{minutes // 60} h {minutes % 60:02d} min"


def make_op(  # pylint: disable=too-many-arguments,too-many-positional-arguments  # an op's parts
    words: Words, key: str, progress: Progress | None, fallback: str, now: float, label: str = "", href: str = ""
) -> Op:
    """An operation under way: the host's progress when it reports one (its stage's text, else a
    generic one, with its step of steps; its percent; the time since started_at; its message, the
    units done of their total and the time left), else the fallback text (op_<fallback>) with no
    percent; label and href for the header's list."""
    if progress is None:
        return Op(key, words.plain(f"op_{fallback}"), label=label, href=href)
    stage = words.plain(f"stage_{progress.stage}" if progress.stage else "stage_working")
    if progress.step and progress.steps:
        stage = words.plain("op_step", step=progress.step, steps=progress.steps, stage=stage)
    started = parse_time(progress.started_at) if progress.started_at else 0.0
    elapsed = words.plain("op_elapsed", time=duration(now - started)) if started else ""
    details: list[str] = []
    if progress.message:
        details.append(words.plain(f"progress_message_{progress.message}"))
    if progress.unit and progress.done is not None and progress.total:
        details.append(words.plain(f"progress_unit_{progress.unit}", done=progress.done, total=progress.total))
    ends = max(0, int(parse_time(progress.ends_at) - now)) if progress.ends_at else None
    silent = progress.stale_since(now)
    if silent is not None:
        # No word for longer than the step may take: say so, not an estimate that no longer holds.
        details.append(words.plain("op_stale", time=when(silent)))
    elif progress.eta is not None and ends is None:
        # A countdown (ends, shown apart and counted down by portal.js) needs no estimate besides.
        details.append(
            words.plain("op_eta", time=duration(progress.eta)) if progress.eta >= 60 else words.plain("op_eta_soon")
        )
    return Op(
        key,
        stage,
        progress.percent,
        elapsed,
        " ".join(details),
        label,
        href,
        silent is not None,
        ends=ends if silent is None else None,
    )


def failure_text(words: Words, result: Result) -> str:
    """A failed operation's text: what failed and in which stage, why, and the pack it went back to."""
    kind = words.plain(f"result_kind_{result.kind}")
    if result.kind == "crash":
        parts = [words.plain("result_crashed")]
    elif result.stage:
        parts = [words.plain("result_failed_in", kind=kind, stage=words.plain(f"stage_{result.stage}"))]
    else:
        parts = [words.plain("result_failed", kind=kind)]
    if result.reason:
        parts.append(words.plain(f"result_reason_{result.reason}"))
    if result.detail:
        named = "_mod" if result.mod and result.detail in MOD_DETAILS else ""
        parts.append(words.plain(f"result_detail_{result.detail}{named}", mod=result.mod))
    if result.rolled_back_to:
        parts.append(words.plain("result_rolled_back", pack=result.rolled_back_to))
    return " ".join(parts)


def failure_advice(words: Words, result: Result) -> str:
    """What to do about a failure: a detail's text says it already (""); else the reason's
    (result_todo_<reason>), a crash's, or the generic one."""
    if result.detail:
        return ""
    if result.reason:
        return words.plain(f"result_todo_{result.reason}")
    return words.plain("result_todo_crash" if result.kind == "crash" else "result_todo_error")
