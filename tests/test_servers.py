"""Several servers (the host's servers-status, the role's people.json): every workflow with two
server ids (main and creative), each in its own folders and never in the other's; the roles per
server (owner, managers, maintainers, the whitelisted players' start); the instance on every
form and request; the addresses of before; the read-only portal (READ_ONLY, a stale or missing
status) and a status of another contract version."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import json
import pathlib
from typing import Any

import pytest
from conftest import (
    CONTROL_PATHS,
    INSTANCES,
    NOW,
    PEOPLE,
    Portal,
    family,
    handle,
    maintainer,
    modpack,
    people,
    routes_of,
    servers_status,
    stranger,
    text,
    world_zip,
)
from flask import Flask

from minecraft_portal import app as portal
from minecraft_portal import servers
from minecraft_portal.imports import stamp

STAMP = stamp(NOW)
SERVERS = ("main", "creative")


def control_status(site: Portal, **entries: dict[str, Any]) -> None:
    """The host's control status: each server (sleeping unless given) with its entry's changes."""
    content: dict[str, Any] = {"servers": {}}
    for server in SERVERS:
        content["servers"][server] = {"server": {"state": "sleeping", "players": [], "updated": STAMP}}
    for server, changes in entries.items():
        content["servers"][server] = content["servers"].get(server, {}) | changes
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))


def control_requests(site: Portal) -> list[dict[str, Any]]:
    return [json.loads(path.read_text()) for path in sorted((site.root / "control").glob("*.json"))]


def page(site: Portal, target: str, headers: dict[str, str]) -> str:
    response = site.get(target, headers)
    assert response.status == 200, (target, response.status)
    return text(response)


def approve_self(site: Portal, server: str, user: str, name: str) -> None:
    """A person's own sign-up on a server, approved by a maintainer."""
    assert site.post("/join", family(user), server=server, name=name, kind="self").status == 303
    [state] = [s for s in site.states(server) if s["name"] == name]
    site.post("/join/decide", maintainer(), server=server, id=state["id"], name=name, action="approve")


# The servers page and the header.


def test_the_servers_page_lists_every_server_with_its_address_owner_and_role(site: Portal) -> None:
    online = {"state": "online", "players": ["Alex_1"], "max_players": 8, "updated": STAMP}
    control_status(site, main={"server": online})
    shown = page(site, "/servers", family("maciej"))
    assert "1 of 8 players online" in shown and '<span class="xp x1" aria-hidden="true">' in shown
    assert shown.index("Minecraft") < shown.index("Creative")
    assert '<a href="/s/main/">Minecraft</a>' in shown and '<a href="/s/creative/">Creative</a>' in shown
    assert '<code class="addr">creative.minecraft.example.org</code>' in shown and "Owner: dawid" in shown
    assert "you manage it" in shown and "you play" in shown and ">online<" in shown
    assert '<section class="card server-card is-online"' in shown
    assert "you own it" in page(site, "/servers", maintainer())
    assert site.get("/servers", stranger()).status == 403


def test_the_header_switches_between_the_servers_and_names_the_one_shown(site: Portal) -> None:
    shown = page(site, "/s/creative/packs", family())
    assert '<form class="switch" method="get" action="/s">' in shown
    assert '<option value="creative" selected>Creative</option>' in shown
    assert '<strong>Creative</strong><code class="addr">creative.minecraft.example.org</code>' in shown
    assert "<title>Modpack · Creative</title>" in shown
    assert site.get("/s?id=creative", family()).headers["location"] == "/s/creative/"
    assert site.get("/s?id=../etc", family()).headers["location"] == "/servers"
    servers_status(site.root, creative=None)
    assert 'class="switch"' not in page(site, "/s/main/packs", family())
    assert site.get("/s/creative/packs", family()).status == 404


