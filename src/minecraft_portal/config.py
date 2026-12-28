"""The settings, from the environment (README.md, Environment)."""

from __future__ import annotations

import dataclasses
import re
import urllib.parse
from collections.abc import Mapping
from pathlib import Path
from typing import Any, cast

MODES = ("view", "decide", "packs", "imports", "control", "servers", "engine", "live")
# Who does the servers' work: the host's jobs through the file contracts, or the portal's own engine
# against the Docker API (MODE=engine).
BACKENDS = ("files", "docker")
# A Docker image's reference, a container name's prefix, a memory tier (name=MB).
IMAGE = re.compile(r"^[a-z0-9][a-z0-9._/-]{0,200}(:[A-Za-z0-9_][A-Za-z0-9_.-]{0,127})?(@sha256:[0-9a-f]{64})?$")
PREFIX = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,30}$")
TIER_SPEC = re.compile(r"^([a-z][a-z0-9-]{0,15})=([0-9]{3,6})$")
SERVER_TYPE = re.compile(r"^[A-Z][A-Z_]{1,31}$")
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
# MODRINTH_CONTACT at most (a mail address or a URL in the User-Agent).
CONTACT_MAX = 100
# A request header's name as a setting may give it (HEADER_USER, ...): letters, digits and "-".
HEADER = re.compile(r"^[A-Za-z][A-Za-z0-9-]{0,63}$")
# The headers no identity header may be: the browser's, the proxy's own and the request's framing.
NOT_IDENTITY = frozenset(
    {
        "host",
        "origin",
        "referer",
        "cookie",
        "authorization",
        "content-type",
        "content-length",
        "transfer-encoding",
        "connection",
        "sec-fetch-site",
        "x-real-ip",
        "x-forwarded-for",
        "x-forwarded-host",
        "x-forwarded-proto",
        "user-agent",
    }
)
# The proxy's identity headers by default (Authelia's, and the forward authentication's of many others).
HEADERS = {
    "HEADER_USER": "Remote-User",
    "HEADER_GROUPS": "Remote-Groups",
    "HEADER_EMAIL": "Remote-Email",
    "HEADER_NAME": "Remote-Name",
}
# AUTH_MODE: the proxy's headers (forward authentication), or the portal's own OpenID Connect sign-in.
AUTH_MODES = ("proxy", "oidc")
# A client secret that signs ID tokens (HS256) at least.
HS256_SECRET_MIN = 32
# An OAuth scope (RFC 6749, 3.3), a claim's name, a client id (printable ASCII).
SCOPE = re.compile(r"^[\x21\x23-\x5b\x5d-\x7e]{1,64}$")
CLAIM = re.compile(r"^[A-Za-z0-9_.:/-]{1,128}$")
CLIENT_ID = re.compile(r"^[\x21-\x7e]{1,255}$")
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
    # The players' groups (PLAYER_GROUPS, else FAMILY_GROUP) and the admins' (ADMIN_GROUPS, else
    # MAINTAINER_GROUP): a person in any one of them is a player, an admin (a maintainer).
    player_groups: frozenset[str] = frozenset({"family"})
    # The word the pages use for the players, plural or collective, without an article.
    group_noun: str = "friends"
    admin_groups: frozenset[str] = frozenset({"maintainers"})
    # The proxy's headers that name the person, their groups, their mail address and the name to show.
    header_user: str = "Remote-User"
    header_groups: str = "Remote-Groups"
    header_email: str = "Remote-Email"
    header_name: str = "Remote-Name"
    # The people's own Minecraft names (their profile page; None: not kept), and whether a new one
    # is looked up at Mojang first (profiles.NameCheck).
    profiles_dir: Path | None = None
    mojang_check: bool = True
    # The servers' extra mods (mods.py; None: no mod browser): <mods_dir>/<id>/mods.json, which
    # control writes and view reads; Modrinth's API (view's search) and a contact for its
    # User-Agent (optional).
    mods_dir: Path | None = None
    # The host's redacted log files per server (logs.py; None: no log shown):
    # <server_logs_dir>/<id>/failure.json (a failure's excerpt), which view reads.
    server_logs_dir: Path | None = None
    # The host's copy of each server's allowlisted files (datafiles.py; None: no files page):
    # <server_files_dir>/<id>/index.json and tree/, which view reads.
    server_files_dir: Path | None = None
    # The host's samples of each server's usage (stats.py; None: no usage shown):
    # <server_stats_dir>/<id>/stats.json, which view reads.
    server_stats_dir: Path | None = None
    modrinth_api: str = "https://api.modrinth.com/v2"
    modrinth_contact: str = ""
    # mclo.gs' API (MCLOGS_API, e.g. https://api.mclo.gs; "": no sharing), where view shares a
    # server's redacted log on request (logshare.py).
    mclogs_api: str = ""
    # How a person signs in (AUTH_MODE): proxy (the headers above) or oidc (the portal's own
    # OpenID Connect client, its session cookie in every mode). The portal's own address
    # (PUBLIC_URL, https://host, its redirect URI <public_url>/auth/callback); the issuer, the
    # client, the scopes, the claims for the name and groups, and how long a session holds.
    auth_mode: str = "proxy"
    public_url: str = ""
    oidc_issuer: str = ""
    oidc_client_id: str = ""
    oidc_client_secret: str = ""
    oidc_scopes: tuple[str, ...] = ("openid", "profile", "email", "groups")
    oidc_user_claim: str = "preferred_username"
    oidc_groups_claim: str = "groups"
    oidc_algorithm: str = "RS256"
    session_hours: int = 12
    # The roles granted in the portal: the policy snapshot every mode loads (POLICY_FILE, Casbin's
    # grouping lines), and the database the view mode keeps them in and writes it from (PORTAL_DB,
    # view alone); None: the roles come from the groups and the host's servers-status alone.
    policy_file: Path | None = None
    portal_db: Path | None = None
    # The portal's own accounts (LOCAL_ACCOUNTS=1, with AUTH_MODE=oidc): friends without an account
    # at the issuer, signed in with a passkey (view keeps them in PORTAL_DB); the issuer's name on
    # the sign-in page's button (OIDC_NAME, else its host).
    local_accounts: bool = False
    oidc_name: str = ""
    # Their passwords' least length (PASSWORD_MIN, 12 at least), and the mail server for the
    # sign-in links (SMTP_*; none: no mail, no sign-in link): host, port, security (starttls or
    # tls), user, password (SMTP_PASSWORD_FILE), sender.
    password_min: int = 12
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_security: str = "starttls"
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    # The OAuth2 providers a friend may sign in with (oauth2.PRESETS: OAUTH2_<NAME>_CLIENT_ID, its
    # secret, its redirect URI, by default <PUBLIC_URL>/auth/<name>/callback), view alone.
    oauth_providers: tuple[tuple[str, str, str, str], ...] = ()
    # SERVER_BACKEND, and the docker backend's engine (MODE=engine): the Docker API (DOCKER_URL, a
    # docker-socket-proxy's address), the image, the engine's data folder and the same folder as
    # the Docker host sees it (its containers' worlds), the tiers (name to MB), the containers'
    # prefix, port and network, the server type, and the limits.
    server_backend: str = "files"
    docker_url: str = ""
    docker_image: str = "docker.io/itzg/minecraft-server:stable"
    docker_data_dir: Path = Path("/data/engine")
    docker_host_data_dir: str = ""
    docker_tiers: dict[str, int] = dataclasses.field(default_factory=lambda: {"small": 2048, "medium": 4096})
    docker_prefix: str = "mc-"
    docker_port: int = 25565
    docker_network: str = ""
    docker_server_type: str = "VANILLA"
    docker_max_servers: int = 4
    docker_grace_days: int = 14
    docker_sleep_minutes: int = 15
    docker_create_needs: int = 2048 * MB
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
    # Live updates (live.py): view's pages open the live mode's stream (LIVE=1: the proxy sends
    # /live to it); the live mode's streams at most (LIVE_CONNECTIONS), a person's at most
    # (LIVE_PER_PERSON), and how long one lasts before the browser opens it anew (LIVE_SECONDS).
    live: bool = False
    live_connections: int = 64
    live_per_person: int = 6
    live_seconds: int = 300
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
        # The lists, when set, in place of the single groups of before (which stay their fallbacks).
        player_groups = listed(environ, "PLAYER_GROUPS", GROUP, "group name") or frozenset({groups["FAMILY_GROUP"]})
        admin_groups = listed(environ, "ADMIN_GROUPS", GROUP, "group name") or frozenset({groups["MAINTAINER_GROUP"]})
        headers = identity_headers(environ)
        mojang = environ.get("MOJANG_CHECK", "1")
        if mojang not in ("", "0", "1"):
            raise ConfigError(f"MOJANG_CHECK is 0 or 1, not {mojang!r}")
        profiles = environ.get("PROFILES_DIR", "")
        mods_dir = environ.get("MODS_DIR", "")
        server_logs = environ.get("SERVER_LOGS_DIR", "")
        server_files = environ.get("SERVER_FILES_DIR", "")
        server_stats = environ.get("SERVER_STATS_DIR", "")
        modrinth_api, contact = modrinth_settings(environ)
        auth = oidc_settings(environ, mode)
        docker = docker_settings(environ, mode)
        group_noun = " ".join(environ.get("GROUP_NOUN", "").split()) or "friends"
        if len(group_noun) > NOUN_MAX or not group_noun.isprintable():
            raise ConfigError(f"GROUP_NOUN is at most {NOUN_MAX} printable characters, not {group_noun!r}")
        reserved = listed(environ, "RESERVED", RESERVED_NAME, "Minecraft name")
        reserved_servers = listed(environ, "RESERVED_SERVERS", SERVER_ID, "server name")
        servers = tuple(item.strip() for item in environ.get("SERVERS", "main").split(",") if item.strip())
        if not servers or any(not SERVER_ID.fullmatch(item) for item in servers):
            raise ConfigError(f"SERVERS holds server ids ([a-z0-9][a-z0-9-]{{0,31}}), not {servers!r}")
        applied = environ.get("APPLIED_DIR", "")
        policy_file, portal_db = access_settings(environ, mode)
        local = local_settings(environ, mode, auth, policy_file, portal_db)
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
            policy_file=policy_file,
            portal_db=portal_db,
            **local,
            branding_dir=Path(environ.get("BRANDING_DIR", "/branding")),
            imports_dir=Path(environ.get("IMPORTS_DIR", "/data/imports")),
            import_status_dir=Path(environ.get("IMPORT_STATUS_DIR", "/data/import-status")),
            player_groups=player_groups,
            group_noun=group_noun,
            admin_groups=admin_groups,
            header_user=headers["HEADER_USER"],
            header_groups=headers["HEADER_GROUPS"],
            header_email=headers["HEADER_EMAIL"],
            header_name=headers["HEADER_NAME"],
            profiles_dir=Path(profiles) if profiles else None,
            mojang_check=mojang != "0",
            mods_dir=Path(mods_dir) if mods_dir else None,
            server_logs_dir=Path(server_logs) if server_logs else None,
            server_files_dir=Path(server_files) if server_files else None,
            server_stats_dir=Path(server_stats) if server_stats else None,
            modrinth_api=modrinth_api,
            modrinth_contact=contact,
            mclogs_api=mclogs_setting(environ),
            auth_mode=str(auth["auth_mode"]),
            public_url=str(auth["public_url"]),
            oidc_issuer=str(auth["oidc_issuer"]),
            oidc_client_id=str(auth["oidc_client_id"]),
            oidc_client_secret=str(auth["oidc_client_secret"]),
            oidc_scopes=cast(tuple[str, ...], auth["oidc_scopes"]),
            oidc_user_claim=str(auth["oidc_user_claim"]),
            oidc_groups_claim=str(auth["oidc_groups_claim"]),
            oidc_algorithm=str(auth["oidc_algorithm"]),
            **docker,
            session_hours=number(environ, "SESSION_HOURS", 12, 1) if auth_mode_of(auth) == "oidc" else 12,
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
            **live_settings(environ),
            port=number(environ, "PORT", 8080, 1),
            title=environ.get("TITLE", "Minecraft")[:60] or "Minecraft",
            sign_out_url=sign_out(environ.get("SIGN_OUT_URL", "")),
            user_domain=user_domain,
        )


