"""The roles and permissions (policy.py over Casbin's enforcer): the full matrix of every role and
every permission on a self-service and a host-managed server, for a person of the identity
provider and a local account; the fixed policy file against the tables; the hard rules (admins
from the groups alone, host-managed servers admin-only, local accounts never admin nor global); who
may grant what; the snapshot reloaded when it changes; the database (one transaction per change,
the snapshot equal to its grants, its schema); the pages and writers that give and use roles."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import os
import pathlib
import sqlite3
import stat
import urllib.parse
from typing import Any

import pytest
from conftest import (
    with_roles,
    INSTANCES,
    NOW,
    SECRET,
    Portal,
    family,
    handle,
    maintainer,
    make_config,
    modpack,
    routes_of,
    servers_status,
    text,
)

from minecraft_portal import engine, policy, servers, store
from minecraft_portal.app import create_app
from minecraft_portal.config import Config, ConfigError
from minecraft_portal.security import Unreadable, make_token

SELF_SERVICE = servers.Server("creative", INSTANCES["creative"], managers=("milo",))
HOST_MANAGED = servers.Server("main", INSTANCES["main"], host_managed=True, managers=("milo",))
# What each role may do on one server, written out here apart from policy.py's tables (the
# documentation's table: README, Roles and permissions).
EXPECTED: dict[str, set[str]] = {
    "viewer": {"server.view"},
    "player": {"server.view", "server.packs", "server.join", "server.start", "server.stats"},
}
EXPECTED["moderator"] = EXPECTED["player"] | {
    "server.stop",
    "server.restart",
    "server.players",
    "server.backups",
    "server.log",
}
EXPECTED["manager"] = EXPECTED["moderator"] | {
    "server.settings",
    "server.ops",
    "server.mods",
    "server.signups",
    "server.title",
    "server.access",
    "server.console",
    "server.log.share",
}
EXPECTED["owner"] = EXPECTED["manager"] | {
    "server.backups.restore",
    "server.packs.upload",
    "server.import",
    "server.worlds",
    "server.files",
    "server.duplicate",
    "server.tier",
    "server.delete",
    "server.grants",
}
EXPECTED["admin"] = EXPECTED["owner"] | {"server.transfer", "server.backups.final"}


def snapshot_of(tmp_path: pathlib.Path, *grants: policy.Grant) -> pathlib.Path:
    path = tmp_path / "grants.csv"
    path.write_text(policy.render(list(grants)))
    return path


def holder(
    role: str, local: bool, server: servers.Server, tmp_path: pathlib.Path
) -> tuple[policy.Policy, policy.Person]:
    """A person holding the role on the server, as the rules get it: admin by the groups (asked
    for a local account too: it never holds), player globally by the groups or (local) a grant, the
    others by a grant on the server."""
    name = "local.sam-abcdef" if local else "alice"
    if role == "admin":
        return policy.Policy(None), policy.Person(name, admin=True, local=local)
    grant = policy.Grant(name, role, server.id, server.instance)
    return policy.Policy(snapshot_of(tmp_path, grant)), policy.Person(name, local=local)


@pytest.mark.parametrize("local", [False, True], ids=["idp", "local"])
@pytest.mark.parametrize("server", [SELF_SERVICE, HOST_MANAGED], ids=["self-service", "host-managed"])
@pytest.mark.parametrize("role", policy.ROLES)
def test_every_role_and_permission(tmp_path: pathlib.Path, role: str, server: servers.Server, local: bool) -> None:
    rules, person = holder(role, local, server, tmp_path)
    if local and role == "admin":
        wanted: set[str] = set()
    elif server.host_managed and role in ("owner", "manager", "moderator"):
        wanted = set()
    else:
        wanted = EXPECTED[role]
    for permission in sorted(policy.PERMISSIONS):
        scope = None if permission in policy.GLOBAL_PERMISSIONS else server
        should = permission in wanted or (permission in policy.GLOBAL_PERMISSIONS and role == "admin" and not local)
        assert rules.allowed(person, permission, scope) == should, (role, permission)
    assert not rules.allowed(person, "server.unknown", server) and not rules.allowed(person, "server.view")


def test_the_fixed_policy_file_is_the_tables() -> None:
    lines = (policy.PACKAGE / "rbac_policy.csv").read_text().splitlines()
    found = {tuple(line.split(", ")[1:]) for line in lines if line.startswith("p, ")}
    wanted = {(role, perm) for role, perms in policy.ROLE_PERMISSIONS.items() for perm in perms}
    wanted |= {("admin", perm) for perm in policy.GLOBAL_PERMISSIONS}
    assert {(role, perm) for role, domain, perm in found if domain == "*"} == wanted and len(found) == len(wanted)
    assert {role: set(perms) for role, perms in policy.ROLE_PERMISSIONS.items()} == EXPECTED


def test_global_grants_and_the_groups(tmp_path: pathlib.Path) -> None:
    rules = policy.Policy(
        snapshot_of(
            tmp_path,
            policy.Grant("vic", "viewer"),
            policy.Grant("local.kim-abcdef", "player"),
        )
    )
    assert rules.roles_on(policy.Person("vic"), SELF_SERVICE) == {"viewer"} and rules.member(policy.Person("vic"))
    # A local account holds no global role, and is no member by one.
    local = policy.Person("local.kim-abcdef", local=True)
    assert rules.roles_on(local, SELF_SERVICE) == set() and not rules.member(local)
    # PLAYER_GROUPS: a player everywhere; the host's managers while players by people.json, not stale.
    assert rules.roles_on(policy.Person("bob", player=True), HOST_MANAGED) == {"player"}
    milo = policy.Person("milo", player=True, host_player=True)
    assert rules.roles_on(milo, SELF_SERVICE) == {"player", "manager"}
    assert rules.roles_on(milo, HOST_MANAGED) == {"player"}
    assert rules.roles_on(dataclasses.replace(milo, host_player=False), SELF_SERVICE) == {"player"}
    stale = dataclasses.replace(SELF_SERVICE, stale_grants=("milo",))
    assert rules.roles_on(milo, stale) == {"player"}
    assert not rules.member(policy.Person("")) and not rules.member(policy.Person("eve"))


def test_a_grant_counts_for_its_servers_instance_alone(tmp_path: pathlib.Path) -> None:
    rules = policy.Policy(snapshot_of(tmp_path, policy.Grant("ann", "owner", "creative", "0" * 32)))
    again = dataclasses.replace(SELF_SERVICE, instance="0" * 32)
    assert rules.allowed(policy.Person("ann"), "server.delete", again)
    assert not rules.allowed(policy.Person("ann"), "server.view", SELF_SERVICE)


@pytest.mark.parametrize("local", [False, True])
def test_who_may_grant_what(tmp_path: pathlib.Path, local: bool) -> None:
    admin = policy.Person("oscar", admin=True)
    rules = policy.Policy(snapshot_of(tmp_path, policy.Grant("ann", "owner", "creative", INSTANCES["creative"])))
    owner, nobody = policy.Person("ann"), policy.Person("bob", player=True)
    for role in policy.SERVER_ROLES:
        assert rules.may_grant(admin, role, SELF_SERVICE, local)
        assert rules.may_grant(admin, role, HOST_MANAGED, local) == (role in ("player", "viewer"))
        assert rules.may_grant(owner, role, SELF_SERVICE, local) == (role != "owner")
        assert not rules.may_grant(owner, role, HOST_MANAGED, local) and not rules.may_grant(nobody, role, SELF_SERVICE)
        assert rules.may_grant(admin, role, None, local) == (role in ("player", "viewer") and not local)
        assert not rules.may_grant(owner, role, None, local)
    assert not rules.may_grant(admin, "admin", SELF_SERVICE) and not rules.may_grant(admin, "admin", None)


def test_the_snapshot_is_loaded_again_when_it_changes(tmp_path: pathlib.Path) -> None:
    path = snapshot_of(tmp_path)
    rules = policy.Policy(path)
    ann = policy.Person("ann")
    assert not rules.allowed(ann, "server.view", SELF_SERVICE)
    store.write_snapshot(path, [policy.Grant("ann", "viewer", "creative", INSTANCES["creative"])])
    assert rules.allowed(ann, "server.view", SELF_SERVICE)
    path.unlink()
    assert not rules.allowed(ann, "server.view", SELF_SERVICE)
    path.write_text("g, ann, admin, *\n")
    with pytest.raises(Unreadable):
        rules.allowed(ann, "server.view", SELF_SERVICE)
    os.symlink(tmp_path / "elsewhere", tmp_path / "link.csv")
    with pytest.raises(Unreadable):
        policy.Policy(tmp_path / "link.csv")


# The database and its snapshot.


def test_the_database_keeps_grants_and_the_snapshot_equals_them(tmp_path: pathlib.Path) -> None:
    database = store.Store(tmp_path / "portal.sqlite", tmp_path / "grants.csv")
    assert stat.S_IMODE(os.stat(tmp_path / "portal.sqlite").st_mode) == 0o640
    assert (tmp_path / "grants.csv").read_text() == policy.render([])
    grant = policy.Grant("ann", "manager", "creative", INSTANCES["creative"])
    database.grant(grant, "oscar", NOW)
    database.grant(policy.Grant("vic", "viewer"), "oscar", NOW)
    with pytest.raises(store.StoreRefused, match="role_held"):
        database.grant(grant, "oscar", NOW)
    for broken in (
        policy.Grant("a b", "viewer"),
        policy.Grant("ann", "owner"),
        policy.Grant("ann", "admin", "creative", INSTANCES["creative"]),
        policy.Grant("ann", "viewer", "Creative", INSTANCES["creative"]),
    ):
        with pytest.raises(store.StoreRefused, match="person_unknown"):
            database.grant(broken, "oscar", NOW)
    grants = [found for found, _, _ in database.grants()]
    assert set(grants) == {grant, policy.Grant("vic", "viewer")}
    assert (tmp_path / "grants.csv").read_text() == policy.render(grants)
    assert stat.S_IMODE(os.stat(tmp_path / "grants.csv").st_mode) == 0o640
    database.revoke(grant)
    with pytest.raises(store.StoreRefused, match="role_unknown"):
        database.revoke(grant)
    assert (tmp_path / "grants.csv").read_text() == policy.render([policy.Grant("vic", "viewer")])
    # Opened again: the same grants, the schema's version.
    again = store.Store(tmp_path / "portal.sqlite", tmp_path / "grants.csv")
    assert [found for found, _, _ in again.grants()] == [policy.Grant("vic", "viewer")]
    with sqlite3.connect(tmp_path / "portal.sqlite") as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == store.SCHEMA


def test_a_failed_change_leaves_nothing_half_done(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    database = store.Store(tmp_path / "portal.sqlite", tmp_path / "grants.csv")
    database.grant(policy.Grant("vic", "viewer"), "oscar", NOW)
    before = (tmp_path / "grants.csv").read_text()

    def broken(path: pathlib.Path, grants: list[policy.Grant]) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(store, "write_snapshot", broken)
    with pytest.raises(OSError):
        database.grant(policy.Grant("ann", "player"), "oscar", NOW)
    monkeypatch.undo()
    assert [found for found, _, _ in database.grants()] == [policy.Grant("vic", "viewer")]
    assert (tmp_path / "grants.csv").read_text() == before

    def fails(db: sqlite3.Connection) -> None:
        db.execute("INSERT INTO grants VALUES ('ann', 'player', '', '', 'oscar', 0)")
        raise RuntimeError("after the write")

    with pytest.raises(RuntimeError):
        database.change(fails)
    assert [found for found, _, _ in database.grants()] == [policy.Grant("vic", "viewer")]
    assert (tmp_path / "grants.csv").read_text() == before
    assert not [path for path in tmp_path.iterdir() if path.name.startswith(".grants.csv.")]


def test_a_newer_schema_is_refused(tmp_path: pathlib.Path) -> None:
    with sqlite3.connect(tmp_path / "portal.sqlite") as db:
        db.execute(f"PRAGMA user_version = {store.SCHEMA + 1}")
    with pytest.raises(sqlite3.DatabaseError, match="newer schema"):
        store.Store(tmp_path / "portal.sqlite", tmp_path / "grants.csv")


def test_the_settings(tmp_path: pathlib.Path) -> None:
    (tmp_path / "secret").write_text("s" * 40)
    (tmp_path / "db").mkdir()
    (tmp_path / "policy").mkdir()
    base = {"SECRET_FILE": str(tmp_path / "secret"), "POLICY_FILE": str(tmp_path / "policy" / "grants.csv")}
    db = {"PORTAL_DB": str(tmp_path / "db" / "portal.sqlite")}
    config = Config.from_env(base | db)
    assert config.portal_db == tmp_path / "db" / "portal.sqlite" and config.policy_file is not None
    assert Config.from_env(base | {"MODE": "control"}).portal_db is None
    for environ, wanted in (
        (base | db | {"MODE": "control"}, "view mode's alone"),
        (db | {"SECRET_FILE": base["SECRET_FILE"]}, "needs POLICY_FILE"),
        (base | {"PORTAL_DB": str(tmp_path / "nowhere" / "x")}, "PORTAL_DB"),
        (base | {"POLICY_FILE": str(tmp_path / "nowhere" / "x")}, "POLICY_FILE"),
    ):
        with pytest.raises(ConfigError, match=wanted):
            Config.from_env(environ)


# The pages and writers.


@pytest.fixture(name="granting")
def fixture_granting(site: Portal) -> Portal:
    """The site with the portal's database in view and the snapshot in every mode."""
    with_roles(site)
    return site