def test_each_server_links_its_own_pages_and_shows_its_owner_and_managers(site: Portal) -> None:
    shown = page(site, "/s/creative/", family("maciej"))
    for href in ("/s/creative/", "/s/creative/packs", "/s/creative/join", "/s/creative/backups"):
        assert f'href="{href}"' in shown
    assert 'href="/s/creative/import"' not in shown
    assert "<dt>Owner</dt><dd>dawid</dd>" in shown and "<dt>Managers</dt><dd>maciej</dd>" in shown
    assert 'href="/s/main/backups"' not in page(site, "/s/main/", family("maciej"))


# Every workflow on both servers, each in its own folders.


@pytest.mark.parametrize("server", SERVERS)
def test_packs_are_uploaded_listed_downloaded_and_deleted_per_server(site: Portal, server: str) -> None:
    other = site.folder("packs", "creative" if server == "main" else "main")
    response = site.upload(maintainer(), "Family.mrpack", modpack(), server=server)
    assert response.headers["location"] == f"/s/{server}/packs?m=uploaded"
    assert (site.folder("packs", server) / "Family.mrpack").exists() and not list(other.iterdir())
    (site.folder("packs", server) / "CURRENT.txt").write_text("The server has no modpack yet")
    shown = page(site, f"/s/{server}/packs", maintainer())
    assert f'href="/s/{server}/packs/Family.mrpack"' in shown
    assert f'action="/packs/upload?server={server}&amp;instance={INSTANCES[server]}"' in shown
    assert f'<input type="hidden" name="server" value="{server}">' in shown
    assert site.get(f"/s/{server}/packs/Family.mrpack", family()).status == 200
    response = site.post("/packs/delete", maintainer(), server=server, name="Family.mrpack")
    assert response.headers["location"] == f"/s/{server}/packs?m=deleted"
    assert not (site.folder("packs", server) / "Family.mrpack").exists()


@pytest.mark.parametrize("server", SERVERS)
def test_sign_ups_and_decisions_are_per_server_with_the_instance(site: Portal, server: str) -> None:
    response = site.post("/join", family(), server=server, name="Bob_1", kind="self")
    assert response.headers["location"] == f"/s/{server}/join?m=requested"
    [entry] = json.loads((site.folder("requests", server) / "requests.json").read_text())
    assert entry["instance"] == INSTANCES[server] and entry["requested_by"] == "anna"
    other = "creative" if server == "main" else "main"
    assert not (site.folder("requests", other) / "requests.json").exists()
    shown = page(site, f"/s/{server}/join", maintainer())
    assert 'action="/join/decide"' in shown and f'name="instance" value="{INSTANCES[server]}"' in shown
    site.post("/join/decide", maintainer(), server=server, id=entry["id"], name="Bob_1", action="approve")
    [decision] = json.loads((site.folder("decisions", server) / "decisions.json").read_text())
    assert decision["instance"] == INSTANCES[server] and decision["action"] == "approve"
    # The same name on the other server is its own sign-up.
    assert site.post("/join", family(), server=other, name="Bob_1", kind="self").status == 303


@pytest.mark.parametrize("server", SERVERS)
def test_imports_are_per_server_with_the_server_and_instance(site: Portal, server: str) -> None:
    response = site.import_upload(maintainer(), "w.zip", world_zip(), server=server)
    assert response.headers["location"] == f"/s/{server}/import?m=import_uploaded"
    [request] = [json.loads(p.read_text()) for p in site.folder("imports", server).glob("*.json")]
    assert (request["server"], request["instance"]) == (server, INSTANCES[server])
    other = "creative" if server == "main" else "main"
    assert not list(site.folder("imports", other).iterdir())
    shown = page(site, f"/s/{server}/import", maintainer())
    assert f'action="/import/upload?server={server}&amp;instance={INSTANCES[server]}"' in shown
    response = site.post("/import/cancel", maintainer(), server=server, id=request["id"])
    assert response.headers["location"] == f"/s/{server}/import?m=import_cancelled"
    assert (site.folder("imports", server) / f"{request['id']}.cancel").exists()


