"""The states few pages reach (the last UI review's fixtures): a deleted server brought back, a
server being made or deleted, the lifecycle and import rows while they wait or run, an upload not
finished, a form's refusal, and the sign-in's authenticator step."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import os
import re

from conftest import NOW, Portal, family, maintainer, servers_status, text, untimed
from test_accounts import fixture_issuer
from test_methods import add_totp, friend_with_password, password_sign_in
from test_oidc import Issuer
from test_progress import REQUEST_ID, a_request, an_import

from minecraft_portal.imports import stamp

# The local accounts' site (test_accounts' fixture "issuer"), imported for pytest to find.
__all__ = ["fixture_issuer"]

GONE = "abcdefabcdefabcdefabcdefabcdef12"
UNDELETE = "20261214T095000Z-0a0b0c0d"


def status_with(site: Portal, **parts: object) -> None:
    content = servers_status(site.root) | parts
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))


def page(site: Portal, target: str, headers: dict[str, str]) -> str:
    response = site.get(target, headers)
    assert response.status == 200, (target, response.status)
    return untimed(text(response))


# The deleted servers.


def test_a_server_being_brought_back_offers_no_second_undeletion(site: Portal) -> None:
    deleted = {
        GONE: {"server": "skyblock", "deleted": stamp(NOW - 86400), "purge_after": stamp(NOW + 86400)},
        "1" * 32: {"server": "old", "deleted": stamp(NOW - 86400), "purge_after": stamp(NOW + 86400)},
    }
    request = {"action": "undelete", "server": "skyblock", "by": "oscar", "state": "queued", "instance": GONE}
    status_with(site, deleted=deleted, requests={UNDELETE: request})
    shown = page(site, "/deleted", maintainer())
    assert "Being brought back: the host has the request." in shown
    assert f'value="{GONE}"' not in shown and 'value="' + "1" * 32 + '"' in shown
    # Once the host finished it (done or failed), the entry is the host's to drop or to offer again.
    status_with(site, deleted=deleted, requests={UNDELETE: request | {"state": "failed", "message": "failed"}})
    assert f'value="{GONE}"' in page(site, "/deleted", maintainer())


# The lifecycle requests' rows.


def test_a_request_under_way_says_it_once_and_no_unknown_time(site: Portal) -> None:
    a_request(site, {"state": "queued"})
    shown = page(site, "/servers", maintainer())
    row = shown.split("Make fresh", 1)[1].split("</li>", 1)[0]
    assert "by oscar</small>" in row and "?" not in row and "No details." not in row
    a_request(site, {"state": "running", "message": "running", "updated": stamp(NOW - 60)})
    row = page(site, "/servers", maintainer()).split("Make fresh", 1)[1].split("</li>", 1)[0]
    assert "<small>Under way.</small>" not in row and f"by oscar, {stamp(NOW - 60)[:10]}" in row
    # A finished one still says what the host answered, or that it said nothing.
    a_request(site, {"state": "failed"})
    assert "No details." in page(site, "/servers", maintainer()).split("Make fresh", 1)[1].split("</li>", 1)[0]


def test_the_access_page_shows_a_running_requests_bar(site: Portal) -> None:
    a_request(site, {"state": "running", "message": "running", "progress": {"stage": "network", "percent": 40}})
    path = site.root / "servers-status" / "status.json"
    content = json.loads(path.read_text())
    content["requests"][REQUEST_ID]["server"] = "creative"
    path.write_text(json.dumps(content))
    shown = page(site, "/s/creative/access", maintainer())
    assert f'data-op="request-{REQUEST_ID}"' in shown and "Setting up its network" in shown
    # /progress reports requests to the maintainers alone: a manager gets no bar it would not follow.
    assert "data-op=" not in page(site, "/s/creative/access", family("milo"))


# A server being made or deleted.


def test_a_server_being_made_or_deleted_shows_that_and_no_game_state(site: Portal) -> None:
    a_request(site, {"state": "running", "message": "running"}, server={})
    shown = page(site, "/s/fresh", maintainer())
    heading = shown.split('class="state-word">', 1)[1].split("<", 1)[0]
    assert heading == "Being made" and "not known yet" not in shown
    content = servers_status(site.root, creative={"state": "deleting"})
    content["wake_on_join"] = True
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))
    entry: dict[str, object] = {"state": "sleeping", "players": [], "max_players": 10, "updated": stamp(NOW)}
    control: dict[str, object] = {"servers": {"creative": {"server": entry}}}
    (site.root / "control-status" / "status.json").write_text(json.dumps(control))
    shown = page(site, "/s/creative", maintainer())
    assert shown.split('class="state-word">', 1)[1].split("<", 1)[0] == "Being deleted"
    assert "Wake it up" not in shown and "Joining it in Minecraft" not in shown


# Imports and uploads not finished.


def test_a_waiting_import_says_so_once(site: Portal) -> None:
    an_import(site, None)
    row = page(site, "/s/main/import", maintainer()).split("Old world.zip", 1)[1].split("</li>", 1)[0]
    assert row.count("Waiting for the server to take it") == 1


def partial(site: Portal, function: str, done: int, suffix: str, idle: float) -> None:
    """An unfinished upload of 1000 bytes with done of them, last written idle seconds ago."""
    path = site.folder(function) / f".resume-{'ab' * 16}-1000{suffix}"
    with open(path, "wb") as handle:
        handle.truncate(done)
    os.utime(path, (NOW - idle, NOW - idle))


def test_an_unfinished_upload_shows_on_its_page_for_who_may_upload(site: Portal) -> None:
    partial(site, "imports", 380, "", 2)
    partial(site, "packs", 720, ".mrpack", 900)
    shown = page(site, "/s/main/import", maintainer())
    upload = shown.split('id="h-upload"', 1)[1].split("</section>", 1)[0]
    assert 'data-op="upload-' + "ab" * 16 + '"' in upload and 'value="38"' in upload and "Uploading" in upload
    assert "goes on in the browser that began it" in upload
    # Watched while it uploads: its bar follows /progress, its end loads the page again.
    watch = shown.split('data-watch="', 1)[1].split('"', 1)[0].split()
    assert "upload-" + "ab" * 16 + "=" in watch and "data-poll" in shown
    packs = page(site, "/s/main/packs", maintainer()).split('id="h-upload"', 1)[1].split("</section>", 1)[0]
    assert 'value="72"' in packs and "Paused" in packs and 'value="38"' not in packs
    assert "goes on in the browser that began it" not in page(site, "/s/main/packs", family())


# A form's answer.


def test_a_refusal_looks_apart_from_a_success(site: Portal) -> None:
    refused = page(site, "/s/main/access?m=confirm_mismatch", maintainer())
    assert re.search(r'<section class="card msg refused" role="status">', refused)
    done = page(site, "/servers?m=create_asked", maintainer())
    assert '<section class="card msg" role="status">' in done and "msg refused" not in done


# The authenticator step of a password sign-in.


def test_the_authenticator_step_takes_the_focus_and_says_how_back(site: Portal, issuer: Issuer) -> None:
    account_id, login, cookie = friend_with_password(site, issuer)
    add_totp(site, account_id, cookie)
    shown = text(password_sign_in(site, login, now=NOW + 60))
    field = re.search(r'<input type="text" id="totp-code"[^>]*>', shown)
    assert field is not None and "autofocus" in field.group(0)
    assert "changes every 30 seconds" in shown and "Ask an admin to remove the authenticator" in shown
    assert '<a href="/signin">' in shown