def oidc_settings(environ: Mapping[str, str], mode: str) -> dict[str, object]:
    """AUTH_MODE and, for oidc, the client's settings: PUBLIC_URL (the portal's https origin),
    OIDC_ISSUER (an https address), OIDC_CLIENT_ID, the secret in OIDC_CLIENT_SECRET_FILE, the scopes
    (OIDC_SCOPES, openid among them), the claims (OIDC_USER_CLAIM, OIDC_GROUPS_CLAIM). The view mode
    signs people in and needs them all; the writers read the session alone (the form secret signs
    it), so they take them when given. ConfigError for one that is wrong."""
    auth_mode = environ.get("AUTH_MODE", "") or "proxy"
    if auth_mode not in AUTH_MODES:
        raise ConfigError(f"AUTH_MODE is proxy or oidc, not {auth_mode!r}")
    scopes = tuple(environ.get("OIDC_SCOPES", "openid profile email groups").replace(",", " ").split())
    found: dict[str, object] = {
        "auth_mode": auth_mode,
        "public_url": environ.get("PUBLIC_URL", "").rstrip("/"),
        "oidc_issuer": environ.get("OIDC_ISSUER", ""),
        "oidc_client_id": environ.get("OIDC_CLIENT_ID", ""),
        "oidc_client_secret": "",
        "oidc_scopes": scopes,
        "oidc_user_claim": environ.get("OIDC_USER_CLAIM", "") or "preferred_username",
        "oidc_groups_claim": environ.get("OIDC_GROUPS_CLAIM", "") or "groups",
        "oidc_algorithm": environ.get("OIDC_ALGORITHM", "") or "RS256",
    }
    if auth_mode != "oidc":
        return found
    if environ.get("SIGN_OUT_URL"):
        raise ConfigError("SIGN_OUT_URL is the proxy's; with AUTH_MODE=oidc the portal signs out itself")
    needed = mode == "view"
    public_url = str(found["public_url"])
    if (needed or public_url) and not https_origin(public_url):
        raise ConfigError(f"PUBLIC_URL is the portal's https address without a path, not {public_url!r}")
    issuer = str(found["oidc_issuer"])
    if (needed or issuer) and not (https_origin(issuer, path=True) and "?" not in issuer and "#" not in issuer):
        raise ConfigError(f"OIDC_ISSUER is an https address, not {issuer!r}")
    client_id = str(found["oidc_client_id"])
    if (needed or client_id) and not CLIENT_ID.fullmatch(client_id):
        raise ConfigError("OIDC_CLIENT_ID is 1 to 255 printable ASCII characters")
    if "openid" not in scopes or not all(SCOPE.fullmatch(scope) for scope in scopes) or len(scopes) > 20:
        raise ConfigError(f"OIDC_SCOPES are scopes, openid among them, not {' '.join(scopes)!r}")
    if found["oidc_algorithm"] not in ("RS256", "HS256"):
        raise ConfigError(f"OIDC_ALGORITHM is RS256 or HS256, not {found['oidc_algorithm']!r}")
    for key in ("oidc_user_claim", "oidc_groups_claim"):
        if not CLAIM.fullmatch(str(found[key])):
            raise ConfigError(f"{key.upper()} is no claim's name: {found[key]!r}")
    if needed:
        found["oidc_client_secret"] = client_secret(environ, str(found["oidc_algorithm"]))
    return found