@pytest.mark.parametrize("server", SERVERS)
def test_control_requests_name_their_server_and_instance(site: Portal, server: str) -> None:
    control_status(site)
    response = site.post("/server/start", maintainer(), server=server)
    assert response.headers["location"] == f"/s/{server}/?m=start_asked"
    response = site.post("/backups/create", maintainer(), server=server)
    assert response.headers["location"] == f"/s/{server}/backups?m=backup_asked"
    assert sorted((r["server"], r["instance"], r["action"]) for r in control_requests(site)) == [
        (server, INSTANCES[server], "backup"),
        (server, INSTANCES[server], "start"),
    ]


@pytest.mark.parametrize("server", SERVERS)
def test_backups_are_listed_and_downloaded_per_server(site: Portal, server: str) -> None:
    (site.folder("backups", server) / "2026-12-13T100000Z-manual.tar.gz").write_bytes(b"\x1f\x8b")
    shown = page(site, f"/s/{server}/backups", maintainer())
    assert f'href="/s/{server}/backups/2026-12-13T100000Z-manual.tar.gz"' in shown
    assert site.get(f"/s/{server}/backups/2026-12-13T100000Z-manual.tar.gz", maintainer()).status == 200
    other = "creative" if server == "main" else "main"
    assert site.get(f"/s/{other}/backups/2026-12-13T100000Z-manual.tar.gz", maintainer()).status == 404


def test_each_servers_status_is_its_own_and_another_instances_is_not_shown(site: Portal) -> None:
    control_status(
        site,
        main={"server": {"state": "online", "players": ["Alex_1"], "max_players": 9, "updated": STAMP}},
        creative={"instance": "f" * 32, "server": {"state": "online", "players": [], "updated": STAMP}},
    )
    shown = page(site, "/s/main/", family())
    assert "1 of 9 players online" in shown and "</span>Alex_1</li>" in shown
    # The entry of an older creative (deleted, made again): not known.
    assert "not known" in page(site, "/s/creative/", family())


def test_the_server_that_runs_is_named_on_the_others_page(site: Portal) -> None:
    content = servers_status(site.root)
    content["running"] = {"server": "main", "instance": INSTANCES["main"]}
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))
    assert "Minecraft runs now; one server runs at a time." in page(site, "/s/creative/", family())
    assert "runs now" not in page(site, "/s/main/", family())


# Roles per server.


def test_a_manager_runs_their_server_and_no_other(site: Portal) -> None:
    control_status(site, creative={"server": {"state": "online", "players": ["Alex_1"], "updated": STAMP}})
    shown = page(site, "/s/creative/", family("maciej"))
    for action in ("/server/stop", "/server/restart", "/server/players", "/server/settings"):
        assert f'action="{action}"' in shown
    assert 'action="/server/stop"' not in page(site, "/s/main/", family("maciej"))
    response = site.post("/server/stop", family("maciej"), server="creative")
    assert response.headers["location"] == "/s/creative/?m=stop_asked"
    assert site.post("/server/stop", family("maciej"), server="main").status == 403
    assert (
        site.post("/server/players", family("maciej"), server="creative", action="kick", player="Alex_1").status == 303
    )
    assert [r["server"] for r in control_requests(site)] == ["creative", "creative"]


def test_a_manager_decides_their_servers_sign_ups_alone(site: Portal) -> None:
    for server in SERVERS:
        site.post("/join", family(), server=server, name="Bob_1", kind="self")
    shown = page(site, "/s/creative/join", family("maciej"))
    assert 'action="/join/decide"' in shown and "Bob_1" in shown
    assert 'action="/join/decide"' not in page(site, "/s/main/join", family("maciej"))
    [creative] = site.states("creative")
    response = site.post(
        "/join/decide", family("maciej"), server="creative", id=creative["id"], name="Bob_1", action="approve"
    )
    assert response.headers["location"] == "/s/creative/join?m=decided"
    [main] = site.states("main")
    assert (
        site.post("/join/decide", family("maciej"), server="main", id=main["id"], name="Bob_1", action="approve").status
        == 403
    )
    assert [s["status"] for s in site.states("main")] == ["pending"]


