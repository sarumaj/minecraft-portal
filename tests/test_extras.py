"""The optional extras (slice 16 of the Aternos roadmap): a server's icon (a 64 × 64 PNG checked
and drawn again, packs/<id>/ICON.png, while the host copies icons), its redacted log shared at
mclo.gs and taken down again (server.log.share, MCLOGS_API), a person's crash mails chosen on
their profile (PROFILES_DIR/notifications.json, while the host mails crashes), and a server
duplicated with its world by its owner (the lifecycle action duplicate, while the host does it)."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import functools
import json
import struct
import urllib.parse
import zlib
from typing import Any

import pytest
from conftest import (
    INSTANCES,
    NOW,
    SECRET,
    Portal,
    family,
    handle,
    maintainer,
    make_config,
    multipart,
    servers_status,
    stranger,
    text,
    upload_path,
    with_roles,
)
from test_policy import role_form

from minecraft_portal import app as portal
from minecraft_portal import icons, lifecycle, logshare, profiles
from minecraft_portal.imports import stamp
from minecraft_portal.security import make_token

# Icons.


def png(  # pylint: disable=too-many-arguments,too-many-positional-arguments,too-many-locals  # a PNG's parts
    rows: list[bytes],
    size: tuple[int, int] = (64, 64),
    color: int = 6,
    depth: int = 8,
    extra: list[tuple[bytes, bytes]] | None = None,
    interlace: int = 0,
    filters: tuple[int, ...] = (0,),
) -> bytes:
    """A PNG written independently of icons.py: rows of raw pixel bytes, each row with its filter
    (cycling through filters) applied here."""
    step = max(1, icons.CHANNELS[color] * depth // 8)
    raw = b""
    previous = bytes(len(rows[0]))
    for index, row in enumerate(rows):
        kind = filters[index % len(filters)]
        out = bytearray()
        for at, value in enumerate(row):
            left = row[at - step] if at >= step else 0
            up = previous[at]
            corner = previous[at - step] if at >= step else 0
            predicted = (0, left, up, (left + up) // 2, icons.paeth(left, up, corner))[kind]
            out.append((value - predicted) & 0xFF)
        raw += bytes([kind]) + bytes(out)
        previous = row
    header = struct.pack(">IIBBBBB", *size, depth, color, 0, 0, interlace)
    body = [(b"IHDR", header), *(extra or []), (b"IDAT", zlib.compress(raw)), (b"IEND", b"")]
    return icons.SIGNATURE + b"".join(icons.chunk(kind, data) for kind, data in body)


def gradient() -> list[bytes]:
    """64 rows of 64 RGBA pixels, every one different."""
    return [bytes(value for x in range(64) for value in (x * 4, y * 4, (x + y) % 256, 255 - x)) for y in range(64)]


@pytest.mark.parametrize("filters", [(0,), (1,), (2,), (3,), (4,), (0, 1, 2, 3, 4)])
def test_an_icon_is_decoded_through_every_filter(filters: tuple[int, ...]) -> None:
    rows = gradient()
    assert icons.decode(png(rows, filters=filters)) == b"".join(rows)


def test_a_palette_and_a_grey_icon_become_rgba() -> None:
    palette = bytes([10, 20, 30, 200, 100, 50])
    rows = [bytes([0x0F] * 8) for _ in range(64)]  # 1 bit a pixel: four of entry 0, four of entry 1
    found = icons.decode(png(rows, color=3, depth=1, extra=[(b"PLTE", palette), (b"tRNS", b"\x80")]))
    assert found[:16] == bytes([10, 20, 30, 128] * 4)
    assert found[16:32] == bytes([200, 100, 50, 255] * 4)
    grey = icons.decode(png([bytes([7] * 64)] * 64, color=0, depth=8))
    assert grey[:4] == bytes([7, 7, 7, 255])


def test_the_kept_icon_is_drawn_again_without_the_uploads_other_chunks() -> None:
    upload = png(gradient(), extra=[(b"tEXt", b"Comment\x00<script>alert(1)</script>")])
    kept = icons.clean(upload)
    assert kept != upload and b"tEXt" not in kept and b"script" not in kept
    assert [kind for kind, _ in icons.chunks(kept)] == [b"IHDR", b"IDAT", b"IEND"]
    assert icons.decode(kept) == b"".join(gradient())


@pytest.mark.parametrize(
    ("data", "key"),
    [
        (b"GIF89a" + bytes(100), "icon_invalid"),
        (png(gradient())[:-5], "icon_invalid"),
        (png(gradient()) + b"PK\x03\x04 a zip behind it", "icon_invalid"),
        (png([bytes(128 * 4)] * 128, size=(128, 128)), "icon_size"),
        (png(gradient(), interlace=1), "icon_invalid"),
        (png(gradient(), depth=4), "icon_invalid"),
        (png([bytes(64)] * 64, color=3, depth=8), "icon_invalid"),
    ],
    ids=["gif", "cut", "trailing", "large", "interlaced", "depth", "no-palette"],
)
def test_an_icon_that_is_not_as_it_should_be_is_refused(data: bytes, key: str) -> None:
    with pytest.raises(icons.IconRefused, match=key):
        icons.clean(data)


@pytest.mark.parametrize(
    "extra",
    [
        [(b"PLTE", b"\x00" * 6), (b"PLTE", b"\x00" * 6)],
        [(b"tRNS", b"\x80")],
        [(b"sPLT", b"critical? no, but"), (b"XYZW", b"an unknown critical chunk")],
    ],
    ids=["two-palettes", "alpha-on-rgba", "unknown-critical"],
)
def test_chunks_out_of_place_are_refused(extra: list[tuple[bytes, bytes]]) -> None:
    with pytest.raises(icons.IconRefused):
        icons.clean(png(gradient(), extra=extra))


def test_image_data_split_by_another_chunk_or_with_more_behind_is_refused() -> None:
    good = png(gradient())
    found = icons.chunks(good)
    data = dict(found)[b"IDAT"]
    split = [found[0], (b"IDAT", data[:20]), (b"tEXt", b"a\x00b"), (b"IDAT", data[20:]), (b"IEND", b"")]
    with pytest.raises(icons.IconRefused):
        icons.clean(icons.SIGNATURE + b"".join(icons.chunk(kind, body) for kind, body in split))
    behind = [found[0], (b"IDAT", data + zlib.compress(b"more")), (b"IEND", b"")]
    with pytest.raises(icons.IconRefused):
        icons.clean(icons.SIGNATURE + b"".join(icons.chunk(kind, body) for kind, body in behind))


def test_a_broken_crc_and_a_bomb_are_refused() -> None:
    good = bytearray(png(gradient()))
    good[30] ^= 0xFF
    with pytest.raises(icons.IconRefused):
        icons.clean(bytes(good))
    # Image data that inflates far beyond 64 rows: never inflated whole.
    raw = zlib.compress(bytes(50_000_000))
    header = struct.pack(">IIBBBBB", 64, 64, 8, 6, 0, 0, 0)
    bomb = icons.SIGNATURE + icons.chunk(b"IHDR", header) + icons.chunk(b"IDAT", raw) + icons.chunk(b"IEND", b"")
    with pytest.raises(icons.IconRefused):
        icons.clean(bomb)


def status_with(site: Portal, **fields: Any) -> None:
    """The servers-status with the host's top-level fields (icon, crash_mails, duplicate)."""
    content = servers_status(site.root)
    content.update(fields)
    (site.root / "servers-status" / "status.json").write_text(json.dumps(content))


