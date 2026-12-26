"""The portal's own database (PORTAL_DB, SQLite of the standard library): the roles granted in
the portal. Opened by the view mode alone, its one writer: no other container mounts it. Each
change is one transaction; the schema is versioned (PRAGMA user_version) and brought up to date at
the start, one step at a time.

After every change of the grants, and at the start, the writer renders them as Casbin's grouping
lines (policy.render: "g, <subject>, <role>, <domain>", nothing else) into the policy snapshot
(POLICY_FILE), made beside it and renamed into place, which every mode's policy loads read-only and
loads again when it changes. The snapshot never grants more than the database has committed:
before a change's commit it is written with the grants both before and after the change (a
revocation counts at once, a grant not yet), after the commit with the grants after it. A change
that fails rolls back whole and leaves the snapshot at most narrower (written again from the
database at once, and at every start): readers fail closed.
"""

from __future__ import annotations

import contextlib
import os
import re
import secrets
import sqlite3
import threading
from collections.abc import Callable, Generator
from pathlib import Path
from typing import Any

from .policy import GLOBAL_ROLES, SERVER_ROLES, Grant, render, valid_subject
from .security import USER

# The schema's steps, each from the version before (the index + 1 is the version it makes).
MIGRATIONS: tuple[str, ...] = (
    """
    CREATE TABLE grants (
        subject TEXT NOT NULL,
        role TEXT NOT NULL,
        server TEXT NOT NULL,
        instance TEXT NOT NULL,
        granted_by TEXT NOT NULL,
        granted_at REAL NOT NULL,
        PRIMARY KEY (subject, role, server, instance)
    );
    """,
)
SCHEMA = len(MIGRATIONS)
# Grants at most (the snapshot stays small: every mode reads it on every change).
GRANTS_MAX = 2000
SERVER_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
INSTANCE = re.compile(r"^[0-9a-f]{32}$")


# A granter's right checked again inside a change's transaction (None: none to check).
Authority = Callable[[sqlite3.Connection], bool] | None


class StoreRefused(Exception):
    """A change turned down; the message is a message key (ui.MESSAGES)."""


def valid_grant(grant: Grant) -> bool:
    """Whether a grant may be kept: a subject, a role of its scope (a global one player or viewer;
    on a server one of SERVER_ROLES, its id and instance)."""
    if not valid_subject(grant.person):
        return False
    if grant.server == "" and grant.instance == "":
        return grant.role in GLOBAL_ROLES
    return (
        grant.role in SERVER_ROLES
        and SERVER_ID.fullmatch(grant.server) is not None
        and INSTANCE.fullmatch(grant.instance) is not None
    )


def write_snapshot(path: Path, grants: list[Grant]) -> None:
    """The policy snapshot of the grants, made 0640 under a random hidden name beside it, then
    renamed into place: every reader sees the old snapshot or the new one, whole."""
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}")
    handle = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o640)
    try:
        with os.fdopen(handle, "wb") as new:
            new.write(render(grants).encode("utf-8"))
            os.fsync(new.fileno())
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