def access_settings(environ: Mapping[str, str], mode: str) -> tuple[Path | None, Path | None]:
    """POLICY_FILE (the policy snapshot, in a folder that is there) and PORTAL_DB (the view mode's
    database, in a folder that is there; it needs POLICY_FILE, which it writes). The other modes
    never open the database: PORTAL_DB set for one is refused. ConfigError otherwise."""
    policy_text, db_text = environ.get("POLICY_FILE", ""), environ.get("PORTAL_DB", "")
    policy_file = Path(policy_text) if policy_text else None
    portal_db = Path(db_text) if db_text else None
    if policy_file is not None and not policy_file.parent.is_dir():
        raise ConfigError(f"POLICY_FILE {policy_file}: its folder is not there")
    if portal_db is not None:
        if mode != "view":
            raise ConfigError("PORTAL_DB is the view mode's alone (the other modes read POLICY_FILE)")
        if policy_file is None:
            raise ConfigError("PORTAL_DB needs POLICY_FILE (the policy snapshot it writes)")
        if not portal_db.parent.is_dir():
            raise ConfigError(f"PORTAL_DB {portal_db}: its folder is not there")
    return policy_file, portal_db


def local_settings(
    environ: Mapping[str, str], mode: str, auth: dict[str, object], policy_file: Path | None, portal_db: Path | None
) -> dict[str, Any]:
    """LOCAL_ACCOUNTS (0 or 1) and, with 1, OIDC_NAME (the issuer's name on the sign-in page, at most
    40 printable characters; else the issuer's host). Local accounts need the portal's own sign-in
    (AUTH_MODE=oidc: never the proxy's headers, which another sign-in sets) but in MODE=engine (it
    signs nobody in), POLICY_FILE in every mode (their roles) and PORTAL_DB in view (the accounts).
    ConfigError otherwise."""
    switch = environ.get("LOCAL_ACCOUNTS", "0") or "0"
    if switch not in ("0", "1"):
        raise ConfigError(f"LOCAL_ACCOUNTS is 0 or 1, not {switch!r}")
    if switch == "0":
        return {}
    if mode != "engine" and auth["auth_mode"] != "oidc":
        raise ConfigError("LOCAL_ACCOUNTS=1 needs AUTH_MODE=oidc (the portal's own sign-in)")
    if policy_file is None:
        raise ConfigError("LOCAL_ACCOUNTS=1 needs POLICY_FILE (the local accounts' roles)")
    if mode == "view" and portal_db is None:
        raise ConfigError("LOCAL_ACCOUNTS=1 needs PORTAL_DB in view (the accounts)")
    issuer = str(auth["oidc_issuer"])
    name = " ".join(environ.get("OIDC_NAME", "").split()) or (urllib.parse.urlsplit(issuer).hostname or "")
    if len(name) > NOUN_MAX or not name.isprintable():
        raise ConfigError(f"OIDC_NAME is at most {NOUN_MAX} printable characters, not {name!r}")
    found: dict[str, Any] = {
        "local_accounts": True,
        "oidc_name": name,
        "password_min": number(environ, "PASSWORD_MIN", 12, 12),
    }
    return found | smtp_settings(environ, mode) | oauth_settings(environ, mode, str(auth["public_url"]))


