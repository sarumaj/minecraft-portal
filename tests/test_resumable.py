"""Resumable uploads (resumable.py): a pack's or a world's file sent in chunks, each checked by
its SHA-256 and written only at the offset the partial file has; the upload's ticket binds it to
the person, the server, its instance and the writer and expires; the whole file is checked and
placed as a one-form upload is; abandoned uploads are removed; the pages list them."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import base64
import dataclasses
import hashlib
import json
import os
import urllib.parse
from typing import Any

from conftest import (
    INSTANCES,
    NOW,
    PEOPLE,
    SECRET,
    Portal,
    family,
    handle,
    maintainer,
    modpack,
    multipart,
    people,
    routes_of,
    text,
    upload_path,
    world_zip,
)
from flask import Flask

from minecraft_portal import app as portal
from minecraft_portal import resumable
from minecraft_portal.security import make_token

CHUNK = 1000


def address(page: str, step: str, server: str = "main") -> str:
    path = "/packs/upload" if page == "packs" else "/import/upload"
    query = {"server": server, "instance": INSTANCES.get(server, ""), "step": step}
    return f"{path}?{urllib.parse.urlencode(query)}"


def writer(site: Portal, page: str) -> Flask:
    return site.packs if page == "packs" else site.imports


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def answer(reply: Any) -> dict[str, Any]:
    return json.loads(reply.body)


def start(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    site: Portal,
    content: bytes,
    name: str = "Family.mrpack",
    page: str = "packs",
    headers: dict[str, str] | None = None,
    now: float = NOW,
    **fields: Any,
) -> Any:
    who = headers or maintainer()
    purpose = "packs" if page == "packs" else "import"
    form = {
        "token": make_token(SECRET, purpose, who.get("remote-user", ""), now),
        "name": name,
        "size": len(content),
        "head": digest(content[: resumable.HEAD_BYTES]),
    } | fields
    all_headers = who | {"content-type": "application/json", "sec-fetch-site": "same-origin"}
    return handle(writer(site, page), "POST", address(page, "start"), all_headers, json.dumps(form).encode(), now)


def send(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    site: Portal,
    ticket: str,
    offset: int,
    data: bytes,
    page: str = "packs",
    sha: str | None = None,
    headers: dict[str, str] | None = None,
    now: float = NOW,
) -> Any:
    all_headers = (headers or maintainer()) | {
        "content-type": "application/octet-stream",
        "sec-fetch-site": "same-origin",
        "x-upload-ticket": ticket,
        "x-upload-offset": str(offset),
        "x-chunk-sha256": sha or digest(data),
    }
    return handle(writer(site, page), "POST", address(page, "chunk"), all_headers, data, now)


def bare(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    site: Portal,
    step: str,
    ticket: str,
    page: str = "packs",
    headers: dict[str, str] | None = None,
    now: float = NOW,
    server: str = "main",
) -> Any:
    all_headers = (headers or maintainer()) | {"sec-fetch-site": "same-origin", "x-upload-ticket": ticket}
    return handle(writer(site, page), "POST", address(page, step, server), all_headers, b"", now)


def upload_all(site: Portal, ticket: str, content: bytes, page: str = "packs", first: int = 0) -> None:
    for offset in range(first, len(content), CHUNK):
        reply = send(site, ticket, offset, content[offset : offset + CHUNK], page)
        assert reply.status == 200 and answer(reply)["offset"] == min(offset + CHUNK, len(content))


def partials(site: Portal, function: str = "packs") -> list[str]:
    return sorted(name for name in os.listdir(site.folder(function)) if name.startswith(".resume-"))


def test_a_pack_uploaded_in_chunks_is_placed_whole(site: Portal) -> None:
    content = modpack(extra={"overrides/a.bin": os.urandom(2500)})
    started = start(site, content)
    assert started.status == 200 and started.headers["content-type"] == "application/json"
    body = answer(started)
    assert body["offset"] == 0 and body["chunk"] == resumable.CHUNK_BYTES
    # Hidden and .mrpack, named for its id and size alone: the pack job passes over it and keeps it.
    [name] = partials(site)
    assert name.startswith(".resume-") and name.endswith(f"-{len(content)}.mrpack")
    upload_all(site, body["ticket"], content)
    done = bare(site, "finish", body["ticket"])
    assert answer(done) == {"next": "/s/main/packs?m=uploaded"}
    assert (site.packs_dir / "Family.mrpack").read_bytes() == content and not partials(site)


def test_an_upload_goes_on_from_where_the_portal_has_it(site: Portal) -> None:
    content = modpack(extra={"overrides/a.bin": os.urandom(3000)})
    ticket = answer(start(site, content))["ticket"]
    assert send(site, ticket, 0, content[:CHUNK]).status == 200
    # The page left and come back: the status tells the offset and the digest of what it has.
    status = answer(bare(site, "status", ticket))
    assert status == {"offset": CHUNK, "tail": digest(content[:CHUNK])}
    # A chunk sent again, or one ahead: refused with the offset to go on from, nothing written.
    for offset in (0, 2 * CHUNK):
        reply = send(site, ticket, offset, content[offset : offset + CHUNK])
        assert (reply.status, answer(reply)) == (409, {"error": "resume_offset", "offset": CHUNK})
    # A chunk that does not arrive right (its digest another): not kept.
    reply = send(site, ticket, CHUNK, content[CHUNK : 2 * CHUNK], sha="0" * 64)
    assert (reply.status, answer(reply)["offset"]) == (409, CHUNK)
    assert answer(bare(site, "status", ticket))["offset"] == CHUNK
    upload_all(site, ticket, content, first=CHUNK)
    assert answer(bare(site, "finish", ticket))["next"] == "/s/main/packs?m=uploaded"


def test_a_ticket_is_the_persons_the_servers_and_the_writers_alone(site: Portal) -> None:
    content = modpack()
    ticket = answer(start(site, content))["ticket"]
    # Another maintainer: the ticket is not theirs.
    people(site.root, PEOPLE | {"mara": {"groups": ["family", "maintainers"]}})
    other = {"remote-user": "mara", "remote-groups": "family,maintainers", "host": "mc.example.org"}
    assert answer(send(site, ticket, 0, content, headers=other))["error"] == "resume_ticket"
    assert answer(bare(site, "status", ticket, server="creative"))["error"] == "resume_ticket"
    assert answer(bare(site, "status", ticket, page="import"))["error"] == "resume_ticket"
    payload, mac = ticket.split(".")
    forged = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))) | {"size": 10**9}
    tampered = base64.urlsafe_b64encode(json.dumps(forged).encode()).rstrip(b"=").decode() + "." + mac
    assert answer(bare(site, "status", tampered))["error"] == "resume_ticket"
    # None of them touched the upload.
    assert answer(bare(site, "status", ticket))["offset"] == 0 and len(partials(site)) == 1


def test_a_ticket_expires_and_an_abandoned_upload_is_removed(site: Portal) -> None:
    content = modpack()
    ticket = answer(start(site, content))["ticket"]
    late = NOW + resumable.TICKET_SECONDS + 1
    reply = bare(site, "status", ticket, now=late)
    assert answer(reply) == {"error": "resume_expired", "next": "/s/main/packs?m=resume_expired"}
    assert not partials(site)
    # Another left a day without a byte: the next start removes it.
    answer(start(site, content))
    [name] = partials(site)
    old = NOW - resumable.IDLE_SECONDS - 10
    os.utime(site.folder("packs") / name, (old, old))
    answer(start(site, content, name="Other.mrpack"))
    assert len(partials(site)) == 1 and partials(site) != [name]


def test_the_start_checks_the_form_as_an_upload_is(site: Portal) -> None:
    content = modpack()
    assert answer(start(site, content, token="x"))["error"] == "token"
    assert answer(start(site, content, name="../evil.mrpack"))["error"] == "filename"
    assert answer(start(site, content, size=0))["error"] == "nofile"
    assert answer(start(site, content, size=10**12))["error"] == "large"
    assert answer(start(site, content, head="nothex"))["error"] == "resume_ticket"
    assert answer(start(site, content, headers=family()))["error"] == "forbidden"
    assert not partials(site)
    # From another site, or no JSON: refused before anything.
    headers = maintainer() | {"content-type": "application/json", "sec-fetch-site": "cross-site"}
    assert handle(site.packs, "POST", address("packs", "start"), headers, b"{}").status == 403
    headers = maintainer() | {"content-type": "text/plain", "sec-fetch-site": "same-origin"}
    assert handle(site.packs, "POST", address("packs", "start"), headers, b"{}").status == 400


def test_room_and_the_number_of_unfinished_uploads_are_kept(site: Portal) -> None:
    content = modpack()
    for index in range(resumable.OPEN_MAX):
        assert start(site, content, name=f"P{index}.mrpack").status == 200
    assert answer(start(site, content, name="More.mrpack"))["error"] == "resume_limit"
    app = portal.create_app(dataclasses.replace(routes_of(site.packs).config, min_free=10**18))
    form = {"token": make_token(SECRET, "packs", "oscar", NOW), "name": "a.mrpack", "size": 10, "head": "0" * 64}
    headers = maintainer() | {"content-type": "application/json", "sec-fetch-site": "same-origin"}
    reply = handle(app, "POST", address("packs", "start"), headers, json.dumps(form).encode())
    assert answer(reply)["error"] in ("space", "resume_limit")


def test_the_room_an_unfinished_upload_still_needs_is_kept_from_a_form_upload(site: Portal) -> None:
    size = 1_500_000
    ticket = answer(start(site, b"\0" * size, name="Big.mrpack"))["ticket"]
    send(site, ticket, 0, b"\0" * CHUNK)
    assert resumable.reserved(site.folder("packs")) == size - CHUNK
    # A one-form upload that fits the disk alone, but not with the room kept: refused.
    folder = site.folder("packs")
    config = routes_of(site.packs).config
    free = portal.packs.free_bytes(folder)
    app = portal.create_app(dataclasses.replace(config, min_free=free - size // 2))
    body, kind = multipart(
        [("token", None, make_token(SECRET, "packs", "oscar", NOW).encode())], [("file", "a.mrpack", modpack())]
    )
    headers = maintainer() | {"content-type": kind, "sec-fetch-site": "same-origin"}
    reply = handle(app, "POST", upload_path("/packs/upload", "main"), headers, body)
    assert reply.headers["location"] == "/s/main/packs?m=space"


def test_the_finish_needs_the_whole_file_and_the_one_begun(site: Portal) -> None:
    content = modpack(extra={"overrides/a.bin": os.urandom(1500)})
    ticket = answer(start(site, content))["ticket"]
    send(site, ticket, 0, content[:CHUNK])
    reply = bare(site, "finish", ticket)
    assert (reply.status, answer(reply)["offset"]) == (409, CHUNK)
    # Another file of the same size than the one whose first bytes the ticket names: nothing kept.
    other = bytearray(content)
    other[5] ^= 0xFF
    ticket = answer(start(site, content, name="Two.mrpack"))["ticket"]
    upload_all(site, ticket, bytes(other))
    assert answer(bare(site, "finish", ticket))["next"] == "/s/main/packs?m=resume_mismatch"
    assert not (site.packs_dir / "Two.mrpack").exists() and len(partials(site)) == 1


def test_a_whole_file_that_is_no_modpack_is_refused_and_removed(site: Portal) -> None:
    content = b"PK\x03\x04" + os.urandom(2000)
    ticket = answer(start(site, content))["ticket"]
    upload_all(site, ticket, content)
    assert answer(bare(site, "finish", ticket))["next"] == "/s/main/packs?m=zip"
    assert not partials(site) and not (site.packs_dir / "Family.mrpack").exists()


def test_an_abort_removes_the_upload(site: Portal) -> None:
    ticket = answer(start(site, modpack()))["ticket"]
    assert answer(bare(site, "abort", ticket)) == {"next": "/s/main/packs?m=resume_aborted"}
    assert not partials(site)
    assert answer(bare(site, "status", ticket))["error"] == "resume_gone"


def test_a_world_uploaded_in_chunks_becomes_an_import_with_its_parts(site: Portal) -> None:
    content = world_zip({"world/region/r.0.0.mca": os.urandom(2500)})
    started = start(site, content, name="Old world.zip", page="import", parts=["players", "bogus"], player="Steve")
    ticket = answer(started)["ticket"]
    [name] = partials(site, "imports")
    assert not name.endswith(".mrpack")
    upload_all(site, ticket, content, page="import")
    assert answer(bare(site, "finish", ticket, page="import")) == {"next": "/s/main/import?m=import_uploaded"}
    [request_file] = [item for item in os.listdir(site.folder("imports")) if item.endswith(".json")]
    request = json.loads((site.folder("imports") / request_file).read_text())
    assert request["parts"] == ["map", "players"] and request["player"] == "Steve" and request["size"] == len(content)
    assert (site.folder("imports") / request["archive"]).read_bytes() == content
    assert not partials(site, "imports")


def test_a_world_that_is_not_its_kind_of_archive_is_refused(site: Portal) -> None:
    content = b"\x1f\x8b\x08" + os.urandom(100)
    ticket = answer(start(site, content, name="world.zip", page="import"))["ticket"]
    upload_all(site, ticket, content, page="import")
    assert answer(bare(site, "finish", ticket, page="import"))["next"] == "/s/main/import?m=import_archive"
    assert not partials(site, "imports")


def test_the_pages_list_an_unfinished_upload_for_those_who_may_upload(site: Portal) -> None:
    content = modpack(extra={"overrides/a.bin": os.urandom(3000)})
    ticket = answer(start(site, content))["ticket"]
    send(site, ticket, 0, content[:CHUNK])
    # Written just now (the test's time), then two minutes ago: uploading, then paused.
    [name] = partials(site)
    os.utime(site.folder("packs") / name, (NOW - 5, NOW - 5))
    found = json.loads(site.get("/progress", maintainer()).body)["ops"]
    [key] = [key for key in found if key.startswith("upload-")]
    assert found[key]["label"] == "Minecraft: modpack upload" and found[key]["href"] == "/s/main/packs"
    assert found[key]["percent"] == CHUNK * 100 // len(content) and found[key]["paused"] is False
    os.utime(site.folder("packs") / name, (NOW - 120, NOW - 120))
    later = json.loads(site.get("/progress", maintainer()).body)["ops"][key]
    assert later["paused"] is True and later["stage"].startswith("Paused")
    page = text(site.get("/s/main/join", maintainer()))
    assert "1 paused" in page
    assert not [key for key in json.loads(site.get("/progress", family()).body)["ops"] if key.startswith("upload-")]


def test_the_upload_forms_carry_the_resume_note() -> None:
    script = (resumable.__file__.rsplit("/", 1)[0]) + "/static/portal.js"
    with open(script, encoding="utf-8") as file:
        body = file.read()
    assert "X-Chunk-Sha256" in body and "localStorage" in body and '"target", "_blank"' in body


def test_a_step_never_reads_more_than_its_body_may_hold(site: Portal) -> None:
    ticket = answer(start(site, modpack()))["ticket"]
    headers = maintainer() | {"sec-fetch-site": "same-origin", "x-upload-ticket": ticket}
    # Refused by its length alone (no byte is sent: a read would fail as cut short).
    assert handle(site.packs, "POST", address("packs", "status"), headers, b"", length=10**6).status == 413
    headers |= {"content-type": "application/octet-stream", "x-upload-offset": "0", "x-chunk-sha256": "0" * 64}
    reply = handle(site.packs, "POST", address("packs", "chunk"), headers, b"", length=resumable.CHUNK_BYTES + 1)
    assert reply.status == 413 and len(partials(site)) == 1


def test_a_pack_name_taken_is_refused_at_the_start(site: Portal) -> None:
    (site.packs_dir / "family.mrpack").write_bytes(modpack())
    assert answer(start(site, modpack(), name="Family.mrpack"))["error"] == "exists"
    assert not partials(site)


def test_a_step_never_removes_an_upload_another_step_holds(site: Portal) -> None:
    content = modpack()
    ticket = answer(start(site, content))["ticket"]
    [name] = partials(site)
    with resumable.locked_path(site.folder("packs") / name):
        assert answer(bare(site, "abort", ticket))["error"] == "resume_busy"
        assert answer(bare(site, "status", ticket))["error"] == "resume_busy"
    assert partials(site) == [name] and answer(bare(site, "status", ticket))["offset"] == 0


def test_malformed_headers_are_refused_not_failed(site: Portal) -> None:
    ticket = answer(start(site, modpack()))["ticket"]
    for odd in ("é" * 10 + ".x", "a.b", "." * 50, "x" * 3000):
        reply = bare(site, "status", odd)
        assert reply.status == 409 and answer(reply)["error"] == "resume_ticket", odd
    reply = send(site, ticket, 10**40, b"x")
    assert reply.status == 409 and answer(reply)["error"] == "resume_chunk"
    assert len(partials(site)) == 1


def test_a_refusal_of_the_server_names_its_reason(site: Portal) -> None:
    ticket = answer(start(site, modpack()))["ticket"]
    app = portal.create_app(dataclasses.replace(routes_of(site.packs).config, read_only=True))
    headers = maintainer() | {"sec-fetch-site": "same-origin", "x-upload-ticket": ticket}
    reply = handle(app, "POST", address("packs", "finish"), headers)
    assert answer(reply) == {"error": "read_only", "next": "/s/main/packs?m=read_only"}
    # Read-only for a while: the unfinished upload stays.
    assert len(partials(site)) == 1


def test_the_room_kept_counts_every_servers_unfinished_uploads(site: Portal) -> None:
    size = 1_500_000
    answer(start(site, b"\0" * size, name="Big.mrpack"))
    free = portal.packs.free_bytes(site.folder("packs"))
    app = portal.create_app(dataclasses.replace(routes_of(site.packs).config, min_free=free - 2_000_000))
    form = {"token": make_token(SECRET, "packs", "oscar", NOW), "name": "b.mrpack", "size": size, "head": "0" * 64}
    headers = maintainer() | {"content-type": "application/json", "sec-fetch-site": "same-origin"}
    reply = handle(app, "POST", address("packs", "start", "creative"), headers, json.dumps(form).encode())
    # The creative server's folder alone would have room; with main's unfinished upload it has not.
    assert answer(reply)["error"] == "space" and len(partials(site)) == 1
