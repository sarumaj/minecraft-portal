"""Self-service (the servers mode) with two servers, main and creative: a maintainer's new server,
its deletion, undeletion, grants, revocations, ownership's transfer, tier and title (the managers'
too), each a small request file the host acts on (lifecycle.py's contract), every field checked
before it is written and nothing typed reflected; the new, deleted and access pages, also with a
servers-status of a host before self-service (none of the new fields); the start while another
server runs (section 8's replace rule); the tab's title."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import json
import os
import pathlib
import re
from typing import Any

import pytest
from conftest import (
    untimed,
    INSTANCES,
    NOW,
    PEOPLE,
    Portal,
    family,
    handle,
    maintainer,
    people,
    routes_of,
    servers_status,
    stranger,
    text,
)

from minecraft_portal import app as portal
from minecraft_portal import lifecycle, servers, ui
from minecraft_portal.imports import stamp

STAMP = stamp(NOW)
GONE = "abcdefabcdefabcdefabcdefabcdef12"
LIMITS = {
    "max_existing": 4,
    "max_running": 1,
    "existing": 2,
    "grace_days": 14,
    "tiers": {"small": {"heap": "2048M"}, "medium": {"heap": "2560M"}, "large": {"enabled": False}},
    "free_bytes": 30_000_000_000,
    "create_needs_bytes": 24_000_000_000,
}


def status_with(site: Portal, **parts: Any) -> dict[str, Any]:
    """The host's servers-status of main and creative, kept fresh, with the given top-level parts."""
    content = servers_status(site.root) | parts
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))
    return content


def written(site: Portal) -> list[dict[str, Any]]:
    folder = site.root / "server-requests"
    return [json.loads(path.read_text()) for path in sorted(folder.glob("*.json"))]


def page(site: Portal, target: str, headers: dict[str, str]) -> str:
    response = site.get(target, headers)
    assert response.status == 200, (target, response.status)
    return text(response)


# A written request's answer names its id after the message (&r=), which location() checks and
# leaves out.
ASKED = re.compile(r"&r=\d{8}T\d{6}Z-[0-9a-f]{8}$")
LIFECYCLE_ASKED = re.compile(r"\?m=(create|delete|undelete|grant|revoke|transfer|tier|title)_asked")


def location(response: Any) -> str:
    # A control request's id (&c=) too: the form's answer names it after the message.
    target = re.sub(r"&c=\d{8}T\d{6}Z-[0-9a-f]{8}$", "", str(response.headers.get("location", "")))
    assert bool(LIFECYCLE_ASKED.search(target)) == bool(ASKED.search(target)), target
    return ASKED.sub("", target)


def create(site: Portal, headers: dict[str, str] | None = None, **form: str) -> Any:
    fields: dict[str, Any] = {"server": "skyblock", "title": "Sky Island", "tier": "small"} | form
    name = fields.pop("server")
    return site.post("/servers/create", headers or maintainer(), server=name, **fields)


# A new server.


def test_a_maintainer_asks_for_a_new_server_and_the_request_is_the_contracts(site: Portal) -> None:
    status_with(site, limits=LIMITS)
    response = create(site, pack_from="main")
    assert (response.status, location(response)) == (303, "/servers?m=create_asked")
    [request] = written(site)
    assert request == {
        "v": 1,
        "id": request["id"],
        "action": "create",
        "by": "oscar",
        "server": "skyblock",
        "title": "Sky Island",
        "tier": "small",
        "pack_from": "main",
        "pack_from_instance": INSTANCES["main"],
        "created": STAMP,
    }
    assert request["id"].startswith("20261214T100000Z-")
    path = site.root / "server-requests" / f"{request['id']}.json"
    assert os.stat(path).st_mode & 0o777 == 0o640
    assert [p.name for p in (site.root / "server-requests").iterdir()] == [path.name]
    assert lifecycle.valid(request)


def test_a_new_server_without_a_modpack_to_copy_names_none(site: Portal) -> None:
    assert location(create(site, tier="medium")) == "/servers?m=create_asked"
    [request] = written(site)
    assert "pack_from" not in request and "pack_from_instance" not in request and request["tier"] == "medium"