def oauth_settings(environ: Mapping[str, str], mode: str, public_url: str) -> dict[str, Any]:
    """The OAuth2 providers configured (view alone): for each preset NAME with OAUTH2_<NAME>_CLIENT_ID
    set, its secret (OAUTH2_<NAME>_CLIENT_SECRET_FILE, else OAUTH2_<NAME>_CLIENT_SECRET) and its
    redirect URI (OAUTH2_<NAME>_REDIRECT_URI, an https address; by default the portal's own,
    <PUBLIC_URL>/auth/<name>/callback, as the OpenID Connect client's). ConfigError otherwise."""
    from .oauth2 import PRESETS  # pylint: disable=import-outside-toplevel  # config stays light to import

    if mode != "view":
        return {}
    found: list[tuple[str, str, str, str]] = []
    for name in PRESETS:
        key = f"OAUTH2_{name.upper()}"
        client_id = environ.get(f"{key}_CLIENT_ID", "")
        if not client_id:
            continue
        if not CLIENT_ID.fullmatch(client_id):
            raise ConfigError(f"{key}_CLIENT_ID is 1 to 255 printable ASCII characters")
        secret = environ.get(f"{key}_CLIENT_SECRET", "")
        secret_file = environ.get(f"{key}_CLIENT_SECRET_FILE", "")
        if secret_file:
            try:
                secret = Path(secret_file).read_text(encoding="utf-8").strip()
            except (OSError, UnicodeError) as error:
                raise ConfigError(f"{key}_CLIENT_SECRET_FILE {secret_file} cannot be read") from error
        if not secret or not secret.isprintable():
            raise ConfigError(f"{key}_CLIENT_SECRET_FILE (or {key}_CLIENT_SECRET) holds no client secret")
        redirect = environ.get(f"{key}_REDIRECT_URI", "") or f"{public_url}/auth/{name}/callback"
        if not https_origin(redirect, path=True) or "?" in redirect or "#" in redirect:
            raise ConfigError(f"{key}_REDIRECT_URI is an https address, not {redirect!r}")
        found.append((name, client_id, secret, redirect))
    return {"oauth_providers": tuple(found)}


