"""Every route of every mode: what each answers, what it leaves to the others (404), the
redirects of the old addresses, the health check, the icon, the security headers on every answer
and the texts."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest
from conftest import Portal, family, handle, maintainer, text

from minecraft_portal import app as portal
from minecraft_portal import branding, imports, texts, ui


@pytest.mark.parametrize("mode", ["view", "decide", "packs", "imports", "control", "servers"])
def test_every_mode_answers_its_health_check_without_a_person(site: Portal, mode: str) -> None:
    response = handle(getattr(site, mode), "GET", "/healthz")
    assert (response.status, response.body) == (200, b"ok\n")


@pytest.mark.parametrize(
    ("mode", "method", "target", "status"),
    [
        ("view", "GET", "/", 200),
        ("view", "GET", "/s/main/join", 200),
        ("view", "GET", "/s/main/join/", 200),
        ("view", "GET", "/s/creative/join", 200),
        ("view", "GET", "/s/other/join", 404),
        ("view", "GET", "/join", 301),
        ("view", "GET", "/nothing", 404),
        ("view", "GET", "/api/resources", 404),
        ("view", "POST", "/", 405),
        ("view", "PUT", "/join", 405),
        ("view", "POST", "/packs/upload", 404),
        ("view", "POST", "/packs/delete", 404),
        ("view", "POST", "/join/decide", 404),
        ("decide", "GET", "/", 404),
        ("decide", "GET", "/join", 404),
        ("decide", "POST", "/join", 404),
        ("decide", "POST", "/packs/upload", 404),
        ("decide", "GET", "/packs/a.mrpack", 404),
        ("packs", "GET", "/", 404),
        ("packs", "GET", "/join", 404),
        ("packs", "POST", "/join/decide", 404),
        ("packs", "GET", "/icon", 404),
        ("packs", "POST", "/import/upload", 404),
        ("packs", "GET", "/import", 404),
        ("view", "GET", "/s/main/import", 200),
        ("view", "GET", "/import", 301),
        ("view", "POST", "/import", 405),
        ("view", "POST", "/import/upload", 404),
        ("view", "POST", "/import/cancel", 404),
        ("decide", "POST", "/import/cancel", 404),
        ("imports", "GET", "/", 404),
        ("imports", "GET", "/import", 404),
        ("imports", "POST", "/packs/upload", 404),
        ("imports", "POST", "/packs/delete", 404),
        ("imports", "POST", "/join/decide", 404),
        ("imports", "POST", "/join", 404),
        ("servers", "GET", "/", 404),
        ("servers", "GET", "/new", 404),
        ("servers", "POST", "/join", 404),
        ("servers", "POST", "/server/start", 404),
        ("servers", "POST", "/packs/delete", 404),
        ("view", "POST", "/servers/create", 404),
        ("control", "POST", "/servers/delete", 404),
        ("view", "GET", "/new", 200),
        ("view", "GET", "/deleted", 200),
        ("view", "GET", "/s/main/access", 200),
    ],
)
def test_each_mode_answers_its_own_routes_alone(site: Portal, mode: str, method: str, target: str, status: int) -> None:
    assert handle(getattr(site, mode), method, target, maintainer()).status == status


@pytest.mark.parametrize("mode", ["view", "decide", "packs", "imports", "servers"])
@pytest.mark.parametrize(
    ("path", "page"),
    [
        ("/join/decide", "/s/main/join"),
        ("/packs/upload", "/s/main/packs"),
        ("/packs/delete", "/s/main/packs"),
        ("/import/upload", "/s/main/import"),
        ("/import/cancel", "/s/main/import"),
        ("/servers/create", "/servers"),
        ("/servers/delete", "/servers"),
    ],
)
def test_a_get_of_a_writers_path_leads_to_its_page(site: Portal, mode: str, path: str, page: str) -> None:
    response = handle(getattr(site, mode), "GET", path, maintainer())
    assert (response.status, response.headers["location"]) == (303, page)


@pytest.mark.parametrize(
    "target", ["/files", "/files/", "/files/Family.mrpack", "/download", "/download/x?y=1", "/files/a/b/c"]
)
def test_file_browsers_old_addresses_lead_to_the_pack_page(site: Portal, target: str) -> None:
    response = handle(site.view, "GET", target)
    assert (response.status, response.headers["location"]) == (301, "/s/main/packs")


def test_lookalikes_of_the_old_addresses_are_not_redirected(site: Portal) -> None:
    assert handle(site.view, "GET", "/filesx").status == 404
    assert handle(site.view, "GET", "/downloads").status == 404


@pytest.mark.parametrize("mode", ["view", "decide", "packs", "imports"])
@pytest.mark.parametrize("target", ["/", "/s/main/join", "/healthz", "/nothing", "/icon"])
def test_every_answer_has_the_security_headers(site: Portal, mode: str, target: str) -> None:
    headers = handle(getattr(site, mode), "GET", target, family()).headers
    csp = headers["content-security-policy"]
    assert "default-src 'none'" in csp and "frame-ancestors 'none'" in csp and "form-action 'self'" in csp
    assert "script-src 'self';" in csp and "unsafe-inline" not in csp and "unsafe-eval" not in csp
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["referrer-policy"] == "no-referrer"
    assert headers["x-frame-options"] == "DENY"


@pytest.mark.parametrize(
    ("target", "policy"),
    [
        ("/icon", "cross-origin"),
        ("/favicon.ico", "cross-origin"),
        ("/", "same-origin"),
        ("/servers", "same-origin"),
        ("/s/main/", "same-origin"),
        ("/static/portal.css", "same-origin"),
        ("/healthz", "same-origin"),
        ("/servers/delete", "same-origin"),
        ("/nothing", "same-origin"),
    ],
)
def test_only_the_icon_may_be_shown_by_other_sites(site: Portal, target: str, policy: str) -> None:
    for method in ("GET", "HEAD"):
        response = handle(site.view, method, target, family())
        assert response.headers["cross-origin-resource-policy"] == policy, (method, target)


def test_the_icon_is_cross_origin_without_a_person_and_nowhere_else(site: Portal) -> None:
    for target in ("/icon", "/favicon.ico"):
        response = handle(site.view, "GET", target, {"host": "mc.example.org"})
        assert (response.status, response.headers["cross-origin-resource-policy"]) == (200, "cross-origin")
        refused = handle(site.view, "POST", target, family())
        assert (refused.status, refused.headers["cross-origin-resource-policy"]) == (405, "same-origin")
        for mode in ("decide", "packs", "imports", "control", "servers"):
            other = handle(getattr(site, mode), "GET", target, family())
            assert (other.status, other.headers["cross-origin-resource-policy"]) == (404, "same-origin"), mode


def test_the_style_is_the_portals_own_file_and_nothing_is_inline(site: Portal) -> None:
    page = text(handle(site.view, "GET", "/s/main/packs", family()))
    assert '<link rel="stylesheet" href="/static/portal.css">' in page
    assert "<style" not in page and "style=" not in page
    # The portal's own script alone (the header's list of what is under way), nothing inline.
    assert page.count("<script") == page.count('<script src="/static/portal.js" defer></script>') == 1
    upload = text(handle(site.view, "GET", "/s/main/packs", maintainer()))
    assert upload.count("<script") == upload.count('<script src="/static/portal.js" defer></script>') == 1
    assert "http://" not in page and "https://" not in page
    assert "style-src 'self';" in portal.CSP and "script-src 'self';" in portal.CSP
    style = handle(site.view, "GET", "/static/portal.css")
    assert style.status == 200 and style.headers["content-type"].startswith("text/css")
    assert b"prefers-color-scheme:dark" in style.body
    # Only the view mode serves it (the proxy sends every GET there).
    assert handle(site.packs, "GET", "/static/portal.css").status == 404


def test_the_icon_is_the_deployments_own_or_the_neutral_one(site: Portal) -> None:
    response = handle(site.view, "GET", "/icon")
    assert (response.headers["content-type"], response.body) == ("image/svg+xml", branding.FALLBACK)
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 20
    (site.root / "branding" / "icon.png").write_bytes(png)
    response = handle(site.view, "GET", "/favicon.ico")
    assert (response.headers["content-type"], response.body) == ("image/png", png)
    assert handle(site.view, "POST", "/icon").status == 405


def test_a_link_or_a_huge_icon_falls_back(site: Portal) -> None:
    (site.root / "branding" / "icon.png").symlink_to(site.folder("status") / "status.json")
    (site.root / "branding" / "icon.svg").write_bytes(b"x" * (branding.ICON_MAX + 1))
    assert handle(site.view, "GET", "/icon").body == branding.FALLBACK


@pytest.mark.parametrize("header", ["", "de-DE,de;q=0.9", "pl"])
def test_the_pages_speak_english_whatever_the_browser_asks(site: Portal, header: str) -> None:
    (site.packs_dir / "a.mrpack").write_bytes(b"x")
    page = text(handle(site.view, "GET", "/s/main/packs", family() | {"accept-language": header}))
    assert '<html lang="en">' in page and "Download" in page
    assert "vary" not in handle(site.view, "GET", "/s/main/packs", family()).headers


def test_every_text_is_a_plain_string() -> None:
    assert all(isinstance(value, str) and value for value in texts.TEXTS.values())


def test_every_refusal_has_a_message() -> None:
    keys = {
        "requested", "decided", "uploaded", "deleted", "name", "taken", "own", "friends", "day", "note",
        "token", "unknown", "state", "changed", "full", "user", "large", "space", "zip", "index",
        "traversal", "exists", "filename", "nofile", "missing", "current", "nocurrent", "busy",
        "import_uploaded", "import_cancelled", "import_notqueued", "import_missing", "import_archive",
        "import_filename", "import_nofile", "import_waiting", "import_player",
    }  # fmt: skip
    assert keys <= ui.MESSAGES


def test_the_header_links_the_servers_pages_and_marks_the_current_one(site: Portal) -> None:
    page = text(handle(site.view, "GET", "/s/main/join", family()))
    assert '<a href="/servers"><svg class="px i-grid"' in page and "<span>Servers</span>" in page
    assert '<a href="/s/main/packs"><svg class="px i-book"' in page and "<span>Modpack</span>" in page
    assert '<a href="/s/main/join" aria-current="page"><svg class="px i-door"' in page
    assert page.count('aria-current="page"') == 1
    assert '<link rel="icon" href="/icon">' in page


def test_an_unreadable_file_is_a_503_page(site: Portal) -> None:
    (site.folder("requests") / "requests.json").write_text("[1]")
    response = handle(site.view, "GET", "/s/main/join", family())
    assert response.status == 503 and "tell a maintainer" in text(response)


def test_the_time_and_size_as_the_pages_show_them() -> None:
    assert ui.when("2026-12-24T10:05:59Z") == "2026-12-24 10:05 UTC"
    assert ui.when("garbage") == "garbage"
    assert ui.when(0.0) == "1970-01-01 00:00 UTC"
    assert ui.size(999) == "999 B"
    assert ui.size(1_500_000) == "1.5 MB"
    assert ui.size(3_000_000_000_000) == "3000.0 GB"


@pytest.mark.parametrize("target", ["/join/admin", "/files/x", "/download"])
def test_the_old_addresses_are_for_get_alone(site: Portal, target: str) -> None:
    assert handle(site.view, "POST", target, maintainer()).status == 405


@pytest.mark.parametrize(
    ("target", "status"),
    [("/s/main/join//", 200), ("/s/main/packs//a.mrpack", 404), ("/join//admin", 404), ("/s//main", 404)],
)
def test_doubled_slashes_are_not_merged_into_a_redirect(site: Portal, target: str, status: int) -> None:
    response = handle(site.view, "GET", target, family())
    assert response.status == status
    assert "location" not in response.headers


def test_every_host_message_and_note_and_import_state_has_a_text() -> None:
    for key in imports.MESSAGES:
        assert "is_" + key in texts.TEXTS, key
    for key in imports.NOTES:
        assert "in_" + key in texts.TEXTS, key
    for key in imports.STATES:
        assert "import_state_" + key in texts.TEXTS, key
    for key in ("map", *imports.PARTS):
        assert "part_" + key in texts.TEXTS, key
        assert "short_" + key in texts.TEXTS, key
    assert [ui.import_state_class(state) for state in imports.STATES] == [
        "pending", "pending", "approved", "denied", "removed"
    ]  # fmt: skip
