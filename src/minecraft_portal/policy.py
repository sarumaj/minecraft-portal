"""Who may do what: fixed roles, each global or scoped to one server, and the permissions they
hold. Every page, every writer and the docker backend's engine ask Policy.allowed(person,
permission, server) and nothing else, so the rules live here alone.

The permissions are a Casbin enforcer's (pycasbin, the model "RBAC with domains": rbac_model.conf,
the roles' permissions in rbac_policy.csv, fixed, both in the package), and so are the grants: the
view mode's database (store.py) renders them as Casbin's grouping lines into the policy snapshot
(POLICY_FILE), which every mode loads read-only, again whenever it changes. The rules Casbin's
model cannot say are this module's, around it: which roles a person holds where (ADMIN_GROUPS,
PLAYER_GROUPS and the host's managers beside the grants; the hard rules below); Casbin then says
what those roles may do in the server's domain.

The roles (no custom ones):

- admin (global only): everything, on every server (the host-managed ones too), and the global
  actions. Held by ADMIN_GROUPS (by the sign-in and, while it is there, by people.json): never
  granted in the portal.
- owner (per server): everything on that server but what only admins do (the ownership's
  transfer, the last backup before a deletion), and the grant of manager, moderator, player and
  viewer there.
- manager (per server): start, stop, restart, settings, players and operators, mods, sign-ups,
  backups (not restored), the title; not delete, restore, tier, import, worlds, files, the
  modpack, grants.
- moderator (per server): keeps it running for the others: start, stop, restart, its log, kick
  and ban players, a backup now and its download; not settings, operators, mods, sign-ups, the
  console, access.
- player (per server, or global: PLAYER_GROUPS, or granted): sees the server, downloads its pack,
  signs up, starts it while asleep (once on its whitelist: the caller checks that).
- viewer (per server, or global): the server's status page alone.

Hard rules: on a host-managed server ("kind": "role") the owner and manager roles count for
nothing (granted nowhere, ignored when found): its admins alone manage it. A local account
(Person.local) is never an admin and holds no global role, only per-server ones. The host's own
servers-status keeps working as before: its owner is one while an admin (as admins hold everything,
that adds nothing), its managers are managers while players (by the sign-in and people.json) and
not in stale_grants.
"""

from __future__ import annotations

import dataclasses
import os
import re
import threading
from pathlib import Path
from typing import Any, Protocol, cast

import casbin  # type: ignore[import-untyped]  # pycasbin has no type information
from casbin.persist import Adapter  # type: ignore[import-untyped]

from .security import USER, Unreadable, read_capped

ADMIN, OWNER, MANAGER, PLAYER, VIEWER = "admin", "owner", "manager", "player", "viewer"
# Between manager and player: runs the server for the others (not "operator": the panel's word
# for Minecraft's op).
MODERATOR = "moderator"
# From the most to the least.
ROLES = (ADMIN, OWNER, MANAGER, MODERATOR, PLAYER, VIEWER)
# The roles a grant may give: per server, globally (admin comes from ADMIN_GROUPS alone).
SERVER_ROLES = (OWNER, MANAGER, MODERATOR, PLAYER, VIEWER)
GLOBAL_ROLES = (PLAYER, VIEWER)
# The domain of the portal as a whole (the global roles and permissions).
GLOBAL = "*"
# The roles a host-managed server takes from nobody but admins.
MANAGING_ROLES = frozenset({OWNER, MANAGER, MODERATOR})