def smtp_settings(environ: Mapping[str, str], mode: str) -> dict[str, Any]:
    """SMTP_HOST (none: no mail) and with it SMTP_PORT, SMTP_SECURITY (starttls or tls),
    SMTP_USER and the password in SMTP_PASSWORD_FILE (both or neither), SMTP_FROM (an address);
    read in view alone (the one mode that sends mail). ConfigError otherwise."""
    host = environ.get("SMTP_HOST", "")
    if not host or mode != "view":
        return {}
    if not DOMAIN.fullmatch(host):
        raise ConfigError(f"SMTP_HOST is a host name, not {host!r}")
    security = environ.get("SMTP_SECURITY", "") or "starttls"
    if security not in ("starttls", "tls"):
        raise ConfigError(f"SMTP_SECURITY is starttls or tls, not {security!r}")
    sender = environ.get("SMTP_FROM", "")
    if not re.fullmatch(r"[^@\s<>]{1,64}@[A-Za-z0-9.-]{1,253}", sender):
        raise ConfigError(f"SMTP_FROM is a mail address, not {sender!r}")
    user, password = environ.get("SMTP_USER", ""), ""
    if user:
        secret_file = Path(environ.get("SMTP_PASSWORD_FILE", "/run/secrets/smtp"))
        try:
            password = secret_file.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeError) as error:
            raise ConfigError(f"SMTP_PASSWORD_FILE {secret_file} cannot be read") from error
    return {
        "smtp_host": host,
        "smtp_port": number(environ, "SMTP_PORT", 587 if security == "starttls" else 465, 1),
        "smtp_security": security,
        "smtp_user": user,
        "smtp_password": password,
        "smtp_from": sender,
    }


