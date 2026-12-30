"""The portal for the browser test (check_live.py; README.md, Browser test): view with LIVE=1 and
the live mode at one address, as the proxy joins them (/live to the live mode, the rest to view),
on the host's folders (files.py) under ROOT, served by gunicorn on port 8080 as the image serves.

The proxy's sign-in is played by a cookie: "as" names the person (files.PEOPLE, their groups as
the proxy's headers); the identity headers a browser sends are dropped, as the proxy drops them.
The cookie "live" plays the live mode's states: "short" (streams of LIVE_SHORT seconds, so they
end and the browser opens them again) and "down" (the live mode gone: 503). Modrinth is a fake
of files.MODRINTH's answers (no network)."""

from __future__ import annotations

import dataclasses
import json
import sys
import urllib.parse
from collections.abc import Iterable
from http.cookies import SimpleCookie
from pathlib import Path
from typing import Any
from wsgiref.types import StartResponse, WSGIApplication, WSGIEnvironment

from browser.files import MODRINTH, PEOPLE, lay_out

from minecraft_portal import app as portal
from minecraft_portal import mods, server
from minecraft_portal.config import Config

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "/work")
PORT = 8080
LIVE_SHORT = 8
SECRET = b"browser-test-secret-of-at-least-32-bytes"


def config(mode: str, **changes: Any) -> Config:
    """A mode's settings on ROOT's folders (as the containers mount them)."""
    found = Config(
        mode=mode,
        secret=SECRET,
        requests_dir=ROOT / "requests",
        decisions_dir=ROOT / "decisions",
        signup_status_dir=ROOT / "status",
        packs_dir=ROOT / "packs",
        applied_dir=ROOT / "applied",
        branding_dir=ROOT / "branding",
        imports_dir=ROOT / "imports",
        import_status_dir=ROOT / "import-status",
        control_dir=ROOT / "control",
        control_status_file=ROOT / "control-status" / "status.json",
        backups_dir=ROOT / "backups",
        servers_status_file=ROOT / "servers-status" / "status.json",
        people_file=ROOT / "people" / "people.json",
        server_requests_dir=ROOT / "server-requests",
        server_logs_dir=ROOT / "server-logs",
        server_stats_dir=ROOT / "server-stats",
        mods_dir=ROOT / "mods",
        server_files_dir=ROOT / "server-files",
        live=True,
    )
    return dataclasses.replace(found, **changes)


def proxy(view: WSGIApplication, live: WSGIApplication, short: WSGIApplication) -> WSGIApplication:
    """The proxy: the person of the cookie "as" as its headers, /live to the live mode (as the
    cookie "live" says), the rest to view."""

    def app(environ: WSGIEnvironment, start: StartResponse) -> Iterable[bytes]:
        for key in [key for key in environ if key.startswith("HTTP_REMOTE_")]:
            del environ[key]
        cookies = SimpleCookie(environ.get("HTTP_COOKIE", ""))
        person = cookies["as"].value if "as" in cookies else ""
        if person in PEOPLE:
            environ["HTTP_REMOTE_USER"] = person
            environ["HTTP_REMOTE_GROUPS"] = ",".join(PEOPLE[person]["groups"])
            environ["HTTP_REMOTE_EMAIL"] = f"{person}@example.org"
        if environ.get("PATH_INFO") != "/live":
            return view(environ, start)
        state = cookies["live"].value if "live" in cookies else ""
        if state == "down":
            start("503 Service Unavailable", [("Content-Type", "text/plain")])
            return [b"the live mode is down\n"]
        return (short if state == "short" else live)(environ, start)

    return app


def modrinth(url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
    """Modrinth's API as files.MODRINTH answers it (its path after /v2), else 404."""
    del headers
    found = MODRINTH.get(urllib.parse.urlsplit(url).path.removeprefix("/v2"))
    return (404, {}, b"") if found is None else (200, {}, json.dumps(found).encode())


def main() -> None:
    """Lays out the folders and serves until stopped, under gunicorn as the image serves (server.py),
    with the live mode's settings and threads enough for the pages beside the streams."""
    lay_out(ROOT)
    live = config("live", live_connections=16, live_per_person=6)
    view = portal.create_app(config("view"))
    view.extensions["portal"].modrinth = mods.Modrinth("https://api.modrinth.test/v2", "", modrinth)
    # The proxy in front of view's own WSGI app (Flask's way of a middleware).
    view.wsgi_app = proxy(  # type: ignore[method-assign]
        view.wsgi_app,
        portal.create_app(live),
        portal.create_app(dataclasses.replace(live, live_seconds=LIVE_SHORT)),
    )
    settings = server.options(dataclasses.replace(live, port=PORT, live_connections=60))
    print(f"browser test: the portal on port {PORT}, folders in {ROOT}", flush=True)
    server.Server(view, settings).run()


if __name__ == "__main__":
    main()