@pytest.mark.parametrize(
    ("form", "key"),
    [
        ({"server": "ab"}, "name_invalid"),
        ({"server": "Skyblock"}, "name_invalid"),
        ({"server": "1sky"}, "name_invalid"),
        ({"server": "sky--block"}, "name_invalid"),
        ({"server": "xn--sky"}, "name_invalid"),
        ({"server": "skyblock-"}, "name_invalid"),
        ({"server": "a" * 21}, "name_invalid"),
        ({"server": "../etc"}, "name_invalid"),
        ({"server": "sky block"}, "name_invalid"),
        ({"server": "skyblöck"}, "name_invalid"),
        ({"server": "www"}, "name_reserved"),
        ({"server": "servers"}, "name_reserved"),
        ({"server": "try"}, "name_reserved"),
        ({"server": "creative"}, "name_taken"),
        ({"server": "main"}, "name_taken"),
        ({"title": ""}, "title_invalid"),
        ({"title": "a" * 41}, "title_invalid"),
        ({"title": 'Say "hi"'}, "title_invalid"),
        ({"title": "100% fun"}, "title_invalid"),
        ({"title": "${HOME}"}, "title_invalid"),
        ({"title": "§cred"}, "title_invalid"),
        ({"title": "a\nb"}, "title_invalid"),
        ({"tier": "large"}, "tier_invalid"),
        ({"tier": "huge"}, "tier_invalid"),
        ({"tier": ""}, "tier_invalid"),
        ({"pack_from": "nowhere"}, "pack_from_invalid"),
    ],
)
def test_a_new_server_is_refused_for_each_field_not_allowed(site: Portal, form: dict[str, Any], key: str) -> None:
    status_with(site, limits=LIMITS)
    response = create(site, **form)
    assert location(response) == f"/new?m={key}"
    assert not written(site)


def test_a_title_of_any_script_is_taken(site: Portal) -> None:
    assert location(create(site, title="Zażółć & Ola's (2)")) == "/servers?m=create_asked"
    assert written(site)[0]["title"] == "Zażółć & Ola's (2)"


def test_a_name_reserved_by_the_role_or_held_by_a_deleted_server_is_refused(site: Portal) -> None:
    config = dataclasses.replace(routes_of(site.servers).config, reserved_servers=frozenset({"lobby"}))
    site.servers = portal.create_app(config)
    assert location(create(site, server="lobby")) == "/new?m=name_reserved"
    status_with(site, deleted={GONE: {"server": "skyblock", "deleted": STAMP, "purge_after": stamp(NOW + 86400)}})
    assert location(create(site)) == "/new?m=name_taken"
    assert not written(site)


def test_a_pack_is_copied_only_from_an_active_server(site: Portal) -> None:
    servers_status(site.root, creative={"state": "deleting"})
    assert location(create(site, pack_from="creative")) == "/new?m=pack_from_invalid"


@pytest.mark.parametrize("headers", [family(), family("milo"), stranger()])
def test_only_maintainers_create_servers(site: Portal, headers: dict[str, str]) -> None:
    assert create(site, headers).status == 403
    assert not written(site)


def test_a_new_server_needs_the_forms_token_and_the_page_itself(site: Portal) -> None:
    assert location(create(site, token="1.abc")) == "/new?m=token"
    other = maintainer() | {"sec-fetch-site": "cross-site"}
    assert create(site, other).status == 403
    assert not written(site)


def test_the_limit_counts_the_servers_and_the_creations_waiting(site: Portal) -> None:
    status_with(site, limits=LIMITS)
    assert location(create(site, server="one")) == "/servers?m=create_asked"
    assert location(create(site, server="one")) == "/new?m=name_taken"
    assert location(create(site, server="two")) == "/servers?m=create_asked"
    assert location(create(site, server="three")) == "/new?m=limit_existing"
    assert sorted(r["server"] for r in written(site)) == ["one", "two"]


def test_a_finished_creation_no_longer_counts_but_its_server_does(site: Portal) -> None:
    status_with(site, limits=LIMITS)
    create(site, server="one")
    [request] = written(site)
    entry = {"action": "create", "server": "one", "by": "oscar", "state": "failed", "message": "panel_failed"}
    status_with(site, limits=LIMITS, requests={request["id"]: entry})
    assert location(create(site, server="one")) == "/servers?m=create_asked"


def test_the_host_saying_the_disk_is_full_refuses_a_creation(site: Portal) -> None:
    status_with(site, limits=LIMITS | {"free_bytes": 1_000})
    assert location(create(site)) == "/new?m=no_space"
    status_with(site, limits=LIMITS | {"existing": 4})
    assert location(create(site)) == "/new?m=limit_existing"
    assert not written(site)


def test_at_most_five_requests_wait_and_one_is_never_asked_twice(site: Portal) -> None:
    people(site.root, PEOPLE | {"ola": {"groups": ["family", "maintainers"]}})
    for name in ("alice", "ola"):
        answer = site.post("/servers/grant", maintainer(), server="creative", person=name)
        assert location(answer).endswith("grant_asked")
    again = site.post("/servers/grant", maintainer(), server="creative", person="alice")
    assert location(again) == "/s/creative/access?m=request_waiting"
    site.post("/servers/transfer", maintainer(), server="main", person="ola")
    site.post("/servers/title", maintainer(), server="main", title="Main world")
    site.post("/servers/tier", maintainer(), server="creative", tier="medium")
    assert len(written(site)) == 5
    response = site.post("/servers/title", maintainer(), server="creative", title="Builders")
    assert location(response) == "/s/creative/access?m=servers_waiting"
    assert len(written(site)) == 5


def test_the_same_request_waiting_is_not_asked_again(site: Portal) -> None:
    assert location(site.post("/servers/tier", maintainer(), server="creative", tier="medium")).endswith("tier_asked")
    response = site.post("/servers/tier", maintainer(), server="creative", tier="medium")
    assert location(response) == "/s/creative/access?m=request_waiting"