def role_form(site: Portal, path: str, user: str, groups: str, **fields: str) -> Any:
    form = {"token": make_token(SECRET, "roles", user, NOW)} | fields
    headers = {"remote-user": user, "remote-groups": groups, "host": "mc.example.org"}
    headers |= {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin"}
    return handle(site.view, "POST", path, headers, urllib.parse.urlencode(form).encode())


def test_an_admin_makes_an_owner_who_grants_a_manager_every_writer_follows(granting: Portal) -> None:
    site = granting
    creative = {"server": "creative", "instance": INSTANCES["creative"]}
    answer = role_form(site, "/roles/grant", "oscar", "family,maintainers", person="alice", role="owner", **creative)
    assert answer.headers["location"] == "/s/creative/access?m=role_granted"
    # alice (a player by the groups, owner by the grant) sees the access page and gives roles there.
    shown = text(site.get("/s/creative/access", family()))
    assert 'action="/roles/grant"' in shown and '<option value="owner">' not in shown
    assert '<option value="manager">manager</option>' in shown and "given by oscar" in shown
    answer = role_form(site, "/roles/grant", "alice", "family", person="milo", role="viewer", **creative)
    assert answer.headers["location"] == "/s/creative/access?m=role_granted"
    answer = role_form(site, "/roles/grant", "alice", "family", person="milo", role="owner", **creative)
    assert answer.headers["location"] == "/s/creative/access?m=role_refused"
    # The owner's rights reach the writers by the snapshot: a deletion, a tier, a restore.
    deletion = site.post("/servers/delete", family(), server="creative", confirm="creative")
    assert deletion.headers["location"].startswith("/servers?m=delete_asked")
    assert site.post("/servers/delete", family(), server="main", confirm="main").status == 403
    # Taken back: at once everywhere.
    answer = role_form(site, "/roles/revoke", "oscar", "family,maintainers", person="alice", role="owner", **creative)
    assert answer.headers["location"] == "/s/creative/access?m=role_revoked"
    assert site.get("/s/creative/access", family()).status == 403
    assert site.post("/servers/tier", family(), server="creative", tier="medium").status == 403


def test_no_owner_or_manager_on_a_host_managed_server(granting: Portal) -> None:
    site = granting
    main = {"server": "main", "instance": INSTANCES["main"]}
    for role in ("owner", "manager"):
        answer = role_form(site, "/roles/grant", "oscar", "family,maintainers", person="alice", role=role, **main)
        assert answer.headers["location"] == "/s/main/access?m=role_refused"
    answer = role_form(site, "/roles/grant", "oscar", "family,maintainers", person="alice", role="viewer", **main)
    assert answer.headers["location"] == "/s/main/access?m=role_granted"
    # A grant written there by hand counts for nothing.
    store.write_snapshot(
        site.root / "policy" / "grants.csv", [policy.Grant("alice", "owner", "main", INSTANCES["main"])]
    )
    assert site.post("/server/stop", family(), server="main").status == 403


def test_a_viewer_sees_the_status_alone(granting: Portal) -> None:
    site = granting
    database = routes_of(site.view).database
    assert database is not None
    database.grant(policy.Grant("vic", "viewer", "creative", INSTANCES["creative"]), "oscar", NOW)
    viewer = {"remote-user": "vic", "remote-groups": "guests", "host": "mc.example.org"}
    assert site.get("/s/creative/", viewer).status == 200
    shown = text(site.get("/servers", viewer))
    assert "/s/creative/" in shown and '<a href="/s/main/">' not in shown and "you may look" in shown
    for path in ("/s/creative/packs", "/s/creative/join", "/s/creative/backups", "/s/main/"):
        assert site.get(path, viewer).status == 403, path
    assert site.post("/server/start", viewer, server="creative").status == 403
    # Nor the modpacks' downloads, nor the mods' list (server.packs: a player's), as the pages.
    (site.root / "packs" / "creative" / "Old 1.0.mrpack").write_bytes(modpack())
    assert site.get("/s/creative/packs/Old%201.0.mrpack", viewer).status == 403
    assert site.get("/s/creative/packs/Old%201.0.mrpack", family()).status == 200
    (site.root / "mods" / "creative").mkdir(parents=True)
    extra: dict[str, Any] = {"policy_file": site.root / "policy" / "grants.csv", "mods_dir": site.root / "mods"}
    site.view = create_app(make_config(site.root, "view", portal_db=site.root / "db" / "portal.sqlite", **extra))
    servers_status(site.root, creative={"mods": {"loader": "fabric", "minecraft": "1.21.5"}})
    assert site.get("/s/creative/mods", viewer).status == 403
    assert site.get("/s/creative/mods", family()).status == 200


def test_global_roles_on_the_roles_page(granting: Portal) -> None:
    site = granting
    shown = text(site.get("/roles", maintainer()))
    assert 'action="/roles/grant"' in shown and '<option value="viewer">viewer</option>' in shown
    answer = role_form(site, "/roles/grant", "oscar", "family,maintainers", server="", person="alice", role="player")
    assert answer.headers["location"] == "/roles?m=role_granted"
    answer = role_form(site, "/roles/grant", "oscar", "family,maintainers", server="", person="alice", role="owner")
    assert answer.headers["location"] == "/roles?m=role_refused"
    answer = role_form(site, "/roles/grant", "oscar", "family,maintainers", server="", person="nobody", role="viewer")
    assert answer.headers["location"] == "/roles?m=person_unknown"
    assert site.get("/roles", family()).status == 403
    answer = role_form(site, "/roles/grant", "alice", "family", server="", person="milo", role="viewer")
    assert answer.headers["location"] == "/roles?m=role_refused"
    answer = role_form(
        site, "/roles/grant", "oscar", "family,maintainers", token="1.x", server="", person="milo", role="viewer"
    )
    assert answer.headers["location"] == "/roles?m=token"


def test_without_the_database_nothing_is_granted_in_the_portal(site: Portal) -> None:
    answer = role_form(site, "/roles/grant", "oscar", "family,maintainers", server="", person="alice", role="player")
    assert answer.headers["location"] == "/roles?m=roles_off"
    assert "Roles are given on this portal by the sign-in" in text(site.get("/roles", maintainer()))
    assert 'action="/roles/grant"' not in text(site.get("/s/creative/access", maintainer()))
    # The host's grants still go to the host, as before.
    assert 'action="/servers/grant"' in text(site.get("/s/creative/access", maintainer()))


def test_the_engine_asks_the_same_rules(tmp_path: pathlib.Path) -> None:
    snapshot = snapshot_of(tmp_path, policy.Grant("ann", "owner", "creative", INSTANCES["creative"]))
    config = make_config(tmp_path, "engine", policy_file=snapshot)
    worker = engine.Engine(config, runtime=None, clock=lambda: NOW)  # type: ignore[arg-type]
    entry: dict[str, Any] = {"instance": INSTANCES["creative"], "managers": ["milo"]}
    people = {"ann": servers.Person(), "milo": servers.Person(frozenset({"family"}))}
    assert worker.may(people, "ann", "creative", entry, "stop") and worker.may(
        people, "milo", "creative", entry, "stop"
    )
    assert not worker.may(people, "eve", "creative", entry, "stop") and not worker.may(
        None, "ann", "creative", entry, "stop"
    )
    assert worker.policy.allowed(worker.person(people, "ann"), "server.delete", worker.scope("creative", entry))


# The review's cases.


def test_a_person_named_like_a_role_stands_for_nobody_else(tmp_path: pathlib.Path) -> None:
    rules = policy.Policy(snapshot_of(tmp_path, policy.Grant("viewer", "owner", "creative", INSTANCES["creative"])))
    other = tmp_path / "other"
    other.mkdir()
    vic = policy.Policy(snapshot_of(other, policy.Grant("vic", "viewer", "creative", INSTANCES["creative"])))
    assert rules.allowed(policy.Person("viewer"), "server.delete", SELF_SERVICE)
    assert not vic.allowed(policy.Person("vic"), "server.delete", SELF_SERVICE)
    merged = policy.Policy(
        snapshot_of(
            tmp_path,
            policy.Grant("viewer", "owner", "creative", INSTANCES["creative"]),
            policy.Grant("vic", "viewer", "creative", INSTANCES["creative"]),
        )
    )
    assert not merged.allowed(policy.Person("vic"), "server.delete", SELF_SERVICE)
    assert not merged.allowed(policy.Person("vic"), "server.view", HOST_MANAGED)
    assert not merged.enforce("u:viewer", "creative:" + INSTANCES["creative"], "server.delete")


def test_the_snapshot_never_grants_before_the_commit(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    database = store.Store(tmp_path / "portal.sqlite", tmp_path / "grants.csv")
    seen: list[list[policy.Grant]] = []
    original = store.write_snapshot

    def recording(path: pathlib.Path, grants: list[policy.Grant]) -> None:
        seen.append(sorted(grants, key=str))
        original(path, grants)

    monkeypatch.setattr(store, "write_snapshot", recording)
    ann, vic = policy.Grant("ann", "player"), policy.Grant("vic", "viewer")
    database.grant(vic, "oscar", NOW)
    database.grant(ann, "oscar", NOW)
    assert seen[-2] == [vic] and seen[-1] == sorted([ann, vic], key=str)
    database.revoke(ann)
    assert seen[-2] == [vic] and seen[-1] == [vic]


def test_a_granters_right_is_checked_again_in_the_transaction(granting: Portal) -> None:
    site = granting
    database = routes_of(site.view).database
    assert database is not None
    owner = policy.Grant("alice", "owner", "creative", INSTANCES["creative"])
    database.grant(owner, "oscar", NOW)
    target = policy.Grant("milo", "viewer", "creative", INSTANCES["creative"])
    with pytest.raises(store.StoreRefused, match="role_refused"):
        database.grant(target, "alice", NOW, lambda db: store.Store.holds(db, found=target))
    database.grant(target, "alice", NOW, lambda db: store.Store.holds(db, found=owner))
    database.revoke(owner)
    with pytest.raises(store.StoreRefused, match="role_refused"):
        database.revoke(target, lambda db: store.Store.holds(db, found=owner))


def test_progress_tells_of_the_servers_one_may_see_alone(granting: Portal) -> None:
    site = granting
    database = routes_of(site.view).database
    assert database is not None
    database.grant(policy.Grant("vic", "viewer", "creative", INSTANCES["creative"]), "oscar", NOW)
    viewer = {"remote-user": "vic", "remote-groups": "guests", "host": "mc.example.org"}
    shown = text(site.get("/progress", viewer))
    assert "server-creative" in shown and "server-main" not in shown
