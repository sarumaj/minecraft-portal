"""The settings, from the environment (README.md, Environment)."""

from __future__ import annotations

import dataclasses
import re
import urllib.parse
from collections.abc import Mapping
from pathlib import Path

MODES = ("view", "decide", "packs", "imports", "control", "servers")
# The form secret's least length: it signs every form's token.
SECRET_MIN = 32
MB = 1_000_000
GROUP = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
SERVER_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
# A new server's name (its id and DNS label, fixed at its creation): 3 to 20 lower-case letters,
# digits and "-", starting with a letter, not ending in "-", no "--" (IDN's xn--).
SERVER_NAME = re.compile(r"^(?!.*--)[a-z][a-z0-9-]{1,18}[a-z0-9]$")
DOMAIN = re.compile(
    r"^(?=.{1,253}$)[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$"
)
URL_MAX = 2048
# GROUP_NOUN's longest length: it stands in sentences.
NOUN_MAX = 40
RESERVED_NAME = re.compile(r"^[A-Za-z0-9_]{3,16}$|^[0-9a-fA-F-]{32,36}$")
# The settings of the single-server layout (0.4), each a file in a folder that now holds a
# folder per server: a container still given one stops at its start instead of writing beside
# the per-server folders.
REPLACED = {
    "REQUESTS_FILE": "REQUESTS_DIR",
    "DECISIONS_FILE": "DECISIONS_DIR",
    "STATUS_FILE": "SIGNUP_STATUS_DIR",
    "IMPORT_STATUS_FILE": "IMPORT_STATUS_DIR",
}


class ConfigError(ValueError):
    """A setting that is missing or not usable; the message names it."""


@dataclasses.dataclass(frozen=True)
class Config:  # pylint: disable=too-many-instance-attributes  # the settings, one field each
    """What the portal runs with."""

    mode: str
    secret: bytes
    # The per-function folders, each holding a folder per server (<folder>/<server id>/...).
    requests_dir: Path
    decisions_dir: Path
    signup_status_dir: Path
    packs_dir: Path
    applied_dir: Path | None
    branding_dir: Path
    imports_dir: Path = Path("/data/imports")
    import_status_dir: Path = Path("/data/import-status")
    family_group: str = "family"
    # The word the pages use for FAMILY_GROUP's people, plural or collective, without an article.
    group_noun: str = "friends"
    maintainer_group: str = "maintainers"
    reserved: frozenset[str] = frozenset()
    max_friends: int = 3
    max_per_day: int = 5
    max_upload: int = 256 * MB
    min_free: int = 512 * MB
    upload_seconds: int = 1800
    max_import: int = 4096 * MB
    import_seconds: int = 7200
    control_dir: Path = Path("/data/control")
    control_status_file: Path = Path("/data/control-status/status.json")
    backups_dir: Path = Path("/data/backups")
    starts_per_hour: int = 3
    # A family member may stop a server for another once it has been empty this long.
    replace_empty_minutes: int = 3
    server_requests_dir: Path = Path("/data/server-requests")
    # Server names no server may take besides lifecycle.RESERVED (the deployment's own).
    reserved_servers: frozenset[str] = frozenset()
    servers_status_file: Path = Path("/data/servers-status/status.json")
    people_file: Path = Path("/data/people/people.json")
    # The servers while the host's servers-status is not there yet (read-only).
    servers: tuple[str, ...] = ("main",)
    read_only: bool = False
    max_connections: int = 32
    port: int = 8080
    title: str = "Minecraft"
    sign_out_url: str = ""
    user_domain: str = ""

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> Config:  # pylint: disable=too-many-locals  # a setting each
        """The settings from the environment; ConfigError when one is wrong."""
        mode = environ.get("MODE", "view")
        if mode not in MODES:
            raise ConfigError(f"MODE is one of {', '.join(MODES)}, not {mode!r}")
        for old, new in REPLACED.items():
            if old in environ:
                raise ConfigError(f"{old} is replaced by {new} (a folder with a folder per server)")
        read_only = environ.get("READ_ONLY", "0")
        if read_only not in ("", "0", "1"):
            raise ConfigError(f"READ_ONLY is 0 or 1, not {read_only!r}")
        secret_file = Path(environ.get("SECRET_FILE", "/run/secrets/portal"))
        try:
            secret = secret_file.read_bytes().strip()
        except OSError as error:
            raise ConfigError(f"SECRET_FILE {secret_file} cannot be read: {error.strerror}") from error
        if len(secret) < SECRET_MIN:
            raise ConfigError(f"SECRET_FILE holds fewer than {SECRET_MIN} characters")
        groups = {
            "FAMILY_GROUP": environ.get("FAMILY_GROUP", "family"),
            "MAINTAINER_GROUP": environ.get("MAINTAINER_GROUP", "maintainers"),
        }
        for key, value in groups.items():
            if not GROUP.fullmatch(value):
                raise ConfigError(f"{key} is no group name: {value!r}")
        group_noun = " ".join(environ.get("GROUP_NOUN", "").split()) or "friends"
        if len(group_noun) > NOUN_MAX or not group_noun.isprintable():
            raise ConfigError(f"GROUP_NOUN is at most {NOUN_MAX} printable characters, not {group_noun!r}")
        reserved = listed(environ, "RESERVED", RESERVED_NAME, "Minecraft name")
        reserved_servers = listed(environ, "RESERVED_SERVERS", SERVER_ID, "server name")
        servers = tuple(item.strip() for item in environ.get("SERVERS", "main").split(",") if item.strip())
        if not servers or any(not SERVER_ID.fullmatch(item) for item in servers):
            raise ConfigError(f"SERVERS holds server ids ([a-z0-9][a-z0-9-]{{0,31}}), not {servers!r}")
        applied = environ.get("APPLIED_DIR", "")
        user_domain = environ.get("USER_DOMAIN", "")
        if user_domain and not DOMAIN.fullmatch(user_domain):
            raise ConfigError(f"USER_DOMAIN is no domain name: {user_domain!r}")
        return cls(
            mode=mode,
            secret=secret,
            requests_dir=Path(environ.get("REQUESTS_DIR", "/data/requests")),
            decisions_dir=Path(environ.get("DECISIONS_DIR", "/data/decisions")),
            signup_status_dir=Path(environ.get("SIGNUP_STATUS_DIR", "/data/status")),
            packs_dir=Path(environ.get("PACKS_DIR", "/data/packs")),
            applied_dir=Path(applied) if applied else None,
            branding_dir=Path(environ.get("BRANDING_DIR", "/branding")),
            imports_dir=Path(environ.get("IMPORTS_DIR", "/data/imports")),
            import_status_dir=Path(environ.get("IMPORT_STATUS_DIR", "/data/import-status")),
            family_group=groups["FAMILY_GROUP"],
            group_noun=group_noun,
            maintainer_group=groups["MAINTAINER_GROUP"],
            reserved=reserved,
            max_friends=number(environ, "MAX_FRIENDS", 3, 0),
            max_per_day=number(environ, "MAX_PER_DAY", 5, 1),
            max_upload=number(environ, "MAX_UPLOAD_MB", 256, 1) * MB,
            min_free=number(environ, "MIN_FREE_MB", 512, 0) * MB,
            upload_seconds=number(environ, "UPLOAD_SECONDS", 1800, 10),
            max_import=number(environ, "MAX_IMPORT_MB", 4096, 1) * MB,
            import_seconds=number(environ, "IMPORT_SECONDS", 7200, 10),
            control_dir=Path(environ.get("CONTROL_DIR", "/data/control")),
            control_status_file=Path(environ.get("CONTROL_STATUS_FILE", "/data/control-status/status.json")),
            backups_dir=Path(environ.get("BACKUPS_DIR", "/data/backups")),
            starts_per_hour=number(environ, "STARTS_PER_HOUR", 3, 1),
            replace_empty_minutes=number(environ, "REPLACE_EMPTY_MINUTES", 3, 0),
            server_requests_dir=Path(environ.get("SERVER_REQUESTS_DIR", "/data/server-requests")),
            reserved_servers=reserved_servers,
            servers_status_file=Path(environ.get("SERVERS_STATUS_FILE", "/data/servers-status/status.json")),
            people_file=Path(environ.get("PEOPLE_FILE", "/data/people/people.json")),
            servers=servers,
            read_only=read_only == "1",
            max_connections=number(environ, "MAX_CONNECTIONS", 32, 1),
            port=number(environ, "PORT", 8080, 1),
            title=environ.get("TITLE", "Minecraft")[:60] or "Minecraft",
            sign_out_url=sign_out(environ.get("SIGN_OUT_URL", "")),
            user_domain=user_domain,
        )