# Deletion and undeletion.


def test_a_maintainer_deletes_a_server_by_typing_its_name(site: Portal) -> None:
    response = site.post("/servers/delete", maintainer(), server="creative", confirm="main")
    assert location(response) == "/s/creative/access?m=confirm_mismatch"
    response = site.post("/servers/delete", maintainer(), server="creative", confirm=" creative ")
    assert location(response) == "/servers?m=delete_asked"
    [request] = written(site)
    assert {k: v for k, v in request.items() if k not in ("id", "created")} == {
        "v": 1,
        "action": "delete",
        "by": "oscar",
        "server": "creative",
        "instance": INSTANCES["creative"],
        "confirm": "creative",
    }


def test_a_failed_server_may_be_deleted_one_being_made_or_deleted_not(site: Portal) -> None:
    servers_status(site.root, creative={"state": "failed"})
    assert "Type its name, creative, to confirm" in page(site, "/s/creative/access", maintainer())
    assert location(site.post("/servers/delete", maintainer(), server="creative", confirm="creative")).endswith(
        "delete_asked"
    )
    for state in ("creating", "deleting"):
        servers_status(site.root, creative={"state": state})
        assert 'action="/servers/delete"' not in page(site, "/s/creative/access", maintainer())
        response = site.post("/servers/delete", maintainer(), server="creative", confirm="creative")
        assert location(response) == "/s/creative/access?m=server_unavailable"


def test_a_deletion_names_the_instance_the_page_showed(site: Portal) -> None:
    response = site.post("/servers/delete", maintainer(), server="creative", instance="0" * 32, confirm="creative")
    assert location(response) == "/s/creative/access?m=stale_instance"
    response = site.post("/servers/delete", maintainer(), server="nowhere", confirm="nowhere")
    assert location(response) == "/servers?m=server_unknown"
    assert not written(site)


@pytest.mark.parametrize("headers", [family("milo"), family()])
def test_managers_and_players_delete_nothing(site: Portal, headers: dict[str, str]) -> None:
    assert site.post("/servers/delete", headers, server="creative", confirm="creative").status == 403
    assert not written(site)


def test_a_server_the_host_manages_itself_offers_no_deletion_nor_tier(site: Portal) -> None:
    people(site.root, PEOPLE | {"ola": {"groups": ["family", "maintainers"]}})
    shown = page(site, "/s/main/access", maintainer())
    assert 'action="/servers/delete"' not in shown and 'action="/servers/tier"' not in shown
    assert "The host manages this server itself" in shown
    for action in ("transfer", "title"):
        assert f'action="/servers/{action}"' in shown, action
    # Nobody but the admins manages it: no manager is granted there.
    assert 'action="/servers/grant"' not in shown
    other = page(site, "/s/creative/access", maintainer())
    assert 'action="/servers/delete"' in other and "The host manages this server itself" not in other


def test_a_crafted_deletion_or_tier_of_a_server_the_host_manages_is_refused(site: Portal) -> None:
    response = site.post("/servers/delete", maintainer(), server="main", confirm="main")
    assert location(response) == "/s/main/access?m=host_managed"
    response = site.post("/servers/tier", maintainer(), server="main", tier="small")
    assert location(response) == "/s/main/access?m=host_managed"
    assert not written(site)
    assert "it is not deleted, nor its memory changed, from here" in page(
        site, "/s/main/access?m=host_managed", maintainer()
    )


def test_the_hosts_kind_decides_and_without_it_main_alone_is_the_hosts(site: Portal) -> None:
    servers_status(site.root, creative={"kind": "role"})
    assert 'action="/servers/delete"' not in page(site, "/s/creative/access", maintainer())
    assert location(site.post("/servers/delete", maintainer(), server="creative", confirm="creative")).endswith(
        "host_managed"
    )
    content = servers_status(site.root)
    for entry in content["servers"].values():
        entry.pop("kind")
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))
    assert 'action="/servers/delete"' not in page(site, "/s/main/access", maintainer())
    assert 'action="/servers/delete"' in page(site, "/s/creative/access", maintainer())
    servers_status(site.root, main={"kind": "panel"})
    assert 'action="/servers/delete"' in page(site, "/s/main/access", maintainer())


def test_a_deletion_claims_nothing_before_the_host_decided(site: Portal) -> None:
    response = site.post("/servers/delete", maintainer(), server="creative", confirm="creative")
    target = str(response.headers["location"])
    [request] = written(site)
    assert target == f"/servers?m=delete_asked&r={request['id']}"
    shown = page(site, target, maintainer())
    assert "Deletion requested; the host checks it and deletes the server within a minute" in shown
    assert "is being deleted" not in shown
    assert "The host has not taken the request yet" in shown