# The global permissions: the admins' alone.
GLOBAL_PERMISSIONS = frozenset(
    {
        "servers.create",  # a new server (/new)
        "servers.undelete",  # the deleted servers, their undeletion (/deleted)
        "roles.manage",  # the global roles (/roles)
        "accounts.invite",  # a local account and its invites
        "accounts.manage",  # local accounts renamed, disabled, removed, their passkeys revoked
    }
)
# The permissions on one server, each with the least role that holds it (every role above holds
# it too; admin all of them).
SERVER_PERMISSIONS: dict[str, str] = {
    "server.view": VIEWER,  # its page: state, players online, version, owner and managers
    "server.packs": PLAYER,  # its modpack page and downloads, its mods' list
    "server.join": PLAYER,  # its sign-up page, a sign-up
    "server.start": PLAYER,  # a start (a player's: once on its whitelist)
    "server.stats": PLAYER,  # its usage: CPU, memory, ticks per second (stats.py)
    "server.stop": MODERATOR,  # a stop (also of the running server, for this one)
    "server.restart": MODERATOR,
    "server.settings": MANAGER,
    "server.players": MODERATOR,  # kick, ban, pardon
    "server.ops": MANAGER,  # operator rights given and taken
    "server.mods": MANAGER,  # its extra mods (Modrinth)
    "server.signups": MANAGER,  # the sign-ups' decisions
    "server.backups": MODERATOR,  # the backups page, a download, a backup now
    "server.title": MANAGER,
    "server.access": MANAGER,  # its access page (owner, managers, roles)
    "server.console": MANAGER,  # the live console: any command (admin, owner), a list's (manager)
    "server.log": MODERATOR,  # its log: a failure's excerpt, the log page (logs.py, redacted by the host)
    "server.log.share": MANAGER,  # its redacted log shared at mclo.gs (logshare.py), the link taken down
    "server.backups.restore": OWNER,
    "server.packs.upload": OWNER,  # a modpack uploaded or deleted
    "server.import": OWNER,  # a world imported, an import cancelled
    "server.worlds": OWNER,  # a new world, the Nether or the End reset (worlds.py)
    "server.files": OWNER,  # its files: the allowlisted folders read and edited (the files page)
    "server.duplicate": OWNER,  # a new server made as its copy, world and all (the host's duplicate)
    "server.tier": OWNER,
    "server.delete": OWNER,
    "server.grants": OWNER,  # manager, moderator, player and viewer granted and revoked there
    "server.transfer": ADMIN,  # the host's owner handed to another admin
    "server.backups.final": ADMIN,  # the last backup before a deletion: listed, downloaded, restored
}
PERMISSIONS = frozenset(GLOBAL_PERMISSIONS | set(SERVER_PERMISSIONS))
# Each role's permissions on a server (the fixed policy file says the same: tested).
ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    role: frozenset(
        permission for permission, least in SERVER_PERMISSIONS.items() if ROLES.index(least) >= ROLES.index(role)
    )
    for role in ROLES
}

# The files' lines: a permission line of rbac_policy.csv, a grouping line of the snapshot. A
# grant's subject is "u:<name>" in Casbin's model, apart from the roles' names: a person named
# like a role (a "viewer") never stands for that role.
PERMISSION_LINE = re.compile(r"^p, (admin|owner|manager|moderator|player|viewer), \*, ([a-z.]{1,40})$")
GRANT_LINE = re.compile(
    r"^g, (u:[A-Za-z0-9._:-]{1,80}), (owner|manager|moderator|player|viewer),"
    r" (\*|[a-z0-9][a-z0-9-]{0,31}:[0-9a-f]{32})$"
)
SUBJECT = "u:"
SNAPSHOT_MAX = 1_000_000
PACKAGE = Path(__file__).parent


class Scope(Protocol):  # pylint: disable=too-few-public-methods  # the fields a server's roles read
    """A server as the rules read it (servers.Server): its id and instance, whether the host
    manages it itself, and its host-reported managers and grants the host flags as stale."""

    @property
    def id(self) -> str:  # pylint: disable=invalid-name  # the server's field
        """The server's id."""
        raise NotImplementedError  # pragma: no cover

    @property
    def instance(self) -> str:
        """Its instance (one per creation)."""
        raise NotImplementedError  # pragma: no cover

    @property
    def host_managed(self) -> bool:
        """Whether the host manages it itself ("kind": "role")."""
        raise NotImplementedError  # pragma: no cover

    @property
    def managers(self) -> tuple[str, ...]:
        """Its managers as the host reports them (servers-status)."""
        raise NotImplementedError  # pragma: no cover

    @property
    def stale_grants(self) -> tuple[str, ...]:
        """The host's managers whose grant no longer counts."""
        raise NotImplementedError  # pragma: no cover


@dataclasses.dataclass(frozen=True)
class Grant:
    """A role granted in the portal: to a subject (a person's name), on a server of one instance (a
    server made again under the same name is another), or globally (server "")."""

    person: str
    role: str
    server: str = ""
    instance: str = ""

    @property
    def domain(self) -> str:
        """Its Casbin domain: "<server>:<instance>", "*" for a global one."""
        return f"{self.server}:{self.instance}" if self.server else GLOBAL