def client_secret(environ: Mapping[str, str], algorithm: str) -> str:
    """The OpenID Connect client's secret, from OIDC_CLIENT_SECRET_FILE: printable, and for HS256
    (it signs the ID tokens then) at least HS256_SECRET_MIN characters; ConfigError otherwise."""
    secret_file = Path(environ.get("OIDC_CLIENT_SECRET_FILE", "/run/secrets/oidc"))
    try:
        secret = secret_file.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError) as error:
        raise ConfigError(f"OIDC_CLIENT_SECRET_FILE {secret_file} cannot be read") from error
    if not secret or not secret.isprintable():
        raise ConfigError("OIDC_CLIENT_SECRET_FILE holds no client secret")
    if algorithm == "HS256" and len(secret) < HS256_SECRET_MIN:
        raise ConfigError(f"OIDC_ALGORITHM HS256 needs a client secret of at least {HS256_SECRET_MIN} characters")
    return secret


def docker_settings(environ: Mapping[str, str], mode: str) -> dict[str, Any]:
    """SERVER_BACKEND and, for MODE=engine (the docker backend alone), the engine's settings:
    DOCKER_URL (http or https, a docker-socket-proxy's), DOCKER_HOST_DATA_DIR (an absolute path on
    the Docker host), DOCKER_DATA_DIR, DOCKER_IMAGE, DOCKER_TIERS (name=MB, comma-separated),
    DOCKER_PREFIX, DOCKER_PORT, DOCKER_NETWORK, DOCKER_SERVER_TYPE, MAX_SERVERS, GRACE_DAYS,
    SLEEP_MINUTES, CREATE_NEEDS_MB. The other modes read none of them. ConfigError for one wrong."""
    backend = environ.get("SERVER_BACKEND", "") or "files"
    if backend not in BACKENDS:
        raise ConfigError(f"SERVER_BACKEND is files or docker, not {backend!r}")
    if mode != "engine":
        return {"server_backend": backend}
    if backend != "docker":
        raise ConfigError("MODE=engine is the docker backend's: SERVER_BACKEND=docker")
    url = docker_url(environ.get("DOCKER_URL", ""))
    host_dir = environ.get("DOCKER_HOST_DATA_DIR", "").rstrip("/")
    if not host_dir.startswith("/") or ".." in host_dir.split("/") or ":" in host_dir or not host_dir.isprintable():
        raise ConfigError(
            f"DOCKER_HOST_DATA_DIR is the data folder's absolute path on the Docker host, not {host_dir!r}"
        )
    image = environ.get("DOCKER_IMAGE", "") or "docker.io/itzg/minecraft-server:stable"
    prefix = environ.get("DOCKER_PREFIX", "") or "mc-"
    network = environ.get("DOCKER_NETWORK", "")
    server_type = environ.get("DOCKER_SERVER_TYPE", "") or "VANILLA"
    for key, value, pattern in (
        ("DOCKER_IMAGE", image, IMAGE),
        ("DOCKER_PREFIX", prefix, PREFIX),
        ("DOCKER_SERVER_TYPE", server_type, SERVER_TYPE),
    ):
        if not pattern.fullmatch(value):
            raise ConfigError(f"{key} is not usable: {value!r}")
    if network and not PREFIX.fullmatch(network):
        raise ConfigError(f"DOCKER_NETWORK is a network's name, not {network!r}")
    tiers: dict[str, int] = {}
    for item in (environ.get("DOCKER_TIERS", "") or "small=2048,medium=4096").split(","):
        found = TIER_SPEC.fullmatch(item.strip())
        if found is None or not 512 <= int(found.group(2)) <= 262_144:
            raise ConfigError(f"DOCKER_TIERS holds name=MB (512 to 262144), not {item.strip()!r}")
        tiers[found.group(1)] = int(found.group(2))
    return {
        "server_backend": backend,
        "docker_url": url,
        "docker_image": image,
        "docker_data_dir": Path(environ.get("DOCKER_DATA_DIR", "") or "/data/engine"),
        "docker_host_data_dir": host_dir,
        "docker_tiers": tiers,
        "docker_prefix": prefix,
        "docker_port": number(environ, "DOCKER_PORT", 25565, 1),
        "docker_network": network,
        "docker_server_type": server_type,
        "docker_max_servers": number(environ, "MAX_SERVERS", 4, 1),
        "docker_grace_days": number(environ, "GRACE_DAYS", 14, 1),
        "docker_sleep_minutes": number(environ, "SLEEP_MINUTES", 15, 1),
        "docker_create_needs": number(environ, "CREATE_NEEDS_MB", 2048, 0) * MB,
    }