@pytest.mark.parametrize(
    ("state", "message", "shown"),
    [
        (
            "failed",
            "not_allowed",
            "The host did not do it. Not allowed: the host does not do this for this server, or not for the"
            " person who asked.",
        ),
        ("failed", "", "The host did not do it. No details."),
        ("queued", "waiting", "The request waits for the host"),
        ("running", "running", "The host is doing it now."),
        ("done", "done", "The host has done it."),
    ],
)
def test_the_servers_page_shows_the_hosts_answer_to_the_request(
    site: Portal, state: str, message: str, shown: str
) -> None:
    asked = "20261214T095000Z-0123abcd"
    entry = {"action": "delete", "server": "creative", "by": "oscar", "state": state, "updated": STAMP}
    status_with(site, requests={asked: entry | ({"message": message} if message else {})})
    assert shown in page(site, f"/servers?m=delete_asked&r={asked}", maintainer())
    assert "The host" not in page(site, f"/servers?m=delete_asked&r={asked}", family())
    assert "The host did not" not in page(site, "/servers?m=delete_asked&r=nonsense", maintainer())


def test_the_access_and_deleted_pages_show_the_answer_to_their_own_requests(site: Portal) -> None:
    asked = "20261214T095000Z-0123abcd"
    entry = {"action": "tier", "server": "creative", "by": "oscar", "state": "failed", "message": "not_allowed"}
    status_with(site, requests={asked: entry})
    assert "The host did not do it." in page(site, f"/s/creative/access?m=tier_asked&r={asked}", maintainer())
    other = page(site, f"/s/main/access?m=tier_asked&r={asked}", maintainer())
    assert "The host did not do it." not in other and "The host has not taken the request yet" in other
    undelete = {"action": "undelete", "server": "old", "by": "oscar", "state": "done"}
    status_with(site, requests={asked: undelete})
    assert "The host has done it." in page(site, f"/deleted?m=undelete_asked&r={asked}", maintainer())


def test_a_deleted_server_is_listed_and_brought_back_while_its_name_is_free(site: Portal) -> None:
    deleted = {
        GONE: {"server": "old", "deleted": STAMP, "purge_after": stamp(NOW + 14 * 86400)},
        "1" * 32: {"server": "creative", "deleted": STAMP, "purge_after": stamp(NOW + 86400)},
    }
    status_with(site, deleted=deleted)
    shown = page(site, "/deleted", maintainer())
    assert "<strong>old</strong>" in shown and "gone for good after 2026-12-28 10:00 UTC" in untimed(shown)
    assert f'name="instance" value="{GONE}"' in shown and f'value="{"1" * 32}"' not in shown
    assert "Another server has its name now." in shown
    assert 'href="/deleted"' in page(site, "/servers", maintainer())
    response = site.post("/servers/undelete", maintainer(), server="old", instance=GONE)
    assert location(response) == "/deleted?m=undelete_asked"
    assert {k: v for k, v in written(site)[0].items() if k not in ("id", "created")} == {
        "v": 1,
        "action": "undelete",
        "by": "oscar",
        "server": "old",
        "instance": GONE,
    }
    response = site.post("/servers/undelete", maintainer(), server="creative", instance="1" * 32)
    assert location(response) == "/deleted?m=name_taken"
    response = site.post("/servers/undelete", maintainer(), server="old", instance="2" * 32)
    assert location(response) == "/deleted?m=not_deleted"
    response = site.post("/servers/undelete", maintainer(), server="creative", instance=GONE)
    assert location(response) == "/deleted?m=not_deleted"


def test_an_undeletion_after_the_grace_period_or_by_a_family_member_is_refused(site: Portal) -> None:
    status_with(site, deleted={GONE: {"server": "old", "deleted": STAMP, "purge_after": stamp(NOW - 1)}})
    assert location(site.post("/servers/undelete", maintainer(), server="old", instance=GONE)) == (
        "/deleted?m=grace_over"
    )
    assert site.post("/servers/undelete", family(), server="old", instance=GONE).status == 403
    assert site.get("/deleted", family()).status == 403
    assert not written(site)


# Grants, revocations, the owner, the tier and the title.


def test_a_maintainer_grants_and_revokes_a_servers_management(site: Portal) -> None:
    response = site.post("/servers/grant", maintainer(), server="creative", person="alice")
    assert location(response) == "/s/creative/access?m=grant_asked"
    response = site.post("/servers/revoke", maintainer(), server="creative", person="milo")
    assert location(response) == "/s/creative/access?m=revoke_asked"
    grant, revoke = sorted(written(site), key=lambda r: str(r["action"]))
    assert (grant["action"], grant["person"], grant["instance"]) == ("grant", "alice", INSTANCES["creative"])
    assert (revoke["action"], revoke["person"], revoke["server"]) == ("revoke", "milo", "creative")


@pytest.mark.parametrize(
    ("path", "name"),
    [
        ("/servers/grant", "milo"),
        ("/servers/grant", "eve"),
        ("/servers/grant", "../alice"),
        ("/servers/revoke", "alice"),
        ("/servers/transfer", "alice"),
        ("/servers/transfer", "oscar"),
    ],
)
def test_only_the_people_the_page_offers_may_be_named(site: Portal, path: str, name: str) -> None:
    response = site.post(path, maintainer(), server="creative", person=name)
    assert location(response) == "/s/creative/access?m=person_unknown"
    assert not written(site)


