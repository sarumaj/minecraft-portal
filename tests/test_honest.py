"""Honest waits: downloads that resume (Range) and are not cut at an hour, the players'
countdown before a stop or restart counted down, a failure's finer cause (the host's detail and
the mod it names) in plain words, "Restart now to apply" beside a change that waits for a
restart, a join request's decision shown without a reload, the mods page at once with Modrinth's
answer after it and only real calls counted, the passkey page renewed before its challenge ends,
and the issuer's keys fetched ahead of the first sign-in."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import pathlib
from typing import Any

from conftest import NOW, Portal, family, handle, maintainer, text
from test_oidc import Issuer, client_of, fixture_issuer

from minecraft_portal import app as portal
from minecraft_portal import progress, texts
from minecraft_portal.imports import stamp

# The issuer (test_oidc's fixture), imported for pytest to find.
__all__ = ["fixture_issuer"]
STATIC = pathlib.Path(texts.__file__).parent / "static"


def status(site: Portal, server: dict[str, Any] | None = None, **parts: Any) -> None:
    entry: dict[str, Any] = {"state": "online", "players": ["Alex_1"], "max_players": 20, "updated": stamp(NOW)}
    content = {"servers": {"main": {"server": entry | (server or {})} | parts}}
    (site.root / "control-status" / "status.json").write_text(json.dumps(content))


def progress_ops(site: Portal) -> dict[str, Any]:
    return json.loads(site.get("/progress", family()).body)["ops"]


# Downloads.


def a_pack(site: Portal) -> str:
    folder = site.folder("packs")
    (folder / "Family-1.0.mrpack").write_bytes(b"0123456789")
    (folder / "CURRENT.txt").write_text("Family-1.0.mrpack\n")
    return "/s/main/packs/Family-1.0.mrpack"


def test_a_download_names_its_ranges_and_resumes_from_a_byte(site: Portal) -> None:
    target = a_pack(site)
    whole = site.get(target, family())
    assert whole.status == 200 and whole.body == b"0123456789"
    assert whole.headers["accept-ranges"] == "bytes" and whole.headers["last-modified"]
    part = site.get(target, family() | {"range": "bytes=4-"})
    assert part.status == 206 and part.body == b"456789"
    assert part.headers["content-range"] == "bytes 4-9/10" and part.headers["content-length"] == "6"
    middle = site.get(target, family() | {"range": "bytes=2-3", "if-range": whole.headers["etag"]})
    assert (middle.status, middle.body) == (206, b"23")
    # A suffix longer than the file: all of it, as a range.
    longer = site.get(target, family() | {"range": "bytes=-50"})
    assert (longer.status, longer.body, longer.headers["content-range"]) == (206, b"0123456789", "bytes 0-9/10")
    # HEAD ignores Range.
    assert handle(site.view, "HEAD", target, family() | {"range": "bytes=4-"}).status == 200


def test_a_range_of_another_file_or_beyond_it_is_not_served(site: Portal) -> None:
    target = a_pack(site)
    # Another file's tag, or a date (no strong validator: a file replaced within a second has
    # the same one): the whole file.
    for condition in ('"0-0-0-0"', site.get(target, family()).headers["last-modified"]):
        changed = site.get(target, family() | {"range": "bytes=4-", "if-range": condition})
        assert (changed.status, changed.body) == (200, b"0123456789"), condition
    beyond = site.get(target, family() | {"range": "bytes=50-"})
    assert beyond.status == 416 and beyond.headers["content-range"] == "bytes */10"
    # Several ranges at once: the whole file.
    assert site.get(target, family() | {"range": "bytes=0-1,4-5"}).status == 200


def test_a_large_download_gets_time_for_its_size() -> None:
    assert portal.download_seconds(10) == portal.DOWNLOAD_SECONDS
    assert portal.download_seconds(4_000_000_000) >= 4_000_000_000 / portal.DOWNLOAD_RATE > 3600


# The players' countdown before a stop or restart.


def test_the_countdown_shows_its_seconds_left_and_the_script_counts_them(site: Portal) -> None:
    drain = {"stage": "drain", "ends_at": stamp(NOW + 25), "updated": stamp(NOW), "step": 1, "steps": 3}
    status(site, {"state": "busy", "progress": drain})
    found = progress_ops(site)["server-main"]
    # The countdown apart from the detail (counts, estimates), which it never replaces.
    assert found["ends"] == 25 and found["detail"] == ""
    assert found["stage"] == "Step 1 of 3: Letting the players leave"
    page = text(site.get("/s/main/", family()))
    assert 'data-ends="25"' in page and 'data-countdown="{seconds} s left."' in page
    assert '<span class="op-countdown">25 s left.</span>' in page
    script = (STATIC / "portal.js").read_text()
    assert "function countdowns()" in script and "window.setInterval(countdowns, 1000)" in script
    # Past its end: zero, not a negative count; a time of no form: no countdown.
    status(site, {"state": "busy", "progress": drain | {"ends_at": stamp(NOW - 5)}})
    assert progress_ops(site)["server-main"]["ends"] == 0
    status(site, {"state": "busy", "progress": drain | {"ends_at": "soon"}})
    assert progress_ops(site)["server-main"]["ends"] is None


def test_the_stop_and_restart_texts_say_what_happens() -> None:
    assert (
        "warned first" in texts.TEXTS["server_restart_what"]
        and "about a minute" not in texts.TEXTS["server_restart_what"]
    )
    assert "warned first" in texts.TEXTS["server_stop_what"]
    assert "several minutes with many" in texts.TEXTS["server_is_starting"]


# A failure's finer cause.


def failed_start(site: Portal, **result: Any) -> None:
    fields = {"kind": "start", "state": "failed", "stage": "loading", "reason": "unhealthy"}
    status(site, {"state": "stopped", "result": fields | {"finished_at": stamp(NOW - 60)} | result})


def failure(site: Portal) -> str:
    return next(op["stage"] for key, op in progress_ops(site).items() if key.startswith("failed-"))


def test_a_failures_detail_says_what_happened_and_what_to_do(site: Portal) -> None:
    failed_start(site, detail="oom")
    assert "It ran out of memory: choose a bigger memory tier" in failure(site)
    failed_start(site, detail="java_version")
    assert "needs another Java version" in failure(site)
    failed_start(site, detail="missing_dependency", mod="lithium")
    assert "A mod dependency is missing (lithium: the missing mod" in failure(site)
    # The host names the missing mod itself too (a modpack without the Fabric API).
    failed_start(site, detail="missing_dependency", mod="fabric-api")
    assert "(fabric-api: the missing mod, or the one that needs it)" in failure(site)
    failed_start(site, reason="version_mismatch", detail="incompatible_mod", mod="sodium")
    assert "The mod sodium does not work with this Minecraft version" in failure(site)
    failed_start(site, detail="incompatible_mod")
    assert "Some mods do not work together" in failure(site)
    page = text(site.get("/s/main/", family()))
    assert "Some mods do not work together" in page


def test_an_unknown_detail_or_a_mod_not_of_its_form_says_nothing_more(site: Portal) -> None:
    failed_start(site)
    plain = failure(site)
    failed_start(site, detail="cosmic_rays")
    assert failure(site) == plain
    failed_start(site, detail="missing_dependency", mod="<b>Evil</b>")
    assert "A mod needs another mod that is missing" in failure(site) and "Evil" not in failure(site)
    assert progress.read_result({"kind": "start", "state": "failed", "finished_at": stamp(NOW), "mod": 3}) == (
        progress.Result("start", "failed", finished_at=stamp(NOW))
    )


def test_every_detail_has_its_texts() -> None:
    for detail in progress.DETAILS:
        assert f"result_detail_{detail}" in texts.TEXTS
    for detail in ("missing_dependency", "incompatible_mod"):
        assert "{mod}" in texts.TEXTS[f"result_detail_{detail}_mod"]


# Restart now to apply.


def test_changed_settings_offer_the_restart_while_the_server_runs(site: Portal) -> None:
    status(site, settings={"values": {"difficulty": "hard"}, "restart_pending": True})
    page = text(site.get("/s/main/", maintainer()))
    pending = page.split("Changed settings apply at the next restart")[1].split("</section>")[0]
    assert "Restart now to apply" in pending and 'action="/server/restart"' in pending
    status(site, {"state": "sleeping", "players": []}, settings={"restart_pending": True})
    sleeping = text(site.get("/s/main/", maintainer()))
    assert "It applies when the server wakes up or is started next." in sleeping
    assert "Restart now to apply" not in sleeping


# The join page.


def test_the_join_page_watches_the_persons_own_requests(site: Portal) -> None:
    page = text(site.get("/s/main/join", family()))
    assert "join-main=none" in page and "data-poll" not in page
    site.post("/join", family(), purpose="request", name="Alex_1", kind="self")
    states = json.loads(site.get("/progress", family()).body)["states"]
    assert states["join-main"] != "none"
    mine = text(site.get("/s/main/join", family()))
    assert f"join-main={states['join-main']}" in mine and "this page shows the decision when it comes" in mine
    # Another person's view of their own: none of alice's.
    assert json.loads(site.get("/progress", family("milo")).body)["states"]["join-main"] == "none"


# Passkeys and the issuer.


def test_the_passkey_script_renews_an_old_page_and_says_what_it_waits_for() -> None:
    script = (STATIC / "passkey.js").read_text()
    assert "CHALLENGE_MS - POST_MS - (Date.now() - loaded)" in script and "timeout < LEAST_MS" in script
    assert "window.location.reload()" in script and "sessionStorage" in script
    assert "status.dataset.waiting" in script and "status.dataset.sending" in script


def test_the_issuers_keys_are_fetched_ahead(site: Portal, issuer: Issuer) -> None:
    warm = site.view.extensions["warm"]
    warm()
    assert [url.rsplit("/", 1)[1] for url in issuer.asked] == ["openid-configuration", "jwks"]
    # A failure is only logged: the sign-in tries again.
    issuer.discovery["issuer"] = "https://elsewhere.example.org"
    client_of(site).found = None
    client_of(site).keys = None
    warm()


def test_a_failed_sign_in_offers_to_sign_in_again(site: Portal, issuer: Issuer) -> None:
    del issuer
    reply = handle(site.view, "GET", "/auth/callback?state=x&code=y", {"host": "mc.example.org"})
    assert reply.status == 400 and 'href="/signin">' in text(reply) and "Sign in again" in text(reply)
