"""The world's requests (control.py's control folder): a new world or one dimension reset
(control.WORLD_ACTIONS) from the import page's world form, and the backup a person's backup request
made, for the backups page's download."""

from __future__ import annotations

from typing import Any

from .control import BOOLEAN, LEVEL_TYPES, RESET_DIMENSIONS, SEED, WORLD_ACTIONS, Backup, ControlRefused, Request


def world_request(form: dict[str, str], server_id: str, role: str) -> dict[str, Any]:
    """A world action's request from the world form (action new_world or reset_dimension), with
    the person's role (owner or admin; the host checks it again): ControlRefused("world_confirm")
    unless the server's id was typed, ("world_invalid") for a field that is none of its values."""
    action = form.get("action", "")
    if action not in WORLD_ACTIONS:
        raise ControlRefused("world_invalid")
    if form.get("confirm", "").strip() != server_id:
        raise ControlRefused("world_confirm")
    if action == "reset_dimension":
        dimension = form.get("dimension", "")
        if dimension not in RESET_DIMENSIONS:
            raise ControlRefused("world_invalid")
        return {"action": action, "dimension": dimension, "role": role}
    seed, level_type = form.get("seed", "").strip(), form.get("level_type", "normal")
    if form.get("keep_seed", "") not in ("", "1"):
        raise ControlRefused("world_invalid")
    keep_seed = form.get("keep_seed") == "1"
    if level_type not in LEVEL_TYPES or not SEED.fullmatch(seed) or form.get("structures", "true") not in BOOLEAN:
        raise ControlRefused("world_invalid")
    return {
        "action": action,
        "seed": "" if keep_seed else seed,
        "keep_seed": keep_seed,
        "level_type": level_type,
        "structures": form.get("structures", "true") == "true",
        "role": role,
    }


def made_backup(entry: Request, backups: list[Backup]) -> Backup | None:
    """The backup a backup request made, once the host says it is done: the one its entry names
    (the host's backup), else the newest manual one made at or after the request; None while not done or
    none is there."""
    if entry.action != "backup" or entry.state != "done":
        return None
    if entry.backup:
        return next((backup for backup in backups if backup.name == entry.backup), None)
    if not entry.created:
        return None
    return next((b for b in backups if b.time >= entry.created and b.reason == "manual"), None)