def test_the_ownership_goes_to_another_maintainer(site: Portal) -> None:
    people(site.root, PEOPLE | {"ola": {"groups": ["family", "maintainers"]}})
    assert '<option value="ola">ola</option>' in page(site, "/s/creative/access", maintainer())
    response = site.post("/servers/transfer", maintainer(), server="creative", person="ola")
    assert location(response) == "/s/creative/access?m=transfer_asked"
    assert written(site)[0]["person"] == "ola"


def test_without_people_json_nobody_is_granted_but_a_grant_is_revoked(site: Portal) -> None:
    (site.root / "people" / "people.json").unlink()
    response = site.post("/servers/grant", maintainer(), server="creative", person="alice")
    assert location(response) == "/s/creative/access?m=person_unknown"
    response = site.post("/servers/revoke", maintainer(), server="creative", person="milo")
    assert location(response) == "/s/creative/access?m=revoke_asked"


def test_a_stale_grant_is_shown_and_revoked(site: Portal) -> None:
    servers_status(site.root, creative={"managers": ["milo"], "stale_grants": ["milo"]})
    assert "no longer counts" in page(site, "/s/creative/access", maintainer())
    assert location(site.post("/servers/revoke", maintainer(), server="creative", person="milo")).endswith(
        "revoke_asked"
    )


def test_a_maintainer_changes_the_tier_to_one_the_host_offers(site: Portal) -> None:
    status_with(site, limits=LIMITS)
    response = site.post("/servers/tier", maintainer(), server="creative", tier="small")
    assert location(response) == "/s/creative/access?m=same_tier"
    response = site.post("/servers/tier", maintainer(), server="creative", tier="large")
    assert location(response) == "/s/creative/access?m=tier_invalid"
    response = site.post("/servers/tier", maintainer(), server="creative", tier="medium")
    assert location(response) == "/s/creative/access?m=tier_asked"
    assert written(site)[0]["tier"] == "medium"
    assert site.post("/servers/tier", family("milo"), server="creative", tier="medium").status == 403


def test_a_manager_renames_their_server_and_no_other(site: Portal) -> None:
    response = site.post("/servers/title", family("milo"), server="creative", title="  Builders' Club  ")
    assert location(response) == "/s/creative/access?m=title_asked"
    assert written(site)[0] | {"id": "", "created": ""} == {
        "v": 1,
        "id": "",
        "action": "title",
        "by": "milo",
        "server": "creative",
        "instance": INSTANCES["creative"],
        "title": "Builders' Club",
        "created": "",
    }
    assert site.post("/servers/title", family("milo"), server="main", title="Mine").status == 403
    assert site.post("/servers/title", family(), server="creative", title="Mine").status == 403
    response = site.post("/servers/title", maintainer(), server="creative", title="Creative")
    assert location(response) == "/s/creative/access?m=same_title"
    response = site.post("/servers/title", maintainer(), server="creative", title="<b>x</b>")
    assert location(response) == "/s/creative/access?m=title_invalid"


def test_the_servers_mode_writes_nothing_while_the_portal_is_read_only(site: Portal) -> None:
    config = dataclasses.replace(routes_of(site.servers).config, read_only=True)
    site.servers = portal.create_app(config)
    assert location(create(site)) == "/new?m=read_only"
    response = site.post("/servers/title", maintainer(), server="creative", title="Builders")
    assert location(response) == "/s/creative/access?m=read_only"
    (site.root / "servers-status" / "status.json").write_text(json.dumps(servers_status(site.root, now=NOW - 400)))
    site.servers = portal.create_app(dataclasses.replace(config, read_only=False))
    assert location(create(site)) == "/new?m=read_only"
    assert not written(site)


# The pages.


def test_the_new_page_offers_the_hosts_tiers_and_the_active_servers_packs(site: Portal) -> None:
    status_with(site, limits=LIMITS)
    shown = page(site, "/new", maintainer())
    assert 'action="/servers/create"' in shown and "Servers now: 2; at most 4 may exist." in shown
    assert (
        '<option value="small" selected>small: 2 GB of memory, for vanilla with a few players</option>'
        '<option value="medium">medium: 2.5 GB of memory, for vanilla with a few players</option>'
    ) in shown
    assert 'value="large"' not in shown
    assert '<option value="main">Minecraft</option><option value="creative">Creative</option>' in shown
    assert "<title>A new server · Minecraft</title>" in shown
    assert site.get("/new", family()).status == 403 and site.get("/new", stranger()).status == 403
    assert 'href="/new"' in page(site, "/servers", maintainer())
    assert 'href="/new"' not in page(site, "/servers", family())


def test_the_new_page_says_why_it_is_closed(site: Portal) -> None:
    status_with(site, limits=LIMITS | {"existing": 4})
    shown = page(site, "/new", maintainer())
    assert "delete one first" in shown and 'action="/servers/create"' not in shown
    status_with(site, limits=LIMITS | {"free_bytes": 0})
    shown = page(site, "/new", maintainer())
    assert "not enough room" in shown and 'action="/servers/create"' not in shown