@dataclasses.dataclass(frozen=True)
class Person:
    """Who asks, as the rules see them: their name; their subject in the grants (their name, or a
    local account's id and generation: subject); admin, one of ADMIN_GROUPS by the sign-in and
    people.json; player, one of PLAYER_GROUPS by the sign-in (the global player); host_player, one
    by people.json too (the host's managers count for them alone); local, a local account."""

    user: str = ""
    admin: bool = False
    player: bool = False
    host_player: bool = False
    local: bool = False
    subject: str = ""

    @property
    def grantee(self) -> str:
        """Who the grants name: the subject, else the name."""
        return self.subject or self.user


def domain_of(server: Scope) -> str:
    """A server's Casbin domain: its id and instance."""
    return f"{server.id}:{server.instance}"


class Lines(Adapter):  # type: ignore[misc]  # pycasbin's adapter has no type information
    """Casbin's policy from the package's fixed permissions and the policy snapshot (POLICY_FILE),
    each line checked before Casbin sees it (a broken snapshot: Unreadable)."""

    def __init__(self, snapshot: Path | None) -> None:
        self.snapshot = snapshot

    def load_policy(self, model: Any) -> None:
        """Every permission line and grouping line into Casbin's model."""
        for line in (PACKAGE / "rbac_policy.csv").read_text(encoding="utf-8").splitlines():
            found = PERMISSION_LINE.fullmatch(line)
            if found is not None:
                model.model["p"]["p"].policy.append([found.group(1), GLOBAL, found.group(2)])
        if self.snapshot is None:
            return
        raw = read_capped(self.snapshot, SNAPSHOT_MAX)
        for line in (raw or b"").decode("utf-8", "replace").splitlines():
            if not line or line.startswith("#"):
                continue
            found = GRANT_LINE.fullmatch(line)
            if found is None:
                raise Unreadable(f"{self.snapshot} has a line that is no grant")
            model.model["g"]["g"].policy.append([found.group(1), found.group(2), found.group(3)])


def render(grants: list[Grant]) -> str:
    """The grants as the policy snapshot holds them (Casbin's grouping lines alone), sorted."""
    lines = sorted({f"g, {SUBJECT}{grant.person}, {grant.role}, {grant.domain}" for grant in grants})
    head = "# The portal's grants (the view mode writes it from its database; nothing else)."
    return "".join(f"{line}\n" for line in [head, *lines])