def docker_url(url: str) -> str:
    """DOCKER_URL: an http(s) address with a host and no path or credentials (a docker-socket-proxy's,
    never a unix socket); ConfigError otherwise."""
    try:
        parts = urllib.parse.urlsplit(url)
        _ = parts.port
    except ValueError:
        parts = urllib.parse.urlsplit("")
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.path not in ("", "/") or "@" in url:
        raise ConfigError(f"DOCKER_URL is a docker-socket-proxy's http(s) address, not {url!r}")
    return url.rstrip("/")


def auth_mode_of(auth: dict[str, object]) -> str:
    """The sign-in's mode of oidc_settings' answer."""
    return str(auth["auth_mode"])


def modrinth_settings(environ: Mapping[str, str]) -> tuple[str, str]:
    """MODRINTH_API (an https address without query, no trailing /) and MODRINTH_CONTACT (for the
    User-Agent: at most CONTACT_MAX printable ASCII characters, no parentheses)."""
    api = environ.get("MODRINTH_API", "https://api.modrinth.com/v2").rstrip("/")
    if not https_origin(api, path=True) or "?" in api or "#" in api:
        raise ConfigError(f"MODRINTH_API is an https:// address without query, not {api!r}")
    contact = environ.get("MODRINTH_CONTACT", "")
    if len(contact) > CONTACT_MAX or not all(32 <= ord(char) <= 126 for char in contact) or set("()") & set(contact):
        raise ConfigError(
            f"MODRINTH_CONTACT is at most {CONTACT_MAX} printable ASCII characters without (, ), not {contact!r}"
        )
    return api, contact