def upload_icon(site: Portal, headers: dict[str, str], data: bytes, server: str = "creative") -> str:
    token = make_token(SECRET, "icon", headers.get("remote-user", ""), NOW)
    body, kind = multipart([("token", None, token.encode())], [("file", "icon.png", data)])
    answer = handle(
        site.packs,
        "POST",
        upload_path("/packs/icon", server),
        {"content-type": kind, "sec-fetch-site": "same-origin"} | headers,
        body,
    )
    assert answer.status in (303, 403), answer.status
    return answer.headers.get("location", str(answer.status))


def test_a_manager_uploads_the_icon_the_host_copies(site: Portal) -> None:
    status_with(site, icon=True)
    upload = png(gradient(), extra=[(b"tEXt", b"Comment\x00hello")])
    assert upload_icon(site, family("milo"), upload) == "/s/creative/options?m=icon_saved"
    kept = (site.root / "packs" / "creative" / "ICON.png").read_bytes()
    assert (
        kept == icons.clean(upload) and (site.root / "packs" / "creative" / "ICON.png").stat().st_mode & 0o777 == 0o640
    )
    page = text(site.get("/s/creative/options", family("milo")))
    assert 'action="/packs/icon?server=creative&amp;instance=' in page and 'enctype="multipart/form-data"' in page
    assert '<img src="/s/creative/icon.png?v=' in page and "Remove the icon" in page
    assert site.get("/s/creative/icon.png", stranger()).status == 403
    served = site.get("/s/creative/icon.png", maintainer())
    assert served.status == 200 and served.body == kept and served.headers["content-type"] == "image/png"
    removed = site.post("/packs/icon", family("milo"), NOW, "icon", "creative", action="remove")
    assert removed.headers["location"] == "/s/creative/options?m=icon_removed"
    assert not (site.root / "packs" / "creative" / "ICON.png").exists()
    assert site.get("/s/creative/icon.png", maintainer()).status == 404