class Policy:
    """The rules, over a Casbin enforcer of the fixed model and permissions and the policy snapshot
    (POLICY_FILE; no grants without it), loaded again when the file changes (its inode, size or
    time)."""

    def __init__(self, snapshot: Path | None) -> None:
        self.snapshot = snapshot
        self.lock = threading.Lock()
        self.seen: tuple[int, int, int] | None = None
        self.answers: dict[tuple[str, bool, str], bool] = {}
        self.enforcer: Any = casbin.Enforcer(str(PACKAGE / "rbac_model.conf"), Lines(snapshot))

    def fresh(self) -> Any:
        """The enforcer, its grants loaded again when the snapshot changed (under the lock)."""
        if self.snapshot is not None:
            try:
                found = os.stat(self.snapshot, follow_symlinks=False)
                mark = (found.st_ino, found.st_size, found.st_mtime_ns)
            except FileNotFoundError:
                mark = (0, 0, 0)
            if mark != self.seen:
                self.enforcer.load_policy()
                self.seen = mark
                self.answers.clear()
        return self.enforcer

    def enforce(self, role: str, domain: str, permission: str) -> bool:
        """Casbin's answer for a role (never a person's subject: those are "u:..."), a domain and a
        permission, kept until the policy is loaded again (the permissions are the fixed file's
        for the domain "*", and a role inherits from no grant: an answer is alike for every
        server's domain, and depends on whether the domain is the portal's or a server's alone)."""
        if role not in ROLES:
            return False
        key = (role, domain == GLOBAL, permission)
        with self.lock:
            enforcer = self.fresh()
            if key not in self.answers:
                self.answers[key] = bool(enforcer.enforce(role, domain, permission))
            return self.answers[key]

    def granted(self, person: Person, domain: str) -> set[str]:
        """The roles the grants give the person in a domain (Casbin's grouping)."""
        with self.lock:
            found = self.fresh().get_roles_for_user_in_domain(SUBJECT + person.grantee, domain)
        return {str(role) for role in cast(list[Any], found)}

    def roles_on(self, person: Person, server: Scope) -> frozenset[str]:
        """The person's roles on the server: an admin's alone; else the grants on the server (of its
        instance) and the global ones (not for a local account), the global player (PLAYER_GROUPS),
        the host's manager while a player by people.json and not stale; on a host-managed server
        never owner nor manager."""
        if not person.user:
            return frozenset()
        if person.admin and not person.local:
            return frozenset({ADMIN})
        found = self.granted(person, domain_of(server)) & set(SERVER_ROLES)
        if not person.local:
            found |= self.granted(person, GLOBAL) & set(GLOBAL_ROLES)
            if person.player:
                found.add(PLAYER)
            if person.host_player and person.user in server.managers and person.user not in server.stale_grants:
                found.add(MANAGER)
        if server.host_managed:
            found -= MANAGING_ROLES
        return frozenset(found)

    def local_subject(self, user: str) -> str:
        """A local account's subject as the snapshot names it now ("<id>:<generation>", the one
        generation it holds for an account not disabled), "" for none: the engine's, which has no
        session to carry the generation (the control mode checked that request's session)."""
        with self.lock:
            lines = cast(list[list[str]], self.fresh().get_grouping_policy())
        prefix = f"{SUBJECT}{user}:"
        return next((line[0][len(SUBJECT) :] for line in lines if line[0].startswith(prefix)), "")

    def top_role(self, person: Person, server: Scope) -> str:
        """The person's highest role on the server, "" for none."""
        held = self.roles_on(person, server)
        return next((role for role in ROLES if role in held), "")

    def member(self, person: Person) -> bool:
        """Whether the person may use the portal at all: an admin, a global player, or one with a
        role granted anywhere (a local account: on a server)."""
        if not person.user:
            return False
        if not person.local and (person.admin or person.player):
            return True
        with self.lock:
            lines = cast(list[list[str]], self.fresh().get_filtered_grouping_policy(0, SUBJECT + person.grantee))
        return any(line[2] != GLOBAL or not person.local for line in lines)

    def allowed(self, person: Person, permission: str, server: Scope | None = None) -> bool:
        """Whether the person holds the permission: a global one (GLOBAL_PERMISSIONS, server None)
        by an admin's role, or one on the server (SERVER_PERMISSIONS) by a role they hold there,
        as Casbin's permissions say. An unknown permission, or a server permission without a
        server, is held by nobody."""
        roles: frozenset[str]
        if permission in GLOBAL_PERMISSIONS:
            admin = bool(person.user) and person.admin and not person.local
            roles, domain = (frozenset({ADMIN}) if admin else frozenset[str]()), GLOBAL
        elif permission in SERVER_PERMISSIONS and server is not None:
            roles, domain = self.roles_on(person, server), domain_of(server)
        else:
            return False
        return any(self.enforce(role, domain, permission) for role in roles)

    def may_grant(self, granter: Person, role: str, server: Scope | None, local: bool = False) -> bool:
        """Whether the granter may grant (or revoke) the role on the server (None: globally) to a
        person (local: a local account). Admins: any role but admin (ADMIN_GROUPS alone), owner and
        manager never on a host-managed server, a global one player or viewer and never to a local
        account. A server's owner: manager, moderator, player and viewer there."""
        if role not in SERVER_ROLES or not granter.user:
            return False
        if server is None:
            return role in GLOBAL_ROLES and not local and self.allowed(granter, "roles.manage")
        if role in MANAGING_ROLES and server.host_managed:
            return False
        if ADMIN in self.roles_on(granter, server):
            return True
        return role != OWNER and self.allowed(granter, "server.grants", server)


def valid_subject(subject: str) -> bool:
    """Whether a grant's subject is one the snapshot may hold (a person's name, or a local
    account's "<id>:<generation>")."""
    name, _, generation = subject.partition(":")
    return bool(USER.fullmatch(name)) and (not generation or generation.isdigit()) and len(subject) <= 80