def test_the_pages_work_with_a_servers_status_of_a_host_before_self_service(site: Portal) -> None:
    content = servers_status(site.root)
    for part in ("deleted", "requests", "running"):
        content.pop(part)
    for entry in content["servers"].values():
        entry.pop("tier")
        entry.pop("stale_grants")
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))
    shown = page(site, "/new", maintainer())
    assert "Servers now: 2; at most 4 may exist." in shown and '<option value="small" selected>small</option>' in shown
    assert "No deleted server is waiting." in page(site, "/deleted", maintainer())
    access = page(site, "/s/creative/access", maintainer())
    assert 'action="/servers/tier"' in access and "Nothing asked for yet." in access
    assert "Changes" not in page(site, "/servers", maintainer())
    assert location(site.post("/servers/tier", maintainer(), server="creative", tier="medium")).endswith("tier_asked")


def test_the_access_page_shows_each_role_its_own_forms(site: Portal) -> None:
    people(site.root, PEOPLE | {"ola": {"groups": ["family", "maintainers"]}})
    shown = page(site, "/s/creative/access", maintainer())
    for action in ("grant", "revoke", "transfer", "tier", "title", "delete"):
        assert f'action="/servers/{action}"' in shown, action
    assert '<option value="alice">alice</option>' in shown and 'href="/s/creative/access" aria-current="page"' in shown
    managed = page(site, "/s/creative/access", family("milo"))
    assert 'action="/servers/title"' in managed and 'value="Creative"' in managed
    for action in ("grant", "revoke", "transfer", "tier", "delete"):
        assert f'action="/servers/{action}"' not in managed, action
    assert site.get("/s/creative/access", family()).status == 403
    assert site.get("/s/main/access", family("milo")).status == 403
    assert 'href="/s/main/access"' not in page(site, "/s/main/", family("milo"))


def test_the_lifecycle_requests_show_with_the_hosts_states_to_the_maintainers(site: Portal) -> None:
    requests = {
        "20261214T095000Z-0123abcd": {
            "action": "create",
            "server": "skyblock",
            "by": "oscar",
            "state": "failed",
            "message": "no_space",
            "updated": STAMP,
        },
        "20261214T095500Z-0123abce": {"action": "title", "server": "creative", "by": "milo", "state": "done"},
        "20261214T095600Z-0123abcf": {"action": "purge", "server": "creative", "state": "done"},
        "bad": {"action": "create", "state": "done"},
    }
    status_with(site, requests=requests)
    shown = page(site, "/servers", maintainer())
    assert "Make skyblock" in shown and "There is not enough disk space." in shown and "Rename creative" in shown
    assert "purge" not in shown.lower()
    assert "Make skyblock" not in page(site, "/servers", family())
    access = page(site, "/s/creative/access", family("milo"))
    assert "Rename creative" in access and "Make skyblock" not in access


def test_the_forms_of_the_pages_are_taken_as_they_are(site: Portal) -> None:
    """The tokens the pages give are the servers mode's for each form."""
    shown = page(site, "/s/creative/access", maintainer())
    token = shown.split('action="/servers/tier"><input type="hidden" name="token" value="')[1].split('"')[0]
    response = site.post("/servers/tier", maintainer(), server="creative", tier="medium", token=token)
    assert location(response).endswith("tier_asked")
    response = site.post("/servers/title", maintainer(), server="creative", title="Builders", token=token)
    assert location(response).endswith("m=token")


# The request files.


def test_only_requests_as_this_release_writes_them_are_counted(site: Portal) -> None:
    folder = site.root / "server-requests"
    good = {"v": 1, "id": "20261214T090000Z-00000001", "action": "tier", "by": "oscar", "created": STAMP}
    good |= {"server": "main", "instance": INSTANCES["main"], "tier": "small"}
    (folder / f"{good['id']}.json").write_text(json.dumps(good))
    bad = [
        good | {"id": "20261214T090000Z-00000002", "v": 2},
        good | {"id": "20261214T090000Z-00000003", "extra": "x"},
        good | {"id": "20261214T090000Z-00000004", "action": "purge"},
        good | {"id": "20261214T090000Z-00000006", "v": True},
        good | {"id": "20261214T090000Z-99999999"},
    ]
    for item in bad:
        name = item["id"] if item["id"] != "20261214T090000Z-99999999" else "20261214T090000Z-00000005"
        (folder / f"{name}.json").write_text(json.dumps(item))
    (folder / ".incoming-0123456789abcdef.json").write_text(json.dumps(good))
    os.symlink(folder / f"{good['id']}.json", folder / "20261214T090000Z-00000007.json")
    assert [r["id"] for r in lifecycle.list_requests(folder)] == [good["id"]]