def test_an_icon_is_never_served_through_a_link(site: Portal) -> None:
    status_with(site, icon=True)
    (site.root / "packs" / "main" / "ICON.png").write_bytes(icons.clean(png(gradient())))
    folder = site.root / "packs" / "creative"
    folder.rmdir()
    folder.symlink_to(site.root / "packs" / "main")
    assert site.get("/s/creative/icon.png", maintainer()).status == 404
    assert site.get("/s/main/icon.png", maintainer()).status == 200


def test_no_icon_without_the_host_nor_for_a_moderator_or_a_bad_file(site: Portal) -> None:
    assert upload_icon(site, family("milo"), png(gradient())) == "/s/creative/options?m=icon_off"
    assert "Server icon" not in text(site.get("/s/creative/options", family("milo")))
    status_with(site, icon=True)
    assert "Server icon" in text(site.get("/s/creative/options", family("milo")))
    assert upload_icon(site, family("alice"), png(gradient())) == "403"
    large = png([bytes(32 * 4)] * 32, size=(32, 32))
    assert upload_icon(site, family("milo"), large) == "/s/creative/options?m=icon_size"
    assert upload_icon(site, family("milo"), b"\x89PNG broken") == "/s/creative/options?m=icon_invalid"
    assert not (site.root / "packs" / "creative" / "ICON.png").exists()
    assert sorted(path.name for path in (site.root / "packs" / "creative").iterdir()) == []


# The log shared at mclo.gs.

CREATIVE = {"server": "creative", "instance": INSTANCES["creative"]}

LINES = ["[10:00:01] [Server thread/INFO]: Alex_1[/203.0.113.7:51234] logged in", "[10:00:02] ERROR: boom"]


@pytest.fixture(name="sharing")
def fixture_sharing(site: Portal, monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str, Any]]:
    """The site with SERVER_LOGS_DIR, MCLOGS_API, a tail of creative's log, and mclo.gs answered
    here: every call (method, address, body) kept."""
    folder = site.root / "server-logs" / "creative"
    folder.mkdir(parents=True)
    tail = {"v": 1, "instance": INSTANCES["creative"], "updated": stamp(NOW - 3), "running": True, "lines": LINES}
    (folder / "latest.json").write_text(json.dumps(tail))
    site.view = portal.create_app(
        make_config(site.root, "view", server_logs_dir=site.root / "server-logs", mclogs_api="https://api.mclo.gs")
    )
    calls: list[tuple[str, str, Any]] = []

    def call(request: Any) -> dict[str, Any]:
        body = None if request.data is None else json.loads(request.data)
        calls.append((request.get_method(), request.full_url, body))
        if request.get_method() == "DELETE":
            return {"success": True}
        return {"success": True, "id": "AbC123x", "url": "https://mclo.gs/AbC123x", "token": "f" * 64}

    monkeypatch.setattr(logshare, "call", call)
    return calls