def test_a_manager_neither_uploads_packs_nor_imports(site: Portal) -> None:
    assert site.upload(family("maciej"), "Family.mrpack", modpack(), server="creative").status == 403
    assert site.import_upload(family("maciej"), "w.zip", world_zip(), server="creative").status == 403
    assert site.get("/s/creative/import", family("maciej")).status == 403
    assert 'action="/packs/upload' not in page(site, "/s/creative/packs", family("maciej"))


def test_a_manager_sees_and_restores_backups_but_not_a_final_one(site: Portal) -> None:
    folder = site.folder("backups", "creative")
    (folder / "2026-12-13T100000Z-manual.tar.gz").write_bytes(b"\x1f\x8b")
    (folder / "2026-12-14T090000Z-final.tar.gz").write_bytes(b"\x1f\x8b")
    shown = page(site, "/s/creative/backups", family("maciej"))
    assert "2026-12-13T100000Z-manual.tar.gz" in shown and "final" not in shown
    assert site.get("/s/creative/backups/2026-12-14T090000Z-final.tar.gz", family("maciej")).status == 404
    assert "the last before a deletion" in page(site, "/s/creative/backups", maintainer())
    assert site.get("/s/creative/backups/2026-12-14T090000Z-final.tar.gz", maintainer()).status == 200
    final = "2026-12-14T090000Z-final.tar.gz"
    response = site.post("/backups/restore", family("maciej"), server="creative", backup=final)
    assert response.headers["location"] == "/s/creative/backups?m=backup_final"
    response = site.post(
        "/backups/restore", family("maciej"), server="creative", backup="2026-12-13T100000Z-manual.tar.gz"
    )
    assert response.headers["location"] == "/s/creative/backups?m=restore_asked"
    assert site.post("/backups/restore", maintainer(), server="creative", backup=final).status == 303
    assert site.get("/s/main/backups", family("maciej")).status == 403
    assert "managers and the maintainers" in text(site.get("/s/main/backups", family("maciej")))


def test_a_grant_stops_when_its_holder_leaves_the_family_or_the_host_flags_it(site: Portal) -> None:
    people(site.root, PEOPLE | {"maciej": {"groups": []}})
    assert site.post("/server/stop", family("maciej"), server="creative").status == 403
    people(site.root)
    servers_status(site.root, creative={"stale_grants": ["maciej"]})
    assert site.post("/server/stop", family("maciej"), server="creative").status == 403
    servers_status(site.root)
    assert site.post("/server/stop", family("maciej"), server="creative").status == 303
    # The proxy's groups count first: no family, no grant.
    headers = family("maciej") | {"remote-groups": "guests"}
    assert site.post("/server/stop", headers, server="creative").status == 403


def test_without_people_json_the_proxys_groups_decide(site: Portal) -> None:
    (site.root / "people" / "people.json").unlink()
    assert site.post("/server/stop", family("maciej"), server="creative").status == 303
    assert "<dt>Owner</dt><dd>dawid</dd>" in page(site, "/s/main/", family())


def test_an_owner_no_longer_a_maintainer_is_no_owner(site: Portal) -> None:
    people(site.root, PEOPLE | {"dawid": {"groups": ["family"]}})
    assert "<dt>Owner</dt><dd>none: any maintainer</dd>" in page(site, "/s/main/", family())
    assert "you are a maintainer" in page(site, "/s/main/", maintainer())


# Owner decision 4: who may start a server.