def test_the_contracts_fields_are_checked_one_by_one() -> None:
    base = {"v": 1, "id": "20261214T090000Z-00000001", "by": "oscar", "created": STAMP}
    assert lifecycle.valid(base | {"action": "create", "server": "sky", "title": "Sky", "tier": "small"})
    assert not lifecycle.valid(base | {"action": "create", "server": "sky", "title": "Sky"})
    assert not lifecycle.valid(
        base | {"action": "create", "server": "sky", "title": "Sky", "tier": "s", "pack_from": "main"}
    )
    delete = base | {"action": "delete", "server": "sky", "instance": "a" * 32}
    assert lifecycle.valid(delete | {"confirm": "sky"}) and not lifecycle.valid(delete | {"confirm": "main"})
    assert not lifecycle.valid(base | {"action": "grant", "server": "sky", "instance": "a" * 32, "person": "a b"})
    assert not lifecycle.valid(base | {"action": "title", "server": "sky", "instance": "a" * 32, "title": 5})
    assert lifecycle.name_problem("sky", set(), frozenset()) == ""
    assert lifecycle.name_problem("sky", {"sky"}, frozenset()) == "name_taken"
    with pytest.raises(ValueError):
        lifecycle.write_request(pathlib.Path("/nonexistent"), {"action": "purge"}, {}, NOW)


# The start while another server runs (one at a time).


def running(site: Portal, players: int | None, empty_minutes: float | None, **extra: Any) -> None:
    entry: dict[str, Any] = {"server": "main", "instance": INSTANCES["main"]}
    if players is not None:
        entry["players"] = players
    if empty_minutes is not None:
        entry["empty_since"] = stamp(NOW - empty_minutes * 60)
    status_with(site, running=entry, **extra)
    control: dict[str, Any] = {
        "servers": {
            "main": {"server": {"state": "online", "players": [], "sleep_minutes": 15, "updated": STAMP}},
            "creative": {"server": {"state": "sleeping", "players": [], "updated": STAMP}},
        }
    }
    (site.root / "control-status" / "status.json").write_text(json.dumps(control))


def control_requests(site: Portal) -> list[dict[str, Any]]:
    return [json.loads(path.read_text()) for path in sorted((site.root / "control").glob("*.json"))]


def test_a_maintainer_stops_the_running_server_for_another(site: Portal) -> None:
    running(site, 2, None)
    shown = page(site, "/s/creative/", maintainer())
    assert "Minecraft runs now; one server runs at a time. Players on it now: 2." in shown
    assert 'name="replace_server" value="main"' in shown and "Stop Minecraft and start this one" in shown
    assert 'class="start"' not in shown
    response = site.post("/server/start", maintainer(), server="creative")
    assert location(response) == "/s/creative/?m=other_running"
    replace: dict[str, Any] = {"replace_server": "main", "replace_instance": INSTANCES["main"]}
    response = site.post("/server/start", maintainer(), server="creative", **replace)
    assert location(response) == "/s/creative/?m=replace_asked"
    [request] = control_requests(site)
    assert request["action"] == "start" and request["server"] == "creative"
    assert request["replace"] == {"server": "main", "instance": INSTANCES["main"]}


def test_a_family_member_stops_it_only_once_it_has_been_empty_a_while(site: Portal) -> None:
    replace: dict[str, Any] = {"replace_server": "main", "replace_instance": INSTANCES["main"]}
    running(site, 1, None)
    shown = page(site, "/s/creative/", family("milo"))
    assert "Stop Minecraft" not in shown and "It goes to sleep after 15 minutes without players;" in shown
    assert location(site.post("/server/start", family("milo"), server="creative", **replace)).endswith(
        "replace_refused"
    )
    running(site, 0, 1)
    shown = page(site, "/s/creative/", family("milo"))
    assert "Stop Minecraft" not in shown and "at about 2026-12-14 10:14 UTC" in untimed(shown)
    running(site, 0, 3)
    assert "Stop Minecraft and start this one" in page(site, "/s/creative/", family("milo"))
    assert location(site.post("/server/start", family("milo"), server="creative", **replace)).endswith("replace_asked")


def test_without_the_hosts_player_count_the_control_status_counts_and_empty_since_unknown_waits(
    site: Portal,
) -> None:
    running(site, None, None)
    shown = page(site, "/s/creative/", family("milo"))
    assert "Players on it now: 0." in shown and "Stop Minecraft" not in shown


def test_a_replace_for_a_server_that_no_longer_runs_is_a_plain_start(site: Portal) -> None:
    status_with(site)
    response = site.post(
        "/server/start", family("milo"), server="creative", replace_server="main", replace_instance=INSTANCES["main"]
    )
    assert location(response) == "/s/creative/?m=start_asked"
    assert "replace" not in control_requests(site)[0]


def test_the_servers_cards_offer_the_start_and_the_replace(site: Portal) -> None:
    running(site, 0, 10)
    shown = page(site, "/servers", family("milo"))
    assert shown.count('action="/server/start"') == 1 and 'name="replace_server" value="main"' in shown
    status_with(site)
    shown = page(site, "/servers", maintainer())
    assert shown.count('<form class="start" method="post" action="/server/start">') == 1
    assert "replace_server" not in shown and "runs now" not in shown


# The tab's title.


