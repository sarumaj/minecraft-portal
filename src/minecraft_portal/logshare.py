"""A server's log shared at mclo.gs (MCLOGS_API; Aternos' paste service for Minecraft logs, with
its analysis of known errors): the lines the log page shows, already redacted (logs.py: the host's
redaction, then the portal's again), sent by view on a person's explicit request, and the link
taken down again with the token mclo.gs answered with.

Only https: no redirect is followed, every answer is capped and checked (the link must be the
service's own address for the id it names) before a page shows it.
"""

from __future__ import annotations

import dataclasses
import http.client
import json
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, cast

from . import __version__

SECONDS = 10.0
ANSWER_MAX = 16384
# mclo.gs' limits are 10 MiB and 25,000 lines; the portal's log is far smaller (logs.LATEST_LINES).
CONTENT_MAX = 1024 * 1024
LOG_ID = re.compile(r"^[A-Za-z0-9]{1,32}$")
TOKEN = re.compile(r"^[A-Za-z0-9]{16,128}$")
SOURCE = "minecraft-portal"


class ShareFailed(Exception):
    """mclo.gs gave no usable answer (no network, a timeout, a refusal, an answer not as said)."""


@dataclasses.dataclass(frozen=True)
class Shared:
    """A log shared: its id and address at mclo.gs, the token that takes it down, and when."""

    id: str  # pylint: disable=invalid-name  # mclo.gs' name
    url: str
    token: str
    at: float


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """No redirect followed (a 3xx is no answer)."""

    def redirect_request(self, *_: Any, **__: Any) -> None:
        """None: urllib raises the 3xx as an HTTPError."""
        return None


OPENER = urllib.request.build_opener(NoRedirect())
# Requests at once at most (one more fails at once): view's threads are never all held waiting.
AT_ONCE = threading.BoundedSemaphore(2)


def call(request: urllib.request.Request) -> dict[str, Any]:
    """The service's JSON answer to a request ({"success": true, …}), each read and write of it
    within SECONDS; ShareFailed otherwise."""
    if not AT_ONCE.acquire(blocking=False):  # pylint: disable=consider-using-with  # released below
        raise ShareFailed("too many at once")
    try:
        with OPENER.open(request, timeout=SECONDS) as answer:
            body = answer.read(ANSWER_MAX + 1)
    except urllib.error.HTTPError as error:
        raise ShareFailed(f"mclo.gs answered {error.code}") from error
    except (OSError, ValueError, http.client.HTTPException) as error:
        raise ShareFailed(f"mclo.gs cannot be reached: {type(error).__name__}") from error
    finally:
        AT_ONCE.release()
    if len(body) > ANSWER_MAX:
        raise ShareFailed("mclo.gs' answer is too long")
    try:
        data: Any = json.loads(body)
    except (ValueError, RecursionError) as error:
        raise ShareFailed("mclo.gs' answer is no JSON") from error
    if not isinstance(data, dict) or cast(dict[str, Any], data).get("success") is not True:
        raise ShareFailed("mclo.gs refused it")
    return cast(dict[str, Any], data)


def site_of(api: str) -> str:
    """The address a log of the API is shown at: api.mclo.gs's at mclo.gs, any other at its own host."""
    host = urllib.parse.urlsplit(api).hostname or ""
    return "https://" + (host.removeprefix("api.") if host.startswith("api.") else host)


def share(api: str, text: str, now: float) -> Shared:
    """The text shared at the API (POST <api>/1/log); ShareFailed without a usable answer (also
    one whose link is not the service's own address for its id)."""
    body = json.dumps({"content": text[-CONTENT_MAX:], "source": SOURCE}).encode()
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": f"minecraft-portal/{__version__}",
    }
    data = call(urllib.request.Request(f"{api}/1/log", body, headers, method="POST"))
    log_id, url, token = data.get("id"), data.get("url"), data.get("token")
    if not (isinstance(log_id, str) and LOG_ID.fullmatch(log_id)):
        raise ShareFailed("mclo.gs answered no id")
    if not isinstance(url, str) or url != f"{site_of(api)}/{log_id}":
        raise ShareFailed("mclo.gs answered another address")
    if not (isinstance(token, str) and TOKEN.fullmatch(token)):
        raise ShareFailed("mclo.gs answered no token")
    return Shared(log_id, url, token, now)


def take_down(api: str, shared: Shared) -> None:
    """The shared log deleted at the API (DELETE <api>/1/log/<id>, its token); ShareFailed when
    that is not confirmed."""
    headers = {
        "Authorization": f"Bearer {shared.token}",
        "Accept": "application/json",
        "User-Agent": f"minecraft-portal/{__version__}",
    }
    call(urllib.request.Request(f"{api}/1/log/{shared.id}", None, headers, method="DELETE"))
