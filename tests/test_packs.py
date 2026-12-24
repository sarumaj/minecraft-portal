"""The pack page and its writer (packs): the listing with the server's pack from minecraft-pack's
CURRENT.txt, the downloads, and the maintainers' uploads (streamed, capped, a zip with a Minecraft
index, names allowed, no traversal, never over another file, placed whole) and deletions (never
the server's pack)."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import json
import os
import pathlib

import pytest
from conftest import upload_path, NOW, Portal, handle, routes_of, family, maintainer, modpack, multipart, stranger, text

from minecraft_portal import app as portal
from minecraft_portal import packs
from minecraft_portal.security import make_token


def put(site: Portal, name: str, content: bytes = b"", mtime: float = NOW) -> pathlib.Path:
    path = site.packs_dir / name
    path.write_bytes(content or modpack())
    os.utime(path, (mtime, mtime))
    return path


def current(site: Portal, name: str | None) -> None:
    text_ = f"The server runs {name}\n" if name else "The server has no modpack yet\n"
    (site.packs_dir / "CURRENT.txt").write_text(text_)


def names(site: Portal) -> list[str]:
    return sorted(p.name for p in site.packs_dir.iterdir())


# The page.


def test_the_page_shows_the_servers_pack_and_every_upload_newest_first(site: Portal) -> None:
    put(site, "Family 1.0.mrpack", mtime=NOW - 200)
    put(site, "Family-1.1.mrpack", mtime=NOW - 100)
    current(site, "Family-1.1.mrpack")
    page = text(site.get("/s/main/packs", family()))
    assert page.index("Family-1.1.mrpack") < page.index("Family 1.0.mrpack")
    assert 'href="/s/main/packs/Family%201.0.mrpack"' in page and "download" in page
    assert ">current<" in page
    # The family downloads only: no upload or delete form.
    assert "/packs/upload" not in page and "/packs/delete" not in page


def test_the_maintainers_get_the_upload_and_deletion_of_all_but_the_servers_pack(site: Portal) -> None:
    put(site, "a.mrpack", mtime=NOW - 200)
    put(site, "b.mrpack", mtime=NOW - 100)
    current(site, "b.mrpack")
    page = text(site.get("/s/main/packs", maintainer()))
    assert (
        'action="/packs/upload?server=main&amp;instance=0123456789abcdef0123456789abcdef"' in page
        and 'enctype="multipart/form-data"' in page
    )
    assert page.count('action="/packs/delete"') == 1
    assert 'name="name" value="a.mrpack"' in page


def test_a_newer_upload_is_marked_next_and_a_failed_one_failed(site: Portal) -> None:
    put(site, "a.mrpack", mtime=NOW - 200)
    put(site, "New Pack.mrpack", mtime=NOW - 100)
    current(site, "a.mrpack")
    assert ">next<" in text(site.get("/s/main/packs", family()))
    (site.folder("applied") / ".failed").write_text("New_Pack.mrpack")
    page = text(site.get("/s/main/packs", family()))
    assert ">failed<" in page and "did not start" in page


def test_no_pack_and_an_unknown_current_pack(site: Portal) -> None:
    assert "No modpack has been uploaded yet." in text(site.get("/s/main/packs", family()))
    put(site, "a.mrpack")
    page = text(site.get("/s/main/packs", maintainer()))
    assert "not known yet" in page
    # While the server's pack is not known, nothing may be deleted.
    assert "/packs/delete" not in page
    current(site, None)
    assert "The server has no modpack yet." in text(site.get("/s/main/packs", family()))


def test_hidden_files_links_folders_and_other_files_are_not_listed(site: Portal, tmp_path: pathlib.Path) -> None:
    put(site, "a.mrpack")
    put(site, ".incoming-0123456789abcdef.mrpack")
    (site.packs_dir / "notes.txt").write_text("x")
    (site.packs_dir / "dir.mrpack").mkdir()
    secret = tmp_path / "secret.mrpack"
    secret.write_text("secret")
    (site.packs_dir / "link.mrpack").symlink_to(secret)
    assert [p.name for p in packs.list_packs(site.packs_dir)] == ["a.mrpack"]
    assert site.get("/s/main/packs/link.mrpack", family()).status == 404
    assert site.get("/s/main/packs/.incoming-0123456789abcdef.mrpack", family()).status == 404


def test_the_page_is_for_the_family_and_the_maintainers_alone(site: Portal) -> None:
    put(site, "a.mrpack")
    assert site.get("/s/main/packs", stranger()).status == 403
    assert site.get("/s/main/packs/a.mrpack", stranger()).status == 403
    assert site.get("/s/main/packs", {}).status == 403


def test_a_message_after_a_form_is_a_fixed_text(site: Portal) -> None:
    assert "Uploaded." in text(site.get("/s/main/packs?m=uploaded", maintainer()))
    assert 'role="status"' not in text(site.get("/s/main/packs?m=nonsense", maintainer()))


# Downloads.


def test_a_download_is_the_file_as_an_attachment(site: Portal) -> None:
    content = modpack()
    put(site, "Family 1.0.mrpack", content)
    response = site.get("/s/main/packs/Family%201.0.mrpack", family())
    assert response.status == 200 and response.body == content
    assert response.headers["content-length"] == str(len(content))
    disposition = response.headers["content-disposition"]
    assert disposition.startswith('attachment; filename="Family 1.0.mrpack"')
    assert "filename*=UTF-8''Family%201.0.mrpack" in disposition
    assert response.headers["content-type"] == "application/x-modrinth-modpack+zip"


@pytest.mark.parametrize(
    "target",
    [
        "/s/main/packs/missing.mrpack",
        "/s/main/packs/..%2Fstatus%2Fstatus.json",
        "/s/main/packs/%2e%2e/requests",
        "/s/main/packs/%ff.mrpack",
        "/s/%2e%2e/packs/a.mrpack",
    ],
)
def test_a_download_of_anything_but_a_listed_pack_is_not_found(site: Portal, target: str) -> None:
    assert site.get(target, family()).status == 404


def test_a_legacy_name_with_odd_characters_downloads_with_a_safe_fallback(site: Portal) -> None:
    put(site, 'Fäm"ily.mrpack')
    response = site.get("/s/main/packs/F%C3%A4m%22ily.mrpack", family())
    assert response.status == 200
    assert 'filename="F_m_ily.mrpack"' in response.headers["content-disposition"]


# Uploads.


def test_a_maintainer_uploads_a_modpack(site: Portal) -> None:
    content = modpack()
    response = site.upload(maintainer(), "Family 1.2.mrpack", content)
    assert (response.status, response.headers["location"]) == (303, "/s/main/packs?m=uploaded")
    assert names(site) == ["Family 1.2.mrpack"]
    path = site.packs_dir / "Family 1.2.mrpack"
    assert path.read_bytes() == content
    assert os.stat(path).st_mode & 0o777 == 0o640


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"not a zip at all", "zip"),
        (modpack(index=False), "index"),
        (modpack(index=b"{not json"), "index"),
        (modpack(index=["a list"]), "index"),
        (modpack(index={"game": "terraria", "files": []}), "index"),
        (modpack(index={"game": "minecraft", "files": "x"}), "index"),
        (modpack(extra={"../evil.jar": b"x"}), "traversal"),
        (modpack(extra={"/etc/evil": b"x"}), "traversal"),
        (modpack(extra={"overrides\\..\\evil": b"x"}), "traversal"),
        (modpack(index={"game": "minecraft", "files": [{"path": "../../mods/x.jar"}]}), "traversal"),
        (modpack(index={"game": "minecraft", "files": [{"path": "C:/x.jar"}]}), "traversal"),
        (modpack(index={"game": "minecraft", "files": ["mods/x.jar"]}), "traversal"),
    ],
)
def test_an_upload_that_is_no_modpack_is_refused_and_leaves_nothing(site: Portal, content: bytes, message: str) -> None:
    response = site.upload(maintainer(), "x.mrpack", content)
    assert response.headers["location"] == f"/s/main/packs?m={message}"
    assert names(site) == []


@pytest.mark.parametrize(
    "filename",
    [
        "../x.mrpack",
        "a/b.mrpack",
        ".hidden.mrpack",
        "x.zip",
        "x.mrpack.exe",
        "a..b.mrpack",
        "-x.mrpack",
        "CURRENT.txt",
        "ä.mrpack",
        "x" * 100 + ".mrpack",
        'x".mrpack',
    ],
)
def test_an_upload_name_not_allowed_is_refused(site: Portal, filename: str) -> None:
    response = site.upload(maintainer(), filename, modpack())
    assert response.headers["location"] == "/s/main/packs?m=filename"
    assert names(site) == []


def test_an_upload_never_replaces_a_file_also_not_one_differing_in_case(site: Portal) -> None:
    put(site, "Family.mrpack", b"old")
    assert (
        site.upload(maintainer(), "family.MRPACK".replace("MRPACK", "mrpack"), modpack()).headers["location"]
        == "/s/main/packs?m=exists"
    )
    assert site.upload(maintainer(), "Family.mrpack", modpack()).headers["location"] == "/s/main/packs?m=exists"
    assert (site.packs_dir / "Family.mrpack").read_bytes() == b"old"
    assert names(site) == ["Family.mrpack"]


def test_an_upload_larger_than_the_cap_is_refused(site: Portal) -> None:
    small = dataclasses.replace(routes_of(site.packs).config, max_upload=1000)
    app = portal.create_app(small)
    big = modpack(extra={"overrides/big.bin": os.urandom(5000)})
    body, kind = multipart([("token", None, make_token(small.secret, "packs", "dawid", NOW).encode())])
    body, kind = multipart(
        [("token", None, make_token(small.secret, "packs", "dawid", NOW).encode())], [("file", "big.mrpack", big)]
    )
    headers = maintainer() | {"content-type": kind, "sec-fetch-site": "same-origin"}
    # Within the cap plus the form's overhead: read and refused as it arrives.
    response = handle(app, "POST", upload_path("/packs/upload", "main"), headers, body)
    assert response.headers["location"] == "/s/main/packs?m=large"
    assert names(site) == []
    # Far beyond: refused before a byte is read (none is sent: a read would fail as cut short).
    response = handle(app, "POST", upload_path("/packs/upload", "main"), headers, b"", length=70_000)
    assert response.status == 413


def test_an_upload_without_room_on_the_disk_is_refused(site: Portal) -> None:
    app = portal.create_app(dataclasses.replace(routes_of(site.packs).config, min_free=10**18))
    body, kind = multipart([("token", None, b"x")], [("file", "a.mrpack", modpack())])
    headers = maintainer() | {"content-type": kind, "sec-fetch-site": "same-origin"}
    response = handle(app, "POST", upload_path("/packs/upload", "main"), headers, body)
    assert response.headers["location"] == "/s/main/packs?m=space"


def test_an_upload_needs_the_token_before_the_file(site: Portal) -> None:
    assert site.upload(maintainer(), "a.mrpack", modpack(), token="bad").headers["location"] == "/s/main/packs?m=token"
    other = make_token(b"0123456789abcdef0123456789abcdef-test", "request", "dawid", NOW)
    assert site.upload(maintainer(), "a.mrpack", modpack(), token=other).headers["location"] == "/s/main/packs?m=token"
    # The file first, the token after it: refused before the file is written.
    body, kind = multipart([], [("file", "a.mrpack", modpack())])
    body = body.replace(b"--\r\n", b"\r\n") + b'Content-Disposition: form-data; name="token"\r\n\r\nx\r\n'
    headers = maintainer() | {"content-type": kind, "sec-fetch-site": "same-origin"}
    response = handle(site.packs, "POST", upload_path("/packs/upload", "main"), headers, body)
    assert response.headers["location"] == "/s/main/packs?m=token"
    assert names(site) == []


def test_an_upload_without_a_file_is_refused(site: Portal) -> None:
    assert site.upload(maintainer(), "", b"").headers["location"] == "/s/main/packs?m=nofile"
    token = make_token(b"0123456789abcdef0123456789abcdef-test", "packs", "dawid", NOW)
    body, kind = multipart([("token", None, token.encode())])
    headers = maintainer() | {"content-type": kind, "sec-fetch-site": "same-origin"}
    response = handle(site.packs, "POST", upload_path("/packs/upload", "main"), headers, body)
    assert response.headers["location"] == "/s/main/packs?m=nofile"


@pytest.mark.parametrize("headers", [family(), stranger(), {}])
def test_only_a_maintainer_uploads_or_deletes(site: Portal, headers: dict[str, str]) -> None:
    put(site, "a.mrpack")
    current(site, None)
    assert site.upload(headers, "b.mrpack", modpack()).status == 403
    assert site.post("/packs/delete", headers, name="a.mrpack").status == 403
    assert names(site) == ["CURRENT.txt", "a.mrpack"]


def test_an_upload_or_a_deletion_from_another_site_is_refused(site: Portal) -> None:
    put(site, "a.mrpack")
    current(site, None)
    cross = maintainer() | {"sec-fetch-site": "cross-site"}
    body, kind = multipart([("token", None, b"x")], [("file", "b.mrpack", modpack())])
    response = handle(site.packs, "POST", upload_path("/packs/upload", "main"), cross | {"content-type": kind}, body)
    assert response.status == 403
    assert site.post("/packs/delete", cross, name="a.mrpack").status == 403
    assert names(site) == ["CURRENT.txt", "a.mrpack"]


@pytest.mark.parametrize(
    "kind",
    ["text/plain", "multipart/form-data", "multipart/form-data; boundary="],
)
def test_an_upload_that_is_no_form_with_a_file_is_refused(site: Portal, kind: str) -> None:
    headers = maintainer() | {"content-type": kind, "sec-fetch-site": "same-origin"}
    response = handle(site.packs, "POST", upload_path("/packs/upload", "main"), headers, b"x")
    assert response.status == 415


def test_a_broken_body_leaves_nothing(site: Portal) -> None:
    token = make_token(b"0123456789abcdef0123456789abcdef-test", "packs", "dawid", NOW)
    body, kind = multipart([("token", None, token.encode())], [("file", "a.mrpack", modpack())])
    headers = maintainer() | {"content-type": kind, "sec-fetch-site": "same-origin"}
    # A body that ends early.
    response = handle(
        site.packs, "POST", upload_path("/packs/upload", "main"), headers, body[: len(body) // 2], length=len(body)
    )
    assert response.status == 400
    assert names(site) == []


def test_a_stale_broken_off_upload_is_removed_at_the_next(site: Portal) -> None:
    stale = put(site, ".incoming-0123456789abcdef.mrpack", b"x", mtime=NOW - 2 * 86400)
    fresh = put(site, ".incoming-fedcba9876543210.mrpack", b"x", mtime=NOW - 60)
    site.upload(maintainer(), "a.mrpack", modpack())
    assert not stale.exists() and fresh.exists()


def test_the_upload_is_the_newest_file_for_minecraft_pack(site: Portal) -> None:
    put(site, "old.mrpack", mtime=NOW - 1000)
    site.upload(maintainer(), "new.mrpack", modpack())
    assert [p.name for p in packs.list_packs(site.packs_dir)][0] == "new.mrpack"


# Deletions.


def test_a_maintainer_deletes_an_old_pack(site: Portal) -> None:
    put(site, "a.mrpack", mtime=NOW - 200)
    put(site, "b.mrpack", mtime=NOW - 100)
    current(site, "b.mrpack")
    response = site.post("/packs/delete", maintainer(), name="a.mrpack")
    assert (response.status, response.headers["location"]) == (303, "/s/main/packs?m=deleted")
    assert names(site) == ["CURRENT.txt", "b.mrpack"]


def test_the_servers_pack_is_never_deleted(site: Portal) -> None:
    put(site, "a.mrpack")
    current(site, "a.mrpack")
    assert site.post("/packs/delete", maintainer(), name="a.mrpack").headers["location"] == "/s/main/packs?m=current"
    # Also not when the server's pack is not known.
    (site.packs_dir / "CURRENT.txt").unlink()
    assert site.post("/packs/delete", maintainer(), name="a.mrpack").headers["location"] == "/s/main/packs?m=nocurrent"
    (site.packs_dir / "CURRENT.txt").write_text("garbage")
    assert site.post("/packs/delete", maintainer(), name="a.mrpack").headers["location"] == "/s/main/packs?m=nocurrent"
    assert (site.packs_dir / "a.mrpack").exists()


def test_a_newer_upload_not_yet_the_servers_may_be_deleted(site: Portal) -> None:
    put(site, "a.mrpack", mtime=NOW - 200)
    put(site, "broken.mrpack", mtime=NOW - 100)
    current(site, "a.mrpack")
    assert (
        site.post("/packs/delete", maintainer(), name="broken.mrpack").headers["location"] == "/s/main/packs?m=deleted"
    )


@pytest.mark.parametrize("name", ["missing.mrpack", "CURRENT.txt", "../requests/requests.json", "link.mrpack", ""])
def test_a_deletion_of_anything_but_a_listed_pack_is_refused(site: Portal, name: str, tmp_path: pathlib.Path) -> None:
    current(site, None)
    target = tmp_path / "target.mrpack"
    target.write_text("x")
    (site.packs_dir / "link.mrpack").symlink_to(target)
    assert site.post("/packs/delete", maintainer(), name=name).headers["location"] == "/s/main/packs?m=missing"
    assert target.exists() and (site.packs_dir / "CURRENT.txt").exists()


def test_a_deletion_needs_its_token(site: Portal) -> None:
    put(site, "a.mrpack")
    current(site, None)
    assert (
        site.post("/packs/delete", maintainer(), token="x", name="a.mrpack").headers["location"]
        == "/s/main/packs?m=token"
    )
    assert (site.packs_dir / "a.mrpack").exists()


# The pieces.


def test_minecraft_packs_copy_name_is_matched() -> None:
    assert packs.safe_name("New Pack (2).mrpack") == "New_Pack_2.mrpack"
    assert packs.safe_name("###.mrpack") == "modpack.mrpack"


def test_current_pack_reads_minecraft_packs_sentence(tmp_path: pathlib.Path) -> None:
    assert packs.current_pack(tmp_path) is None
    (tmp_path / "CURRENT.txt").write_text("The server runs A B.mrpack\n")
    assert packs.current_pack(tmp_path) == "A B.mrpack"
    (tmp_path / "CURRENT.txt").write_bytes(b"x" * 5000)
    assert packs.current_pack(tmp_path) is None


def test_the_failure_marker_is_optional(tmp_path: pathlib.Path) -> None:
    assert packs.failed_pack(None) == ""
    assert packs.failed_pack(tmp_path) == ""
    (tmp_path / ".failed").mkdir()
    assert packs.failed_pack(tmp_path) == ""


def test_a_huge_index_is_refused(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(packs, "INDEX_MAX", 100)
    path = tmp_path / "x.mrpack"
    path.write_bytes(modpack(index={"game": "minecraft", "files": [], "pad": "x" * 200}))
    assert packs.check_modpack(path) == "index"
    monkeypatch.setattr(packs, "ENTRIES_MAX", 0)
    assert packs.check_modpack(path) == "zip"


def test_a_valid_modpack_passes(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "x.mrpack"
    path.write_bytes(modpack(extra={"overrides/config/a.toml": b"x"}))
    assert packs.check_modpack(path) == ""
    path.write_bytes(modpack(index=json.loads(json.dumps({"game": "minecraft"}))))
    assert packs.check_modpack(path) == ""


def test_a_missing_packs_folder_is_a_503(site: Portal) -> None:
    site.packs_dir.rename(site.root / "gone")
    assert site.get("/s/main/packs", family()).status == 503
    assert site.get("/s/main/packs/a.mrpack", family()).status == 503


def test_one_upload_at_a_time(site: Portal) -> None:
    with routes_of(site.packs).uploading:
        assert site.upload(maintainer(), "a.mrpack", modpack()).headers["location"] == "/s/main/packs?m=busy"
    assert site.upload(maintainer(), "a.mrpack", modpack()).headers["location"] == "/s/main/packs?m=uploaded"


@pytest.mark.parametrize("path", [None, 5, True, ["mods/x.jar"]])
def test_an_index_path_that_is_no_text_is_refused(tmp_path: pathlib.Path, path: object) -> None:
    pack = tmp_path / "x.mrpack"
    pack.write_bytes(modpack(index={"game": "minecraft", "files": [{"path": path}]}))
    assert packs.check_modpack(pack) == "traversal"


def test_a_broken_compressed_index_or_a_deeply_nested_one_is_refused(tmp_path: pathlib.Path) -> None:
    import io  # pylint: disable=import-outside-toplevel
    import zipfile  # pylint: disable=import-outside-toplevel

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("modrinth.index.json", json.dumps({"game": "minecraft", "pad": "x" * 5000}))
    data = bytearray(buffer.getvalue())
    start = data.index(b"modrinth.index.json") + len("modrinth.index.json")
    data[start + 10 : start + 40] = b"\xff" * 30
    pack = tmp_path / "broken.mrpack"
    pack.write_bytes(bytes(data))
    assert packs.check_modpack(pack) in ("zip", "index")
    pack.write_bytes(modpack(index="[" * 100_000 + "]" * 100_000))
    assert packs.check_modpack(pack) == "index"


def test_a_placed_upload_is_reported_placed_even_if_tidying_fails(
    site: Portal, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_unlink = os.unlink

    def unlink(path: object, *args: object, **kwargs: object) -> None:
        if kwargs.get("dir_fd") is not None:
            raise PermissionError("tidying fails")
        real_unlink(path, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(packs.os, "unlink", unlink)
    assert site.upload(maintainer(), "a.mrpack", modpack()).headers["location"] == "/s/main/packs?m=uploaded"
    assert (site.packs_dir / "a.mrpack").exists()


def test_a_server_pack_no_longer_listed_is_shown_by_its_name_alone(site: Portal) -> None:
    put(site, "b.mrpack")
    current(site, "Gone.mrpack")
    page = text(site.get("/s/main/packs", family()))
    assert '<p class="pack">Gone.mrpack</p>' in page and "/packs/Gone.mrpack" not in page