def test_the_tab_names_the_site_once_on_the_front_page(site: Portal) -> None:
    assert "<title>Minecraft</title>" in text(handle(site.view, "GET", "/"))
    assert "<title>Minecraft servers · Minecraft</title>" in page(site, "/servers", family())


# The review's cases.


def test_a_maintainers_session_after_leaving_the_group_changes_nothing(site: Portal) -> None:
    people(site.root, PEOPLE | {"oscar": {"groups": ["family"]}})
    assert create(site).status == 403
    assert site.post("/servers/delete", maintainer(), server="creative", confirm="creative").status == 403
    assert site.post("/servers/tier", maintainer(), server="creative", tier="medium").status == 403
    assert site.post("/servers/title", maintainer(), server="creative", title="Builders").status == 403
    assert site.get("/new", maintainer()).status == 403 and site.get("/deleted", maintainer()).status == 403
    assert site.get("/s/creative/access", maintainer()).status == 403
    assert not written(site)


@pytest.mark.parametrize("empty_since", ["2026-13-45T00:00:00Z", None])
def test_only_the_hosts_word_that_nobody_plays_lets_anyone_replace(site: Portal, empty_since: str | None) -> None:
    entry: dict[str, Any] = {"server": "main", "instance": INSTANCES["main"], "empty_since": stamp(NOW - 600)}
    if empty_since is not None:
        entry |= {"players": 0, "empty_since": empty_since}
    running(site, None, None)
    status_with(site, running=entry)
    assert "Stop Minecraft" not in page(site, "/s/creative/", family("milo"))


@pytest.mark.parametrize(
    ("main", "creative", "offered"),
    [
        # The host says where it takes a tier request: main (kind role) after its hand-over.
        ({"tier_change": True}, {"tier_change": True}, {"main": True, "creative": True}),
        ({"tier_change": False}, {"tier_change": False}, {"main": False, "creative": False}),
        # An older host without the field: the tier for the self-service servers alone.
        ({}, {}, {"main": False, "creative": True}),
        # Anything but a boolean reads as missing.
        ({"tier_change": "yes"}, {"tier_change": 1}, {"main": False, "creative": True}),
    ],
)
def test_the_tier_is_offered_where_the_host_says_it_takes_one(
    site: Portal, main: dict[str, Any], creative: dict[str, Any], offered: dict[str, bool]
) -> None:
    servers_status(site.root, main=main, creative=creative)
    for server, shown in offered.items():
        assert ('action="/servers/tier"' in page(site, f"/s/{server}/access", maintainer())) is shown, server
        response = site.post("/servers/tier", maintainer(), server=server, tier="small")
        assert location(response).endswith("host_managed") is not shown, server
    # main says what it allows: no deletion, the tier where it is taken.
    note = page(site, "/s/main/access", maintainer())
    assert ("its memory can be changed below" in note) is offered["main"]
    assert 'action="/servers/delete"' not in note


def test_a_tier_the_host_refused_says_why(site: Portal) -> None:
    asked = "20261214T095000Z-0123abcd"
    entry = {"action": "tier", "server": "main", "by": "oscar", "state": "failed", "message": "not_allowed"}
    content = servers_status(site.root, main={"tier_change": True}) | {"requests": {asked: entry}}
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))
    shown = page(site, f"/s/main/access?m=tier_asked&r={asked}", maintainer())
    assert "the host does not change this server&#39;s memory from here" in shown
    # Another action's refusal keeps the general text.
    entry["action"] = "title"
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))
    assert "the host does not do this for this server" in page(site, f"/s/main/access?r={asked}", maintainer())


def test_a_tier_s_choice_says_its_memory_and_roughly_what_it_suits() -> None:
    limits = servers.read_limits(
        {
            "tiers": {
                "small": {"memory": "4g", "heap": "3072M"},
                "medium": {"memory": "6G"},
                "large": {"heap": "8192m"},
                "tiny": {"memory": "512m"},
                "odd": {"memory": "lots", "heap": "12"},
                "plain": {},
            }
        }
    )
    words = ui.Words()
    assert [ui.tier_text(words, limits, tier) for tier in limits.tiers] == [
        "small: 4 GB of memory, for vanilla or a light modpack",
        "medium: 6 GB of memory, for most modpacks",
        "large: 8 GB of memory, for large modpacks or more players",
        "tiny: 512 MB of memory, for vanilla with a few players",
        "odd",
        "plain",
    ]
    assert [servers.tier_mib(value) for value in ("1.5g", "4GiB", "4294967296", "16777216k", "6 GB", "100m", "2t")] == [
        1536,
        4096,
        4096,
        16384,
        6144,
        None,
        None,
    ]
    # A tier the host no longer offers (a server's own): its name alone.
    assert ui.tier_text(words, limits, "gone") == "gone"


def test_the_access_page_says_the_tiers_memory(site: Portal) -> None:
    status_with(site, limits=LIMITS)
    shown = page(site, "/s/creative/access", maintainer())
    assert ">small: 2 GB of memory, for vanilla with a few players</option>" in shown
