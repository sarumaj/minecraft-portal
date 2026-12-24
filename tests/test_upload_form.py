"""The upload's form as it arrives (Werkzeug's multipart decoder, app.Portal.receive): the parts
whatever pieces they come in, the token checked before the file, and bodies that are no
well-formed form refused without leaving a file."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import os

import pytest
from conftest import upload_path, NOW, SECRET, Portal, handle, maintainer, modpack, multipart, routes_of

from minecraft_portal import app as portal
from minecraft_portal.security import make_token

B = b"------WebKitFormBoundaryX3abcDEF"
KIND = "multipart/form-data; boundary=----WebKitFormBoundaryX3abcDEF"
FIELD = b'Content-Disposition: form-data; name="a"'


Fields = list[tuple[str, str | None, bytes]]


def token() -> bytes:
    return make_token(SECRET, "packs", "dawid", NOW).encode()


def send(site: Portal, body: bytes, kind: str = KIND) -> tuple[int, str]:
    headers = maintainer() | {"content-type": kind, "sec-fetch-site": "same-origin"}
    response = handle(site.packs, "POST", upload_path("/packs/upload", "main"), headers, body)
    return response.status, response.headers.get("location", "")


def files(site: Portal) -> list[str]:
    return sorted(path.name for path in site.packs_dir.iterdir())


@pytest.mark.parametrize("piece", [41, 1000, 1 << 16])
def test_the_parts_whatever_the_pieces(site: Portal, monkeypatch: pytest.MonkeyPatch, piece: int) -> None:
    monkeypatch.setattr(portal, "CHUNK", piece)
    # A file whose data looks like a boundary in places, and fields the portal does not know.
    content = modpack(extra={"overrides/x.bin": os.urandom(3000) + b"\r\n--\r\n" + B[:-4]})
    body, _ = multipart([("token", None, token()), ("empty", None, b"")], [("file", "a b.mrpack", content)])
    assert send(site, body) == (303, "/s/main/packs?m=uploaded")
    assert (site.packs_dir / "a b.mrpack").read_bytes() == content


def test_a_token_too_long_is_no_token(site: Portal) -> None:
    body, _ = multipart([("token", None, token() + b"x" * 5000)], [("file", "a.mrpack", modpack())])
    assert send(site, body) == (303, "/s/main/packs?m=token")
    assert not files(site)


def test_only_the_first_file_counts(site: Portal) -> None:
    body, _ = multipart([("token", None, token())], [("file", "a.mrpack", modpack()), ("file", "b.mrpack", b"x")])
    assert send(site, body) == (303, "/s/main/packs?m=uploaded")
    assert files(site) == ["a.mrpack"]


@pytest.mark.parametrize(
    "body",
    [
        b"",
        B + b"\r\n" + FIELD + b"\r\n\r\nno end",
        B + b"\r\n" + FIELD,
        B + b"\r\n" + FIELD + b"\r\n\r\nx\r\n" + B,
        B + b"\r\nX: " + b"y" * 9000,
    ],
)
def test_a_body_not_well_formed_is_refused(site: Portal, body: bytes) -> None:
    assert send(site, body)[0] == 400
    assert not files(site)


def test_a_body_cut_short_after_the_token_leaves_no_file(site: Portal) -> None:
    body, _ = multipart([("token", None, token())], [("file", "a.mrpack", modpack())])
    assert send(site, body[:-60])[0] == 400
    assert not files(site)


def test_too_many_parts_are_refused(site: Portal) -> None:
    fields: Fields = [("token", None, token()), *((f"f{i}", None, b"x") for i in range(9))]
    body, _ = multipart(fields)
    assert send(site, body)[0] == 400


@pytest.mark.parametrize(
    "kind",
    [
        "multipart/form-data",
        "multipart/mixed; boundary=----WebKitFormBoundaryX3abcDEF",
        "application/x-www-form-urlencoded",
        "multipart/form-data; boundary=" + "a" * 71,
        'multipart/form-data; boundary="a;b"',
        "",
    ],
)
def test_an_upload_without_a_usable_boundary_is_refused(site: Portal, kind: str) -> None:
    body, _ = multipart([("token", None, token())], [("file", "a.mrpack", modpack())])
    assert send(site, body, kind)[0] == 415


def test_a_quoted_boundary_in_any_case_is_read(site: Portal) -> None:
    body, _ = multipart([("token", None, token())], [("file", "a.mrpack", modpack())])
    assert send(site, body, 'Multipart/Form-Data; boundary="----WebKitFormBoundaryX3abcDEF"') == (
        303,
        "/s/main/packs?m=uploaded",
    )


def test_a_second_token_field_is_not_added_to_the_first(site: Portal) -> None:
    good = token()
    body, _ = multipart([("token", None, good[:10]), ("token", None, good[10:])], [("file", "a.mrpack", modpack())])
    assert send(site, body) == (303, "/s/main/packs?m=token")
    assert not files(site)


def test_a_parts_headers_beyond_the_buffer_are_refused(site: Portal) -> None:
    body = B + b"\r\n" + FIELD + b"\r\nX-Pad: " + b"p" * 100_000 + b"\r\n\r\nx\r\n" + B + b"--\r\n"
    assert send(site, body)[0] == 400


def test_a_busy_upload_whose_body_breaks_off_is_still_answered(site: Portal) -> None:
    body, _ = multipart([("token", None, token())], [("file", "a.mrpack", modpack())])
    headers = maintainer() | {"content-type": KIND, "sec-fetch-site": "same-origin"}
    with routes_of(site.packs).uploading:
        response = handle(
            site.packs, "POST", upload_path("/packs/upload", "main"), headers, body[:100], length=len(body)
        )
    assert response.headers["location"] == "/s/main/packs?m=busy"


def test_a_body_in_chunks_is_refused(site: Portal) -> None:
    headers = maintainer() | {"content-type": KIND, "transfer-encoding": "chunked"}
    assert handle(site.packs, "POST", upload_path("/packs/upload", "main"), headers, b"0\r\n\r\n").status == 400