class Store:
    """The database of PORTAL_DB and the snapshot of POLICY_FILE (the view mode's)."""

    def __init__(self, path: Path, snapshot: Path) -> None:
        self.path = path
        self.snapshot = snapshot
        self.lock = threading.Lock()
        # The file made 0640 before SQLite opens it (SQLite keeps the mode of a file it finds).
        if not path.exists():
            os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o640))
        with self.lock, self.connection() as db:
            version = int(db.execute("PRAGMA user_version").fetchone()[0])
            if version > SCHEMA:
                raise sqlite3.DatabaseError(f"{path} is of a newer schema ({version}) than this release's ({SCHEMA})")
            for step in range(version, SCHEMA):
                db.executescript(f"BEGIN; {MIGRATIONS[step]} PRAGMA user_version = {step + 1}; COMMIT;")
        self.change(lambda _: None)

    @contextlib.contextmanager
    def connection(self) -> Generator[sqlite3.Connection]:
        """A connection of its own (one writer: WAL, a busy wait), closed after use."""
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            db.execute("PRAGMA journal_mode = WAL")
            db.execute("PRAGMA foreign_keys = ON")
            yield db
        finally:
            db.close()

    def grants(self) -> list[tuple[Grant, str, float]]:
        """Every grant with who granted it and when."""
        with self.connection() as db:
            rows = db.execute(
                "SELECT subject, role, server, instance, granted_by, granted_at FROM grants"
                " ORDER BY server, subject, role"
            ).fetchall()
        return [(Grant(row[0], row[1], row[2], row[3]), str(row[4]), float(row[5])) for row in rows]

    def snapshot_grants(self, db: sqlite3.Connection) -> list[Grant]:
        """The grants the snapshot holds, as the transaction sees them."""
        rows = db.execute("SELECT subject, role, server, instance FROM grants").fetchall()
        return [Grant(row[0], row[1], row[2], row[3]) for row in rows]

    def change(self, work: Callable[[sqlite3.Connection], Any]) -> Any:
        """work in one transaction (BEGIN IMMEDIATE), its answer; the snapshot narrowed to the
        grants before and after it before the commit, the grants after it once committed. Any
        error rolls it all back (and writes the snapshot of the database again)."""
        with self.lock, self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                before = self.snapshot_grants(db)
                answer = work(db)
                after = self.snapshot_grants(db)
                kept = set(after)
                write_snapshot(self.snapshot, [grant for grant in before if grant in kept])
                db.execute("COMMIT")
            except BaseException:
                db.execute("ROLLBACK")
                with contextlib.suppress(OSError, sqlite3.Error):
                    write_snapshot(self.snapshot, self.snapshot_grants(db))
                raise
            write_snapshot(self.snapshot, after)
            return answer

    @staticmethod
    def holds(db: sqlite3.Connection, found: Grant) -> bool:
        """Whether the database holds the grant (as the transaction sees it)."""
        row = db.execute(
            "SELECT 1 FROM grants WHERE subject = ? AND role = ? AND server = ? AND instance = ?",
            (found.person, found.role, found.server, found.instance),
        ).fetchone()
        return row is not None

    def grant(self, found: Grant, by: str, now: float, authority: Authority = None) -> None:
        """The grant kept; StoreRefused("role_held") when the subject holds it already,
        ("roles_full") beyond GRANTS_MAX, ("person_unknown") for one that may not be kept,
        ("role_refused") when authority (the granter's right, checked again inside the
        transaction) says no."""
        if not valid_grant(found) or not USER.fullmatch(by):
            raise StoreRefused("person_unknown")

        def work(db: sqlite3.Connection) -> None:
            if authority is not None and not authority(db):
                raise StoreRefused("role_refused")
            if int(db.execute("SELECT count(*) FROM grants").fetchone()[0]) >= GRANTS_MAX:
                raise StoreRefused("roles_full")
            try:
                db.execute(
                    "INSERT INTO grants VALUES (?, ?, ?, ?, ?, ?)",
                    (found.person, found.role, found.server, found.instance, by, now),
                )
            except sqlite3.IntegrityError as error:
                raise StoreRefused("role_held") from error

        self.change(work)

    def revoke(self, found: Grant, authority: Authority = None) -> None:
        """The grant removed; StoreRefused("role_unknown") when there is none, ("role_refused") when
        authority says no (as grant's)."""

        def work(db: sqlite3.Connection) -> None:
            if authority is not None and not authority(db):
                raise StoreRefused("role_refused")
            removed = db.execute(
                "DELETE FROM grants WHERE subject = ? AND role = ? AND server = ? AND instance = ?",
                (found.person, found.role, found.server, found.instance),
            ).rowcount
            if not removed:
                raise StoreRefused("role_unknown")

        self.change(work)