def live_settings(environ: Mapping[str, str]) -> dict[str, Any]:
    """LIVE (0 or 1: view's pages open the live mode's stream), LIVE_CONNECTIONS, LIVE_PER_PERSON
    and LIVE_SECONDS (at least 30)."""
    on = environ.get("LIVE", "0")
    if on not in ("", "0", "1"):
        raise ConfigError(f"LIVE is 0 or 1, not {on!r}")
    return {
        "live": on == "1",
        "live_connections": number(environ, "LIVE_CONNECTIONS", 64, 1),
        "live_per_person": number(environ, "LIVE_PER_PERSON", 6, 1),
        "live_seconds": number(environ, "LIVE_SECONDS", 300, 30),
    }


def mclogs_setting(environ: Mapping[str, str]) -> str:
    """MCLOGS_API: "" (no sharing of logs), else an https address without path."""
    api = environ.get("MCLOGS_API", "").rstrip("/")
    if api and not https_origin(api):
        raise ConfigError(f"MCLOGS_API is an https:// address without path, not {api!r}")
    return api


def https_origin(url: str, path: bool = False) -> bool:
    """Whether url is an https address with a host (and a usable port), no credentials, of at most
    URL_MAX printable ASCII characters; with a path only when path."""
    if len(url) > URL_MAX or not url.isascii() or not all(33 <= ord(char) <= 126 for char in url):
        return False
    try:
        parts = urllib.parse.urlsplit(url)
        _ = parts.port
    except ValueError:
        return False
    plain = path or (parts.path in ("", "/") and not parts.query and not parts.fragment)
    return parts.scheme == "https" and bool(parts.hostname) and "@" not in parts.netloc and plain


def identity_headers(environ: Mapping[str, str]) -> dict[str, str]:
    """The proxy's identity headers (HEADER_USER, HEADER_GROUPS, HEADER_EMAIL, HEADER_NAME; HEADERS
    by default): header names, four different ones, none of NOT_IDENTITY; ConfigError otherwise."""
    found = {key: environ.get(key, "") or default for key, default in HEADERS.items()}
    for key, value in found.items():
        if not HEADER.fullmatch(value) or value.lower() in NOT_IDENTITY:
            raise ConfigError(f"{key} is no header the proxy may set for the person: {value!r}")
    if len({value.lower() for value in found.values()}) != len(found):
        raise ConfigError("HEADER_USER, HEADER_GROUPS, HEADER_EMAIL and HEADER_NAME are four different headers")
    return found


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