def test_only_a_servers_whitelisted_players_its_managers_and_the_maintainers_start_it(site: Portal) -> None:
    control_status(site)
    # anna's Minecraft name is the inventory's (main's alone): main yes, creative not yet.
    assert 'action="/server/start"' in page(site, "/s/main/", family())
    shown = page(site, "/s/creative/", family())
    assert 'action="/server/start"' not in shown and 'ask on its <a href="/s/creative/join">Join</a> page' in shown
    response = site.post("/server/start", family(), server="creative")
    assert response.headers["location"] == "/s/creative/?m=start_whitelist"
    assert not control_requests(site)
    # Her own sign-up approved there: she starts it.
    approve_self(site, "creative", "anna", "Anna_C")
    assert site.post("/server/start", family(), server="creative").headers["location"] == "/s/creative/?m=start_asked"
    # Its manager and a maintainer, without a sign-up.
    control_status(site)
    for headers, server in ((family("maciej"), "creative"), (maintainer(), "main")):
        assert 'action="/server/start"' in page(site, f"/s/{server}/", headers)


def test_a_friends_sign_up_or_a_removed_one_lets_nobody_start(site: Portal) -> None:
    control_status(site)
    site.post("/join", family("lena"), server="creative", name="Friend_1", kind="friend")
    [state] = site.states("creative")
    site.post("/join/decide", maintainer(), server="creative", id=state["id"], name="Friend_1", action="approve")
    assert site.post("/server/start", family("lena"), server="creative").headers["location"].endswith("start_whitelist")
    approve_self(site, "creative", "lena", "Lena_1")
    [own] = [s for s in site.states("creative") if s["name"] == "Lena_1"]
    site.post("/join/decide", maintainer(), server="creative", id=own["id"], name="Lena_1", action="remove")
    assert site.post("/server/start", family("lena"), server="creative").headers["location"].endswith("start_whitelist")


def test_a_minecraft_name_of_people_json_approved_on_a_server_lets_its_person_start_it(site: Portal) -> None:
    control_status(site)
    people(site.root, PEOPLE | {"lena": {"groups": ["family"], "minecraft": ["Lena_1"]}})
    site.post("/join", family("anna"), server="creative", name="Lena_1", kind="friend")
    [state] = site.states("creative")
    site.post("/join/decide", maintainer(), server="creative", id=state["id"], name="Lena_1", action="approve")
    assert site.post("/server/start", family("lena"), server="creative").headers["location"].endswith("start_asked")


def test_the_inventorys_names_are_mains_alone(site: Portal) -> None:
    assert site.post("/join", family(), server="main", name="Steve", kind="self").headers["location"].endswith("taken")
    assert (
        site.post("/join", family(), server="creative", name="Steve", kind="self")
        .headers["location"]
        .endswith("requested")
    )


# The instance, and a server not active.


@pytest.mark.parametrize("path", [*CONTROL_PATHS, "/join"])
def test_a_form_for_an_older_instance_changes_nothing(site: Portal, path: str) -> None:
    control_status(site)
    response = site.post(path, maintainer(), server="creative", instance="a" * 32, name="Bob_1")
    assert response.headers["location"].endswith("?m=stale_instance")
    assert response.headers["location"].startswith("/s/creative/")
    assert not control_requests(site) and not site.states("creative")


def test_an_upload_for_an_older_instance_is_refused_before_its_body(site: Portal) -> None:
    servers_status(site.root, creative={"instance": "b" * 32})
    response = site.upload(maintainer(), "Family.mrpack", modpack(), server="creative")
    assert response.headers["location"] == "/s/creative/packs?m=stale_instance"
    assert not list(site.folder("packs", "creative").iterdir())
    response = site.import_upload(maintainer(), "w.zip", world_zip(), server="nowhere")
    assert response.headers["location"] == "/servers?m=server_unknown"