def share(site: Portal, headers: dict[str, str], **form: str) -> str:
    form.setdefault("token", make_token(SECRET, "log-share", headers.get("remote-user", ""), NOW))
    answer = handle(
        site.view,
        "POST",
        "/s/creative/log/share",
        {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin"} | headers,
        urllib.parse.urlencode(form).encode(),
    )
    return answer.headers.get("location", str(answer.status))


def test_a_manager_shares_the_redacted_log_and_takes_it_down(sharing: list[tuple[str, str, Any]], site: Portal) -> None:
    page = text(site.get("/s/creative/log", family("milo")))
    assert "Share the log" in page and 'name="confirm" value="1" required' in page
    # The log, then the console (used often), then the share (rare).
    assert page.index('id="h-log"') < page.index('id="h-console"') < page.index('id="h-share"')
    assert share(site, family("milo")) == "/s/creative/log?m=share_confirm" and not sharing
    # A share's answer stays at the top of the page, not in the console.
    refused = text(site.get("/s/creative/log?m=share_confirm", family("milo")))
    assert refused.index("Tick that you know") < refused.index('id="h-log"')
    assert share(site, family("milo"), confirm="1") == "/s/creative/log?m=share_done"
    method, url, body = sharing[0]
    assert (method, url) == ("POST", "https://api.mclo.gs/1/log") and body["source"] == "minecraft-portal"
    assert "Alex_1[/<ip>:51234] logged in" in body["content"] and "203.0.113.7" not in body["content"]
    page = text(site.get("/s/creative/log", family("milo")))
    assert 'href="https://mclo.gs/AbC123x"' in page and "Take it down" in page
    assert "mclo.gs/AbC123x" not in text(site.get("/s/creative/log", maintainer()))
    assert share(site, family("milo"), action="remove", share="Other1") == "/s/creative/log?m=share_missing"
    assert share(site, family("milo"), action="remove", share="AbC123x") == "/s/creative/log?m=share_removed"
    assert sharing[1][:2] == ("DELETE", "https://api.mclo.gs/1/log/AbC123x")
    assert "mclo.gs/AbC123x" not in text(site.get("/s/creative/log", family("milo")))
    assert share(site, family("milo"), action="remove", share="AbC123x") == "/s/creative/log?m=share_missing"


def test_every_share_is_kept_with_its_take_down(
    sharing: list[tuple[str, str, Any]], site: Portal, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = iter(["First1", "Second2"])

    def call(request: Any) -> dict[str, Any]:
        sharing.append((request.get_method(), request.full_url, None))
        if request.get_method() == "DELETE":
            return {"success": True}
        log_id = next(ids)
        return {"success": True, "id": log_id, "url": f"https://mclo.gs/{log_id}", "token": "e" * 64}

    monkeypatch.setattr(logshare, "call", call)
    share(site, family("milo"), confirm="1")
    share(site, family("milo"), confirm="1")
    page = text(site.get("/s/creative/log", family("milo")))
    assert page.index("mclo.gs/Second2") < page.index("mclo.gs/First1")
    assert share(site, family("milo"), action="remove", share="First1") == "/s/creative/log?m=share_removed"
    page = text(site.get("/s/creative/log", family("milo")))
    assert "mclo.gs/Second2" in page and "mclo.gs/First1" not in page
    assert sharing[-1][:2] == ("DELETE", "https://api.mclo.gs/1/log/First1")


def test_no_share_while_read_only_nor_from_the_problems_view(sharing: list[tuple[str, str, Any]], site: Portal) -> None:
    assert "Share the log" not in text(site.get("/s/creative/log?only=problems", family("milo")))
    assert share(site, family("milo"), confirm="1") == "/s/creative/log?m=share_done"
    servers_status(site.root, NOW - 3600)
    page = text(site.get("/s/creative/log", family("milo")))
    assert "Take it down" in page and 'name="confirm"' not in page
    assert share(site, family("milo"), confirm="1") == "/s/creative/log?m=read_only"
    assert share(site, family("milo"), action="remove", share="AbC123x") == "/s/creative/log?m=share_removed"
    assert len(sharing) == 2


def test_sharing_is_limited_and_for_managers_alone(sharing: list[tuple[str, str, Any]], site: Portal) -> None:
    with_roles(site)
    role_form(site, "/roles/grant", "oscar", "family,maintainers", person="alice", role="moderator", **CREATIVE)
    site.view = portal.create_app(
        make_config(
            site.root,
            "view",
            server_logs_dir=site.root / "server-logs",
            mclogs_api="https://api.mclo.gs",
            policy_file=site.root / "policy" / "grants.csv",
            portal_db=site.root / "db" / "portal.sqlite",
        )
    )
    assert site.get("/s/creative/log", family("alice")).status == 200
    assert share(site, family("alice"), confirm="1") == "403"
    for _ in range(portal.SHARES_PER_HOUR):
        assert share(site, family("milo"), confirm="1") == "/s/creative/log?m=share_done"
    assert share(site, family("milo"), confirm="1") == "/s/creative/log?m=share_rate"
    assert len(sharing) == portal.SHARES_PER_HOUR
    assert share(site, family("milo"), confirm="1", token="x") == "/s/creative/log?m=token"


def test_no_sharing_without_mclogs_api(site: Portal) -> None:
    (site.root / "server-logs" / "creative").mkdir(parents=True)
    site.view = portal.create_app(make_config(site.root, "view", server_logs_dir=site.root / "server-logs"))
    assert "Share the log" not in text(site.get("/s/creative/log", family("milo")))
    assert share(site, family("milo"), confirm="1") == "/s/creative/log?m=share_off"


def answered(answer: dict[str, Any], _: Any) -> dict[str, Any]:
    return answer


def test_an_answer_with_another_address_is_no_share(monkeypatch: pytest.MonkeyPatch) -> None:
    answers = [
        {"success": True, "id": "AbC", "url": "https://evil.example/AbC", "token": "f" * 64},
        {"success": True, "id": "../x", "url": "https://mclo.gs/../x", "token": "f" * 64},
        {"success": True, "id": "AbC", "url": "https://mclo.gs/AbC", "token": "short"},
    ]
    for answer in answers:
        monkeypatch.setattr(logshare, "call", functools.partial(answered, answer))
        with pytest.raises(logshare.ShareFailed):
            logshare.share("https://api.mclo.gs", "a line\n", NOW)
    assert logshare.site_of("https://logs.example.org") == "https://logs.example.org"


# Crash mails.


def notify(site: Portal, headers: dict[str, str], choice: str) -> str:
    token = make_token(SECRET, "notify", headers.get("remote-user", ""), NOW)
    answer = handle(
        site.view,
        "POST",
        "/profile/notify",
        {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin"} | headers,
        urllib.parse.urlencode({"token": token, "crash_mails": choice}).encode(),
    )
    return answer.headers.get("location", str(answer.status))


def test_crash_mails_are_chosen_on_the_profile(site: Portal) -> None:
    (site.root / "profiles").mkdir()
    site.view = portal.create_app(make_config(site.root, "view", profiles_dir=site.root / "profiles"))
    assert "Crash mails" not in text(site.get("/profile", family("milo")))
    assert notify(site, family("milo"), "owned") == "/profile?m=notify_off"
    status_with(site, crash_mails=True)
    page = text(site.get("/profile", family("milo")))
    assert "Crash mails" in page and "You get no crash mails." in page
    assert notify(site, family("milo"), "managed") == "/profile?m=notify_saved"
    saved = json.loads((site.root / "profiles" / "notifications.json").read_text())
    assert saved == [{"user": "milo", "crash_mails": "managed", "email": "milo@example.org", "updated": stamp(NOW)}]
    assert profiles.read_notices(site.root / "profiles")["milo"].crash_mails == "managed"
    page = text(site.get("/profile", family("milo")))
    assert "Crash mails of the servers you own or manage go to milo@example.org." in page
    changed = family("milo") | {"remote-email": "milo@new.example.org"}
    assert "save again" in text(site.get("/profile", changed))
    # oscar's sign-in names no address: no crash mails for him.
    assert notify(site, maintainer(), "owned") == "/profile?m=notify_no_email"
    assert notify(site, family("milo"), "everything") == "/profile?m=notify_bad"
    assert notify(site, family("milo"), "") == "/profile?m=notify_stopped"
    assert json.loads((site.root / "profiles" / "notifications.json").read_text()) == []


# A server duplicated.


def duplicate(site: Portal, headers: dict[str, str], **form: str) -> str:
    form = {"name": "creative-two", "title": "Creative two"} | form
    answer = site.post("/servers/duplicate", headers, NOW, None, "creative", **form)
    return answer.headers.get("location", str(answer.status))


def requests_written(site: Portal) -> list[dict[str, Any]]:
    return lifecycle.list_requests(site.root / "server-requests")


def test_the_owner_duplicates_a_server_while_the_host_does(site: Portal) -> None:
    assert "Duplicate the server" not in text(site.get("/s/creative/access", maintainer()))
    assert duplicate(site, maintainer()) == "/s/creative/access?m=duplicate_off"
    status_with(site, duplicate=True)
    assert "Duplicate the server" in text(site.get("/s/creative/access", maintainer()))
    assert "Duplicate the server" not in text(site.get("/s/creative/access", family("milo")))
    assert duplicate(site, family("milo")) == "403"
    location = duplicate(site, maintainer())
    assert location.startswith("/s/creative/access?m=duplicate_asked&r=")
    found = requests_written(site)
    assert len(found) == 1
    written = found[0]
    assert {key: written[key] for key in ("action", "by", "server", "instance", "name", "title")} == {
        "action": "duplicate",
        "by": "oscar",
        "server": "creative",
        "instance": INSTANCES["creative"],
        "name": "creative-two",
        "title": "Creative two",
    }
    # The name it asks for is taken while it waits; another server's name is too.
    assert duplicate(site, maintainer(), title="Again") == "/s/creative/access?m=name_taken"
    assert duplicate(site, maintainer(), name="main") == "/s/creative/access?m=name_taken"
    assert duplicate(site, maintainer(), name="Bad Name") == "/s/creative/access?m=name_invalid"
    assert duplicate(site, maintainer(), name="other", title="") == "/s/creative/access?m=title_invalid"
    created = site.post("/servers/create", maintainer(), server="creative-two", title="X", tier="small")
    assert created.headers["location"] == "/new?m=name_taken"


def test_an_owner_who_is_no_admin_duplicates(site: Portal) -> None:
    with_roles(site)
    role_form(site, "/roles/grant", "oscar", "family,maintainers", person="alice", role="owner", **CREATIVE)
    status_with(site, duplicate=True)
    assert duplicate(site, family("alice")).startswith("/s/creative/access?m=duplicate_asked")
    assert requests_written(site)[0]["by"] == "alice"


def test_duplicate_is_not_offered_at_the_servers_limit(site: Portal) -> None:
    status_with(site, duplicate=True, limits={"max_existing": 2})
    shown = text(site.get("/s/creative/access", maintainer()))
    assert "There are as many servers as there may be: delete one first." in shown
    assert 'action="/servers/duplicate"' not in shown


def test_crash_mails_offer_nothing_to_save_without_an_address(site: Portal) -> None:
    (site.root / "profiles").mkdir()
    site.view = portal.create_app(make_config(site.root, "view", profiles_dir=site.root / "profiles"))
    status_with(site, crash_mails=True)
    # oscar's sign-in names no address and he chose nothing: the hint, no form.
    shown = text(site.get("/profile", maintainer()))
    assert "Crash mails" in shown and 'action="/profile/notify"' not in shown
    # With an address the choices and Save are there.
    assert 'action="/profile/notify"' in text(site.get("/profile", family("milo")))
