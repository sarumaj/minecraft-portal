"""The host's side of the browser test (README.md, Browser test): its folders and files as the
host's jobs write them, for two servers (main and creative), at the time of writing. The portal's
harness (serve.py) lays them out; the test (check_live.py) changes them while a page is open, as
the host would. The standard library alone: it runs in the portal's image and in Playwright's."""

from __future__ import annotations

import hashlib
import io
import json
import os
import time
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

INSTANCES = {"main": "0123456789abcdef0123456789abcdef", "creative": "fedcba9876543210fedcba9876543210"}
# The folders of the modes' mounts, each with a folder per server.
PER_SERVER = (
    "requests",
    "decisions",
    "status",
    "packs",
    "applied",
    "imports",
    "import-status",
    "backups",
    "server-logs",
    "server-stats",
    "mods",
    "server-files",
)
SHARED = ("branding", "control", "control-status", "servers-status", "people", "server-requests")
# oscar: an admin; alice: a player (on main alone: creative is milo's to manage).
PEOPLE: dict[str, dict[str, list[str]]] = {
    "oscar": {"groups": ["family", "maintainers"]},
    "alice": {"groups": ["family"], "minecraft": ["Steve"]},
    "milo": {"groups": ["family"], "minecraft": ["Alex"]},
}


def stamp(now: float | None = None) -> str:
    """A UTC time as the host's files keep it."""
    return datetime.fromtimestamp(time.time() if now is None else now, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def write(path: Path, content: Any) -> None:
    """A JSON file replaced at once (written beside it, then renamed), as the host's jobs do."""
    partial = path.with_name(f".{path.name}.new")
    partial.write_text(json.dumps(content))
    os.replace(partial, path)


def lay_out(root: Path) -> None:
    """Every folder and the host's files as a fresh start finds them: both servers online."""
    for folder in SHARED:
        (root / folder).mkdir(parents=True, exist_ok=True)
    for folder in PER_SERVER:
        for server in INSTANCES:
            (root / folder / server).mkdir(parents=True, exist_ok=True)
    servers_status(root)
    write(root / "people" / "people.json", {"v": 1, "people": PEOPLE})
    control_status(root)
    for server, instance in INSTANCES.items():
        usage(root, server, 10.0)
        tail: dict[str, Any] = {"v": 1, "instance": instance, "updated": stamp(), "running": True, "lines": []}
        write(root / "server-logs" / server / "latest.json", tail)
        # A new file (a new inode): a page of an earlier test begins anew.
        log = root / "server-logs" / server / f"live-{instance}.log"
        partial = log.with_name(f".{log.name}.new")
        partial.write_text(f"[10:00:00] [Server thread/INFO]: {server} started\n")
        os.replace(partial, log)
    mods(root)
    server_files(root)


def servers_status(root: Path, **changes: dict[str, Any]) -> None:
    """The host's servers-status: main (oscar's) and creative (oscar's, managed by milo), active;
    changes: a server's id to fields of its entry changed (check_layout.py: kind, tier_change)."""
    entries = {
        server: {
            "instance": instance,
            # creative's title long enough for the server switcher's widest choice on a phone.
            "title": "Main" if server == "main" else "The Long Named Family Creative Server",
            "address": f"{server}.minecraft.example.org",
            "kind": "panel",
            "state": "active",
            "tier": "small",
            "owner": "oscar",
            "managers": ["milo"] if server == "creative" else [],
            "stale_grants": [],
            **({"mods": {"loader": "fabric", "minecraft": "1.21.11"}} if server == "main" else {}),
            **changes.get(server, {}),
        }
        for server, instance in INSTANCES.items()
    }
    content = {"v": 1, "updated": stamp(), "running": None, "servers": entries, "deleted": {}, "requests": {}}
    write(root / "servers-status" / "status.json", content)


def mods(root: Path) -> None:
    """main's extra mods: texts of different lengths (none pinned: no Modrinth asked)."""
    entries = [
        {
            "project": project,
            "slug": title.lower().replace(" ", "-"),
            "title": title,
            "version": "",
            "version_number": "",
            "loader": "fabric",
            "minecraft": "1.21.11",
            "client": client,
            "added_by": "oscar",
            "added": "2026-12-27T18:00:00Z",
            "kind": "mod",
        }
        for project, title, client in (
            ("AANobbMI", "Sodium", "optional"),
            ("gvQqBUqZ", "Lithium", "unsupported"),
            ("P7dR8mSH", "A mod whose title is long enough to wrap on a phone", "required"),
        )
    ]
    content = {"v": 1, "instance": INSTANCES["main"], "updated": stamp(), "by": "oscar", "mods": entries}
    write(root / "mods" / "main" / "mods.json", content)


def server_files(root: Path) -> None:
    """main's files as the host copies them: config/ with two folders, and a data pack."""
    base = root / "server-files" / "main"
    entries: list[dict[str, Any]] = []
    for path in ("config/lithium.properties", "config/voicechat/voicechat-server.properties", "config/a/b/deep.toml"):
        data = f"# {path}\n".encode()
        target = base / "tree" / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        entries.append({"path": path, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(), "text": True})
    entries.append({"path": "world/datapacks/terralith.zip", "size": 9_000_000, "sha256": "a" * 64, "text": False})
    write(base / "index.json", {"v": 1, "instance": INSTANCES["main"], "updated": stamp(), "files": entries})


def control_status(
    root: Path,
    states: dict[str, str] | None = None,
    requests: dict[str, dict[str, Any]] | None = None,
    pending: bool = False,
) -> None:
    """The control job's status: each server's state (online unless states says otherwise) and
    its control requests (requests: creative's, by id); pending: main's settings changed, applied
    at its next start."""
    settings: dict[str, Any] = {"values": {}, "restart_pending": True}
    servers: dict[str, Any] = {
        server: {
            "instance": instance,
            "server": {
                "state": (states or {}).get(server, "online"),
                "players": list[str](),
                "max_players": 20,
                "updated": stamp(),
            },
            "requests": (requests or {}) if server == "creative" else {},
            **({"settings": settings} if pending and server == "main" else {}),
        }
        for server, instance in INSTANCES.items()
    }
    write(root / "control-status" / "status.json", {"servers": servers})


def busy(root: Path) -> None:
    """main as a busy server: 15 players online, 12 bans, 20 recent requests (check_layout.py)."""
    players = [f"Player_{n:02d}" for n in range(15)]
    requests = {
        f"20261214T09{n:02d}00Z-0123ab{n:02d}": {
            "action": "backup",
            "by": "oscar",
            "created": stamp(time.time() - 60 * (n + 1)),
            "state": "done",
            "message": "done",
        }
        for n in range(20)
    }
    entry: dict[str, Any] = {
        "instance": INSTANCES["main"],
        "server": {"state": "online", "players": players, "max_players": 20, "updated": stamp()},
        "requests": requests,
        "players": {"ops": [], "inventory_ops": [], "bans": [f"Griefer_{n}" for n in range(12)]},
    }
    write(root / "control-status" / "status.json", {"servers": {"main": entry}})


def many(root: Path) -> None:
    """main with long lists (check_layout.py): 60 backups over three days, 30 bans."""
    for number in range(60):
        day, hour = 14 - number // 20, 23 - number % 20
        (root / "backups" / "main" / f"2026-12-{day:02d}T{hour:02d}0000Z-manual.tar.gz").write_bytes(b"x")
    entry: dict[str, Any] = {
        "instance": INSTANCES["main"],
        "server": {"state": "online", "players": [], "max_players": 20, "updated": stamp()},
        "players": {"ops": [], "inventory_ops": [], "bans": [f"Griefer_{n:02d}" for n in range(30)]},
    }
    write(root / "control-status" / "status.json", {"servers": {"main": entry}})


def usage(root: Path, server: str, cpu: float) -> None:
    """The host's usage sample of a server: cpu per cent of its one core."""
    now = time.time()
    sample = {"at": stamp(now), "cpu_percent": cpu, "mem_bytes": 2 * 1024**3, "tps": 20.0}
    content = {
        "v": 1,
        "instance": INSTANCES[server],
        "updated": stamp(now),
        "interval": 10,
        "cpu_percent": cpu,
        "cpu_cores": 1.0,
        "mem_bytes": 2 * 1024**3,
        "mem_limit": 4 * 1024**3,
        "tps": 20.0,
        "mspt": 10.0,
        "history": [sample],
    }
    write(root / "server-stats" / server / "stats.json", content)


def append_log(root: Path, server: str, *lines: str) -> None:
    """Lines appended to the server's append-only log tail, as the host's log job does."""
    path = root / "server-logs" / server / f"live-{INSTANCES[server]}.log"
    with open(path, "a", encoding="utf-8") as file:
        file.write("".join(f"{line}\n" for line in lines))


# Modrinth's answers as the portal's fake asks them (serve.py, no network): a mod (Pack0001) whose
# newest version does not work with a library (Inpack01) that main's modpack brings (modpack()).
MODRINTH: dict[str, Any] = {
    "/project/Pack0001": {
        "id": "Pack0001",
        "project_id": "Pack0001",
        "slug": "example-mod",
        "title": "Example Mod",
        "description": "A mod for the browser test.",
        "downloads": 10,
        "client_side": "optional",
        "server_side": "required",
        "project_type": "mod",
    },
    "/project/Pack0001/version": [
        {
            "id": "Ver00001",
            "version_number": "1.0.0",
            "version_type": "release",
            "date_published": "2026-12-01T10:00:00Z",
            "loaders": ["fabric"],
            "game_versions": ["1.21.11"],
            "dependencies": [{"project_id": "Inpack01", "dependency_type": "incompatible"}],
        }
    ],
    "/projects": [{"id": "Inpack01", "slug": "pack-library", "title": "Pack Library"}],
    "/project/Rpack001": {
        "id": "Rpack001",
        "project_id": "Rpack001",
        "slug": "example-look",
        "title": "Example Look",
        "description": "A resource pack for the browser test.",
        "downloads": 10,
        "project_type": "resourcepack",
    },
    "/project/Rpack001/version": [
        {
            "id": "Rver0001",
            "project_id": "Rpack001",
            "version_number": "1.0.0",
            "version_type": "release",
            "date_published": "2026-12-01T10:00:00Z",
            "loaders": ["minecraft"],
            "game_versions": ["1.21.11"],
            "files": [
                {
                    "url": "https://cdn.modrinth.com/data/Rpack001/versions/Rver0001/look.zip",
                    "filename": "look.zip",
                    "size": 1000,
                    "primary": True,
                    "hashes": {"sha1": "abababababababababababababababababababab"},
                }
            ],
        },
        {
            "id": "Rver0002",
            "project_id": "Rpack001",
            "version_number": "1.0.0 with every extra texture, a long name",
            "version_type": "release",
            "date_published": "2026-12-01T10:00:00Z",
            "loaders": ["minecraft"],
            "game_versions": ["1.21.11"],
            "files": [
                {
                    "url": "https://cdn.modrinth.com/data/Rpack001/versions/Rver0002/look.zip",
                    "filename": "look.zip",
                    "size": 300000000,
                    "primary": True,
                    "hashes": {"sha1": "abababababababababababababababababababab"},
                }
            ],
        },
        {
            "id": "Rver0003",
            "project_id": "Rpack001",
            "version_number": "0.9.0",
            "version_type": "release",
            "date_published": "2026-12-01T10:00:00Z",
            "loaders": ["minecraft"],
            "game_versions": ["1.21.11"],
            "files": [
                {
                    "url": "https://cdn.modrinth.com/data/Rpack001/versions/Rver0003/look.zip",
                    "filename": "look.zip",
                    "size": 900,
                    "primary": True,
                    "hashes": {"sha1": "abababababababababababababababababababab"},
                }
            ],
        },
    ],
}


def resource_pack(root: Path) -> None:
    """main's resource pack chosen from Modrinth (Rpack001's first version), the host applying them."""
    status = json.loads((root / "servers-status" / "status.json").read_text())
    write(root / "servers-status" / "status.json", status | {"resource_packs": True})
    pack = {
        "project": "Rpack001",
        "slug": "example-look",
        "title": "Example Look",
        "version": "Rver0001",
        "version_number": "1.0.0",
        "minecraft": "1.21.11",
        "url": "https://cdn.modrinth.com/data/Rpack001/versions/Rver0001/look.zip",
        "sha1": "ab" * 20,
        "size": 1000,
        "required": True,
        "prompt": "A prompt long enough to wrap on a phone, as players see it before the download",
        "chosen_by": "oscar",
        "chosen": "2026-12-30T09:00:00Z",
    }
    content = {"v": 1, "instance": INSTANCES["main"], "updated": stamp(), "by": "oscar", "pack": pack}
    write(root / "mods" / "main" / "resourcepack.json", content)


def modpack(root: Path) -> Path:
    """main runs a modpack whose index brings Inpack01 from Modrinth (CURRENT.txt names it); the
    folder's files, for the test to remove."""
    url = "https://cdn.modrinth.com/data/Inpack01/versions/Ver00002/pack-library.jar"
    index: dict[str, Any] = {
        "formatVersion": 1,
        "game": "minecraft",
        "versionId": "1.0.0",
        "name": "Ours",
        "files": [{"path": "mods/pack-library.jar", "hashes": {}, "downloads": [url], "fileSize": 1}],
        "dependencies": {"minecraft": "1.21.11", "fabric-loader": "0.18.4"},
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("modrinth.index.json", json.dumps(index))
    folder = root / "packs" / "main"
    (folder / "ours.mrpack").write_bytes(buffer.getvalue())
    (folder / "CURRENT.txt").write_text("The server runs ours.mrpack\n")
    return folder