def sign_out(url: str) -> str:
    """SIGN_OUT_URL: empty (no sign-out link) or an https address of at most URL_MAX printable
    ASCII characters without spaces or backslashes, with a host (and a usable port), without
    credentials; ConfigError otherwise."""
    if not url:
        return ""
    try:
        parts = urllib.parse.urlsplit(url)
        host = parts.hostname if "@" not in parts.netloc else None  # no credentials
        _ = parts.port  # a port that is no number, or out of range, raises here
    except ValueError:  # a broken [IPv6] host or port
        host = None
    plain_ascii = url.isascii() and all(33 <= ord(char) <= 126 and char != "\\" for char in url)
    if len(url) > URL_MAX or not plain_ascii or not url.startswith("https://") or not host:
        raise ConfigError(f"SIGN_OUT_URL is an https address, not {url!r}")
    return url


def listed(environ: Mapping[str, str], key: str, pattern: re.Pattern[str], what: str) -> frozenset[str]:
    """A comma-separated setting's names, each one the pattern matches; ConfigError otherwise."""
    names = frozenset(name.strip() for name in environ.get(key, "").split(",") if name.strip())
    for name in names:
        if not pattern.fullmatch(name):
            raise ConfigError(f"{key} holds no {what}: {name!r}")
    return names


def number(environ: Mapping[str, str], key: str, default: int, least: int) -> int:
    """A whole number setting of at least least; ConfigError otherwise."""
    text = environ.get(key, "")
    if not text:
        return default
    if not (text.isascii() and text.isdigit()) or int(text) < least:
        raise ConfigError(f"{key} is a whole number of at least {least}, not {text!r}")
    return int(text)