@pytest.mark.parametrize("state", ["creating", "deleting", "failed"])
def test_a_server_not_active_shows_why_and_takes_no_request(site: Portal, state: str) -> None:
    servers_status(site.root, creative={"state": state})
    control_status(site)
    shown = page(site, "/s/creative/", maintainer())
    notice = {"creating": "is being made", "deleting": "is being deleted", "failed": "Something went wrong"}[state]
    assert 'action="/server/start"' not in shown and notice in shown
    assert 'action="/packs/upload' not in page(site, "/s/creative/packs", maintainer())
    response = site.post("/server/start", maintainer(), server="creative")
    assert response.headers["location"] == "/s/creative/?m=server_unavailable"
    assert not control_requests(site)
    badge = {"creating": "being made", "deleting": "being deleted", "failed": "failed"}[state]
    assert '<span class="badge pending"><svg class="px i-clock"' in page(site, "/servers", family())
    assert f"<span>{badge}</span></span>" in page(site, "/servers", family())


# The addresses of before.


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("/server", "/s/main/"),
        ("/server?server=creative", "/s/creative/"),
        ("/server?server=../x", "/s/main/"),
        ("/join", "/s/main/join"),
        ("/join/admin", "/s/main/join"),
        ("/import", "/s/main/import"),
        ("/backups", "/s/main/backups"),
        ("/backups/2026-12-13T100000Z-manual.tar.gz", "/s/main/backups/2026-12-13T100000Z-manual.tar.gz"),
        ("/packs/Family%201.0.mrpack", "/s/main/packs/Family%201.0.mrpack"),
        ("/files/x", "/s/main/packs"),
        ("/download", "/s/main/packs"),
    ],
)
def test_the_single_servers_addresses_lead_to_mains_pages_for_good(site: Portal, old: str, new: str) -> None:
    response = handle(site.view, "GET", old)
    assert (response.status, response.headers["location"]) == (301, new)


# The read-only portal and the status's version.


def every_form(site: Portal, headers: dict[str, str]) -> list[portal.Response | Any]:
    """A POST of every writer for creative (each mode its own)."""
    replies = [site.post(path, headers, server="creative") for path in CONTROL_PATHS]
    replies += [site.post(path, headers, server="creative") for path in ("/join", "/join/decide", "/packs/delete")]
    replies.append(site.post("/import/cancel", headers, server="creative"))
    replies.append(site.upload(headers, "Family.mrpack", modpack(), server="creative"))
    replies.append(site.import_upload(headers, "w.zip", world_zip(), server="creative"))
    return replies


def assert_read_only(site: Portal) -> None:
    control_status(site)
    for reply in every_form(site, maintainer()):
        assert reply.headers["location"].endswith("?m=read_only"), reply.headers.get("location")
    assert not control_requests(site) and not site.states("creative")
    assert not list(site.folder("packs", "creative").iterdir())
    for target in ("/servers", "/s/creative/", "/s/creative/packs", "/s/creative/join", "/s/creative/backups"):
        shown = page(site, target, maintainer())
        assert "read-only for now" in shown and 'method="post"' not in shown, target
    assert "read-only for now" in page(site, "/s/creative/import", maintainer())


def readonly_site(site: Portal) -> Portal:
    """The site with every mode READ_ONLY=1."""
    apps: dict[str, Flask] = {}
    for mode in ("view", "decide", "packs", "imports", "control", "servers"):
        config = dataclasses.replace(routes_of(getattr(site, mode)).config, read_only=True)
        apps[mode] = portal.create_app(config)
    return Portal(site.root, **apps)


def test_read_only_shows_every_page_and_takes_no_form(site: Portal) -> None:
    assert_read_only(readonly_site(site))


def test_a_stale_servers_status_makes_the_portal_read_only(site: Portal) -> None:
    servers_status(site.root, now=NOW - servers.STALE_SECONDS - 1)
    assert_read_only(site)


def test_without_a_servers_status_the_servers_setting_shows_mains_pages_read_only(site: Portal) -> None:
    (site.root / "servers-status" / "status.json").unlink()
    shown = page(site, "/s/main/packs", maintainer())
    assert "read-only for now" in shown and 'method="post"' not in shown
    assert site.get("/s/creative/packs", maintainer()).status == 404
    assert site.post("/join", family(), server="main", name="Bob_1").headers["location"] == "/s/main/join?m=read_only"
    assert "Minecraft" in page(site, "/servers", family())


