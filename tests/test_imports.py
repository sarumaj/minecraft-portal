"""The world import page and its writer (imports): the maintainers' page with the upload and the
imports' states (the host's status file, read as untrusted), the upload (streamed, capped, its
first bytes a zip's or a gzip's, the token before the file, placed whole with its request beside
it, nothing left of a refused one) and the cancellation of a waiting import."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import gzip
import json
import os
import pathlib
from typing import Any

import pytest
from conftest import (
    upload_path,
    NOW,
    SECRET,
    Portal,
    family,
    handle,
    maintainer,
    multipart,
    routes_of,
    stranger,
    text,
    world_zip,
)

from minecraft_portal import app as portal
from minecraft_portal import imports
from minecraft_portal.security import make_token

TAR_GZ = gzip.compress(b"world/level.dat" + b"\0" * 2000)


def names(site: Portal) -> list[str]:
    return sorted(path.name for path in (site.folder("imports")).iterdir())


def requests(site: Portal) -> list[dict[str, Any]]:
    folder = site.folder("imports")
    return [json.loads((folder / name).read_text()) for name in names(site) if name.endswith(".json")]


def status(site: Portal, entries: dict[str, Any]) -> None:
    (site.folder("import-status") / "status.json").write_text(json.dumps({"imports": entries}))


def uploaded(site: Portal, now: float = NOW, parts: tuple[str, ...] = ("players",)) -> str:
    response = site.import_upload(maintainer(), "Old world.zip", world_zip(), parts, now=now)
    assert response.headers["location"] == "/s/main/import?m=import_uploaded"
    return max(name.removesuffix(".json") for name in names(site) if name.endswith(".json"))


# The page.


def test_the_maintainers_get_the_page_with_the_upload_and_what_to_bring(site: Portal) -> None:
    page = text(site.get("/s/main/import", maintainer()))
    assert (
        'action="/import/upload?server=main&amp;instance=0123456789abcdef0123456789abcdef"' in page
        and 'enctype="multipart/form-data"' in page
    )
    for part in imports.PARTS:
        assert f'name="part" value="{part}"' in page
    # The token comes before the choices, the file last: the token is read before the file.
    assert page.index('name="token"') < page.index('name="part"') < page.index('name="file"')
    assert 'value="settings">' in page and 'value="players" checked>' in page
    assert "No world has been imported yet." in page
    assert '<a href="/s/main/import" aria-current="page">' in page and "<span>Import</span>" in page


def test_the_family_and_strangers_get_no_import_page_or_link(site: Portal) -> None:
    response = site.get("/s/main/import", family())
    assert response.status == 403 and "maintainers only" in text(response)
    assert site.get("/s/main/import", stranger()).status == 403
    assert site.get("/s/main/import", {}).status == 403
    assert 'href="/s/main/import"' not in text(site.get("/s/main/packs", family()))
    assert 'href="/s/main/import"' in text(site.get("/s/main/join", maintainer()))


def test_the_imports_are_listed_newest_first_with_the_hosts_states(site: Portal) -> None:
    first = uploaded(site, NOW - 7200)
    second = uploaded(site, NOW - 3600, parts=("players", "dimensions", "mods", "settings"))
    third = uploaded(site, NOW)
    status(
        site,
        {
            first: {"state": "done", "message": "done", "notes": ["offline_players", "nonsense"]},
            second: {"state": "failed", "message": "<script>"},
            "garbage": {"state": "done"},
            third: {"state": "invented"},
        },
    )
    page = text(site.get("/s/main/import", maintainer()))
    assert page.index("2026-12-14 10:00") < page.index("2026-12-14 09:00") < page.index("2026-12-14 08:00")
    assert "The server runs the imported world." in page and "offline mode" in page
    # A message the page does not know is shown as no details; an unknown state as waiting.
    assert "<script>" not in page and "No details." in page
    assert ">failed<" in page and ">done<" in page and ">waiting<" in page
    assert "Brings: map, players, Nether and End, mods&#39; data, settings" in page
    # Only the waiting one can be cancelled.
    assert page.count('action="/import/cancel"') == 1 and f'name="id" value="{third}"' in page


@pytest.mark.parametrize("content", [b"not json", b"[1]", b'{"imports": []}', b"x" * 1_000_001])
def test_a_status_file_not_as_it_should_be_shows_every_import_waiting(site: Portal, content: bytes) -> None:
    uploaded(site)
    (site.folder("import-status") / "status.json").write_bytes(content)
    assert ">waiting<" in text(site.get("/s/main/import", maintainer()))


def test_requests_not_as_written_here_are_left_out(site: Portal) -> None:
    import_id = uploaded(site)
    folder = site.folder("imports")
    (folder / "20261224T000000Z-00000000.json").write_text('{"id": "other"}')
    (folder / "20261224T000000Z-11111111.json").write_text("[")
    (folder / "notes.json").write_text("{}")
    (folder / "20261224T000000Z-22222222.json").symlink_to(folder / f"{import_id}.json")
    found = imports.list_imports(folder, site.folder("import-status") / "status.json")
    assert [item.id for item in found] == [import_id]


def test_a_missing_imports_folder_is_a_503(site: Portal) -> None:
    (site.folder("imports")).rename(site.root / "gone")
    assert site.get("/s/main/import", maintainer()).status == 503


# Uploads.


def test_a_maintainer_uploads_a_zip_with_its_request_beside_it(site: Portal) -> None:
    content = world_zip()
    response = site.import_upload(maintainer(), "Old world (Aternos).zip", content, ("players", "settings", "x"))
    assert (response.status, response.headers["location"]) == (303, "/s/main/import?m=import_uploaded")
    [request] = requests(site)
    import_id = request["id"]
    assert imports.ID.fullmatch(import_id) and import_id.startswith("20261214T100000Z-")
    assert names(site) == [f"{import_id}.json", f"{import_id}.zip"]
    assert request == {
        "id": import_id,
        "server": "main",
        "instance": "0123456789abcdef0123456789abcdef",
        "archive": f"{import_id}.zip",
        "format": "zip",
        "name": "Old world (Aternos).zip",
        "size": len(content),
        "parts": ["map", "players", "settings"],
        "player": "",
        "by": "oscar",
        "created": "2026-12-14T10:00:00Z",
    }
    archive = site.folder("imports") / f"{import_id}.zip"
    assert archive.read_bytes() == content
    assert os.stat(archive).st_mode & 0o777 == 0o640
    assert os.stat(site.folder("imports") / f"{import_id}.json").st_mode & 0o777 == 0o640


@pytest.mark.parametrize("filename", ["backup.tar.gz", "backup.TGZ"])
def test_a_tar_gz_is_taken_too(site: Portal, filename: str) -> None:
    assert site.import_upload(maintainer(), filename, TAR_GZ).headers["location"] == "/s/main/import?m=import_uploaded"
    [request] = requests(site)
    assert (request["format"], request["archive"]) == ("tar.gz", request["id"] + ".tar.gz")
    assert request["parts"] == ["map"]


@pytest.mark.parametrize(
    ("filename", "content", "message"),
    [
        ("world.zip", b"not an archive at all", "import_archive"),
        ("world.zip", TAR_GZ, "import_archive"),
        ("world.tar.gz", world_zip(), "import_archive"),
        ("world.zip", b"PK", "import_archive"),
        ("world.tar", TAR_GZ, "import_filename"),
        ("../world.zip", world_zip(), "import_filename"),
        (".world.zip", world_zip(), "import_filename"),
        ("a..b.zip", world_zip(), "import_filename"),
        ("wörld.zip", world_zip(), "import_filename"),
        ("world.zip.exe", world_zip(), "import_filename"),
        ("", b"", "import_nofile"),
    ],
)
def test_an_upload_that_is_no_archive_or_not_allowed_is_refused_and_leaves_nothing(
    site: Portal, filename: str, content: bytes, message: str
) -> None:
    response = site.import_upload(maintainer(), filename, content)
    assert response.headers["location"] == f"/s/main/import?m={message}"
    assert names(site) == []


def test_an_upload_needs_its_own_token_before_the_file(site: Portal) -> None:
    assert site.import_upload(maintainer(), "w.zip", world_zip(), token="bad").headers["location"] == (
        "/s/main/import?m=token"
    )
    packs_token = make_token(SECRET, "packs", "oscar", NOW)
    assert site.import_upload(maintainer(), "w.zip", world_zip(), token=packs_token).headers["location"] == (
        "/s/main/import?m=token"
    )
    body, kind = multipart([("token", None, make_token(SECRET, "import", "oscar", NOW).encode())])
    headers = maintainer() | {"content-type": kind, "sec-fetch-site": "same-origin"}
    assert handle(site.imports, "POST", upload_path("/import/upload", "main"), headers, body).headers["location"] == (
        "/s/main/import?m=import_nofile"
    )
    assert names(site) == []


def test_the_parts_are_taken_wherever_they_come_and_long_ones_are_dropped(site: Portal) -> None:
    token = make_token(SECRET, "import", "oscar", NOW).encode()
    body, kind = multipart(
        [("token", None, token), ("part", None, b"mods" + b"x" * 100), ("part", None, b"dimensions")],
        [("file", "w.zip", world_zip()), ("part", "", b"players")],
    )
    body = body.replace(b'name="part"; filename=""', b'name="part"').replace(
        b"Content-Type: application/octet-stream\r\n\r\nplayers", b"\r\nplayers"
    )
    headers = maintainer() | {"content-type": kind, "sec-fetch-site": "same-origin"}
    assert handle(site.imports, "POST", upload_path("/import/upload", "main"), headers, body).status == 303
    assert requests(site)[0]["parts"] == ["map", "players", "dimensions"]


def test_an_upload_larger_than_its_cap_is_refused(site: Portal) -> None:
    config = dataclasses.replace(routes_of(site.imports).config, max_import=1000)
    app = portal.create_app(config)
    body, kind = multipart(
        [("token", None, make_token(SECRET, "import", "oscar", NOW).encode())],
        [("file", "w.zip", world_zip({"region/r.0.0.mca": os.urandom(5000)}))],
    )
    headers = maintainer() | {"content-type": kind, "sec-fetch-site": "same-origin"}
    assert (
        handle(app, "POST", upload_path("/import/upload", "main"), headers, body).headers["location"]
        == "/s/main/import?m=large"
    )
    assert names(site) == []
    assert handle(app, "POST", upload_path("/import/upload", "main"), headers, b"", length=70_000).status == 413


def test_an_upload_without_room_is_refused(site: Portal) -> None:
    app = portal.create_app(dataclasses.replace(routes_of(site.imports).config, min_free=10**18))
    body, kind = multipart([("token", None, b"x")], [("file", "w.zip", world_zip())])
    headers = maintainer() | {"content-type": kind, "sec-fetch-site": "same-origin"}
    assert (
        handle(app, "POST", upload_path("/import/upload", "main"), headers, body).headers["location"]
        == "/s/main/import?m=space"
    )


def test_no_more_imports_while_enough_wait(site: Portal) -> None:
    done = uploaded(site, NOW - 300)
    for offset in range(imports.WAITING_MAX - 1):
        uploaded(site, NOW - 200 + offset)
    status(site, {done: {"state": "done", "message": "done"}})
    uploaded(site, NOW - 100)
    response = site.import_upload(maintainer(), "w.zip", world_zip())
    assert response.headers["location"] == "/s/main/import?m=import_waiting"
    assert len(requests(site)) == imports.WAITING_MAX + 1


def test_one_upload_at_a_time(site: Portal) -> None:
    with routes_of(site.imports).uploading:
        assert site.import_upload(maintainer(), "w.zip", world_zip()).headers["location"] == "/s/main/import?m=busy"
    assert names(site) == []


@pytest.mark.parametrize("headers", [family(), stranger(), {}])
def test_only_a_maintainer_uploads_or_cancels(site: Portal, headers: dict[str, str]) -> None:
    import_id = uploaded(site)
    assert site.import_upload(headers, "w.zip", world_zip()).status == 403
    assert site.post("/import/cancel", headers, id=import_id).status == 403
    assert len(requests(site)) == 1 and f"{import_id}.cancel" not in names(site)


def test_an_upload_or_a_cancel_from_another_site_is_refused(site: Portal) -> None:
    import_id = uploaded(site)
    cross = maintainer() | {"sec-fetch-site": "cross-site"}
    body, kind = multipart([("token", None, b"x")], [("file", "w.zip", world_zip())])
    assert (
        handle(site.imports, "POST", upload_path("/import/upload", "main"), cross | {"content-type": kind}, body).status
        == 403
    )
    assert site.post("/import/cancel", cross, id=import_id).status == 403
    assert f"{import_id}.cancel" not in names(site)


def test_a_broken_body_leaves_nothing(site: Portal) -> None:
    body, kind = multipart(
        [("token", None, make_token(SECRET, "import", "oscar", NOW).encode())], [("file", "w.zip", world_zip())]
    )
    headers = maintainer() | {"content-type": kind, "sec-fetch-site": "same-origin"}
    response = handle(
        site.imports, "POST", upload_path("/import/upload", "main"), headers, body[: len(body) // 2], length=len(body)
    )
    assert response.status == 400
    assert names(site) == []


def test_a_request_that_cannot_be_written_takes_its_archive_away(site: Portal, monkeypatch: pytest.MonkeyPatch) -> None:
    real_link = os.link

    def link(source: str, target: str, **kwargs: Any) -> None:
        if target.endswith(".json"):
            raise OSError("the disk is full")
        real_link(source, target, **kwargs)

    monkeypatch.setattr(imports.os, "link", link)
    assert site.import_upload(maintainer(), "w.zip", world_zip()).status == 500
    assert names(site) == []


def test_a_stale_broken_off_upload_is_removed_at_the_next(site: Portal) -> None:
    folder = site.folder("imports")
    stale, fresh = folder / ".incoming-0123456789abcdef", folder / ".incoming-fedcba9876543210.json"
    for path, age in ((stale, 2 * 86400), (fresh, 60)):
        path.write_bytes(b"x")
        os.utime(path, (NOW - age, NOW - age))
    uploaded(site)
    assert not stale.exists() and fresh.exists()


def test_an_archive_whose_request_was_never_written_is_removed_after_a_day(site: Portal) -> None:
    folder = site.folder("imports")
    orphan, young = folder / "20261201T000000Z-00000000.zip", folder / "20261214T095000Z-00000000.tar.gz"
    for path, age in ((orphan, 2 * 86400), (young, 600)):
        path.write_bytes(b"PK\x03\x04")
        os.utime(path, (NOW - age, NOW - age))
    import_id = uploaded(site)
    archive = folder / f"{import_id}.zip"
    os.utime(archive, (NOW - 3 * 86400, NOW - 3 * 86400))
    uploaded(site, NOW + 1)
    assert not orphan.exists() and young.exists() and archive.exists()


def test_a_status_with_notes_that_are_no_text_is_read(site: Portal) -> None:
    import_id = uploaded(site)
    status(site, {import_id: {"state": "done", "message": {}, "notes": [{}, ["x"], "no_players"]}})
    page = text(site.get("/s/main/import", maintainer()))
    assert "The archive had no players&#39; data." in page and "No details." in page


def test_an_upload_gets_the_imports_deadline(site: Portal, monkeypatch: pytest.MonkeyPatch) -> None:
    app = portal.create_app(dataclasses.replace(routes_of(site.imports).config, import_seconds=-1))
    body, kind = multipart(
        [("token", None, make_token(SECRET, "import", "oscar", NOW).encode())], [("file", "w.zip", world_zip())]
    )
    headers = maintainer() | {"content-type": kind, "sec-fetch-site": "same-origin"}
    monkeypatch.setattr(portal, "REQUEST_SECONDS", 3600)
    assert handle(app, "POST", upload_path("/import/upload", "main"), headers, body).status == 400
    assert names(site) == []


# Cancellations.


def test_a_maintainer_cancels_a_waiting_import(site: Portal) -> None:
    import_id = uploaded(site)
    response = site.post("/import/cancel", maintainer(), id=import_id)
    assert (response.status, response.headers["location"]) == (303, "/s/main/import?m=import_cancelled")
    marker = site.folder("imports") / f"{import_id}.cancel"
    assert marker.is_file() and marker.stat().st_size == 0
    page = text(site.get("/s/main/import", maintainer()))
    assert "Cancelled; the server passes over it." in page and 'action="/import/cancel"' not in page
    # Twice is still cancelled.
    assert (
        site.post("/import/cancel", maintainer(), id=import_id).headers["location"]
        == "/s/main/import?m=import_cancelled"
    )


@pytest.mark.parametrize("state", ["running", "done", "failed", "cancelled"])
def test_an_import_that_no_longer_waits_is_not_cancelled(site: Portal, state: str) -> None:
    import_id = uploaded(site)
    status(site, {import_id: {"state": state, "message": state}})
    assert site.post("/import/cancel", maintainer(), id=import_id).headers["location"] == (
        "/s/main/import?m=import_notqueued"
    )
    assert f"{import_id}.cancel" not in names(site)


@pytest.mark.parametrize("import_id", ["", "20261224T000000Z-00000000", "../imports", "x.json"])
def test_a_cancel_of_no_listed_import_is_refused(site: Portal, import_id: str) -> None:
    uploaded(site)
    assert (
        site.post("/import/cancel", maintainer(), id=import_id).headers["location"] == "/s/main/import?m=import_missing"
    )
    assert not [name for name in names(site) if name.endswith(".cancel")]


def test_a_cancel_needs_its_token(site: Portal) -> None:
    import_id = uploaded(site)
    assert site.post("/import/cancel", maintainer(), token="x", id=import_id).headers["location"] == (
        "/s/main/import?m=token"
    )
    assert site.post("/import/cancel", maintainer(), purpose="import", id=import_id).headers["location"] == (
        "/s/main/import?m=token"
    )


# The pieces.


def test_the_request_reader_checks_every_field(tmp_path: pathlib.Path) -> None:
    import_id = "20261224T000000Z-0123abcd"
    good = {
        "id": import_id,
        "archive": f"{import_id}.zip",
        "format": "zip",
        "name": "w.zip",
        "size": 1,
        "parts": ["map"],
        "by": "oscar",
        "created": "2026-12-24T00:00:00Z",
    }
    path = tmp_path / f"{import_id}.json"
    path.write_text(json.dumps(good))
    assert imports.read_request(tmp_path, import_id) == good
    for change in ({"format": "rar"}, {"archive": "x.zip"}, {"parts": ["map", "all"]}, {"size": "1"}):
        path.write_text(json.dumps(good | change))
        assert imports.read_request(tmp_path, import_id) is None
    assert imports.read_request(tmp_path, "20261224T000000Z-ffffffff") is None


def test_a_singleplayer_worlds_owner_is_named_on_the_form(site: Portal) -> None:
    token = make_token(SECRET, "import", "oscar", NOW).encode()
    fields: list[tuple[str, str | None, bytes]] = [
        ("token", None, token),
        ("part", None, b"players"),
        ("player", None, b" Alice_1 "),
    ]
    body, kind = multipart(fields, [("file", "Realm.zip", world_zip())])
    headers = maintainer() | {"content-type": kind, "sec-fetch-site": "same-origin"}
    assert handle(site.imports, "POST", upload_path("/import/upload", "main"), headers, body).headers["location"] == (
        "/s/main/import?m=import_uploaded"
    )
    assert requests(site)[0]["player"] == "Alice_1"
    assert 'name="player"' in text(site.get("/s/main/import", maintainer()))


@pytest.mark.parametrize("player", [b"ab", b"a b", b"<script>", b"x" * 17])
def test_a_name_that_is_no_minecraft_name_is_refused(site: Portal, player: bytes) -> None:
    token = make_token(SECRET, "import", "oscar", NOW).encode()
    body, kind = multipart([("token", None, token), ("player", None, player)], [("file", "w.zip", world_zip())])
    headers = maintainer() | {"content-type": kind, "sec-fetch-site": "same-origin"}
    assert handle(site.imports, "POST", upload_path("/import/upload", "main"), headers, body).headers["location"] == (
        "/s/main/import?m=import_player"
    )
    assert names(site) == []


def test_a_bedrock_world_and_the_player_notes_have_their_texts(site: Portal) -> None:
    import_id = uploaded(site)
    status(site, {import_id: {"state": "failed", "message": "bedrock_world", "notes": ["player_pending"]}})
    page = text(site.get("/s/main/import", maintainer()))
    assert "Bedrock world" in page and "Chunker" in page and "not known yet" in page