@pytest.mark.parametrize("version", [2, 0, "1", None, True])
def test_a_servers_status_of_another_version_is_an_update_pending(site: Portal, version: Any) -> None:
    content = servers_status(site.root)
    content["v"] = version
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))
    for target in ("/", "/s/main/", "/s/main/join"):
        response = site.get(target, family())
        assert response.status == 503 and "waits for an update" in text(response)
    assert site.post("/server/start", maintainer()).status == 503
    assert site.get("/healthz").status == 200 and site.get("/icon").status == 200


def test_people_json_of_another_version_is_an_update_pending(site: Portal) -> None:
    (site.root / "people" / "people.json").write_text(json.dumps({"v": 2, "people": {}}))
    assert site.get("/s/main/", family()).status == 503


@pytest.mark.parametrize("content", ["not json", "[1]", '{"v": 1, "servers": []}'])
def test_a_broken_servers_status_is_unreadable_or_empty(site: Portal, content: str) -> None:
    (site.root / "servers-status" / "status.json").write_text(content)
    status = site.get("/s/main/", family()).status
    assert status == (404 if content.startswith("{") else 503)


# The status read as untrusted.


def test_every_field_of_the_servers_status_is_checked(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "status.json"
    good: dict[str, Any] = {"instance": "a" * 32, "state": "active"}
    content: dict[str, Any] = {
        "v": 1,
        "updated": STAMP,
        "running": {"server": "gone"},
        "servers": {
            "zeta": good | {"title": "Zeta $HOME", "address": "-bad-", "owner": "da wid", "managers": ["ok", 1, "a b"]},
            "main": good | {"title": "Ünser Welt (1)", "tier": "medium", "stale_grants": "x"},
            "Bad": good,
            "noinst": {"state": "active"},
            "nostate": {"instance": "a" * 32, "state": "gone"},
            "list": [],
        },
    }
    path.write_text(json.dumps(content))
    found = servers.read_servers(path, NOW)
    assert [server.id for server in found.servers] == ["main", "zeta"]
    main, zeta = found.servers
    assert (main.title, main.tier, main.stale_grants) == ("Ünser Welt (1)", "medium", ())
    assert (zeta.title, zeta.address, zeta.owner, zeta.managers) == ("zeta", "", "", ("ok",))
    assert found.running == "" and found.fresh and found.get("nowhere") is None
    path.write_text(json.dumps(content | {"updated": "yesterday"}))
    assert not servers.read_servers(path, NOW).fresh


def test_the_roles_by_their_sources() -> None:
    server = servers.Server("main", owner="dawid", managers=("anna",), stale_grants=())
    groups = ("family", "maintainers")
    role = servers.role_of(server, "dawid", family=True, maintainer=True, people=None, groups=groups)
    assert (role.name, role.manages, role.owner) == ("owner", True, True)
    role = servers.role_of(server, "anna", family=True, maintainer=False, people=None, groups=groups)
    assert (role.name, role.manages) == ("manager", True)
    role = servers.role_of(server, "eve", family=False, maintainer=False, people=None, groups=groups)
    assert (role.name, role.member) == ("", False)
    role = servers.role_of(server, "bob", family=True, maintainer=False, people={}, groups=groups)
    assert role.name == "player"


def test_a_servers_folder_not_made_yet_or_a_broken_sign_up_file_is_a_503_not_a_start(site: Portal) -> None:
    control_status(site)
    (site.folder("requests", "creative") / "requests.json").write_text("[1]")
    shown = page(site, "/s/creative/", family())
    assert 'action="/server/start"' not in shown
    assert site.post("/server/start", family(), server="creative").status == 503
    (site.folder("requests", "creative") / "requests.json").unlink()
    site.folder("requests", "creative").rmdir()
    assert site.post("/join", family(), server="creative", name="Bob_1").status == 503


def test_people_json_entries_not_as_they_should_be_are_left_out(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "people.json"
    path.write_text(json.dumps({"v": 1, "people": {"a b": {}, "anna": [], "maciej": {"groups": ["family", 1]}}}))
    assert servers.read_people(path) == {"maciej": servers.Person(frozenset({"family"}))}
    assert servers.read_people(tmp_path / "missing.json") is None


# The review's cases.


def test_a_broken_control_status_never_sends_a_request_to_another_server(site: Portal) -> None:
    (site.root / "control-status" / "status.json").write_text("not json")
    assert site.post("/server/stop", family("maciej"), server="creative").status == 303
    assert [(r["server"], r["instance"]) for r in control_requests(site)] == [("creative", INSTANCES["creative"])]


def test_finished_requests_of_one_server_do_not_block_another(site: Portal) -> None:
    finished = {}
    for number in range(10):
        request_id = f"20261214T0900{number:02d}Z-0123abcd"
        request = {"id": request_id, "server": "main", "instance": INSTANCES["main"], "action": "stop"}
        (site.root / "control" / f"{request_id}.json").write_text(
            json.dumps(request | {"by": "dawid", "created": "2026-12-14T09:00:00Z"})
        )
        finished[request_id] = {"action": "stop", "state": "done", "message": "done"}
    control_status(site, main={"server": {"state": "online", "updated": STAMP}, "requests": finished})
    response = site.post("/server/stop", maintainer(), server="creative")
    assert response.headers["location"] == "/s/creative/?m=stop_asked"


def test_sign_ups_of_an_older_instance_let_nobody_start(site: Portal) -> None:
    control_status(site)
    approve_self(site, "creative", "anna", "Anna_C")
    servers_status(site.root, creative={"instance": "c" * 32})
    response = site.post("/server/start", family(), server="creative", instance="c" * 32)
    assert response.headers["location"] == "/s/creative/?m=start_whitelist"


@pytest.mark.parametrize(
    ("changes", "key"),
    [
        ({"creative": {"state": "deleting"}}, "server_unavailable"),
        ({"creative": {"instance": "d" * 32}}, "stale_instance"),
        ({"creative": None}, "stale_instance"),
        ({"now": NOW - 3600}, "read_only"),
    ],
)
def test_an_upload_is_not_placed_when_the_server_changes_while_it_arrives(
    site: Portal, monkeypatch: pytest.MonkeyPatch, changes: dict[str, Any], key: str
) -> None:
    routes = routes_of(site.packs)
    real = routes.receive

    def receive(boundary: bytes, now: float, form: portal.Upload) -> None:
        real(boundary, now, form)
        servers_status(site.root, **changes)

    monkeypatch.setattr(routes, "receive", receive)
    response = site.upload(maintainer(), "Family.mrpack", modpack(), server="creative")
    assert response.headers["location"] == f"/s/creative/packs?m={key}"
    assert not list(site.folder("packs", "creative").iterdir())


def test_a_servers_status_from_the_future_is_not_fresh(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "status.json"
    path.write_text(json.dumps({"v": 1, "updated": stamp(NOW + 3600), "servers": {}}))
    assert not servers.read_servers(path, NOW).fresh
    path.write_text(json.dumps({"v": 1, "updated": stamp(NOW + 30), "servers": {}}))
    assert servers.read_servers(path, NOW).fresh


def test_without_a_servers_status_no_writer_writes(site: Portal) -> None:
    (site.root / "servers-status" / "status.json").unlink()
    control_status(site)
    for path in (*CONTROL_PATHS, "/join/decide", "/packs/delete", "/import/cancel"):
        assert site.post(path, maintainer(), server="main", instance="").headers["location"].endswith("read_only")
    assert site.upload(maintainer(), "F.mrpack", modpack()).headers["location"].endswith("read_only")
    assert not control_requests(site)
