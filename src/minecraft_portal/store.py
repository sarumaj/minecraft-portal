"""The portal's own database (PORTAL_DB, SQLite of the standard library): the roles granted in
the portal and its own accounts (LOCAL_ACCOUNTS: each account, its passkeys' public keys and
counters, its invite's hash). Opened by the view mode alone, its one writer: no other container mounts it. Each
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
import dataclasses
import hashlib
import json
import os
import re
import secrets
import sqlite3
import threading
import unicodedata
from collections.abc import Callable, Generator
from pathlib import Path
from typing import Any, cast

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
    """
    CREATE TABLE accounts (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        created_by TEXT NOT NULL,
        created_at REAL NOT NULL,
        disabled INTEGER NOT NULL DEFAULT 0,
        handle TEXT NOT NULL UNIQUE,
        generation INTEGER NOT NULL DEFAULT 0,
        last_sign_in REAL
    );
    CREATE TABLE credentials (
        id TEXT PRIMARY KEY,
        account TEXT NOT NULL REFERENCES accounts (id) ON DELETE CASCADE,
        key TEXT NOT NULL,
        sign_count INTEGER NOT NULL,
        created_at REAL NOT NULL,
        last_used REAL
    );
    CREATE TABLE challenges (
        value TEXT PRIMARY KEY,
        until REAL NOT NULL
    );
    CREATE TABLE invites (
        account TEXT PRIMARY KEY REFERENCES accounts (id) ON DELETE CASCADE,
        hash TEXT NOT NULL UNIQUE,
        created_by TEXT NOT NULL,
        created_at REAL NOT NULL,
        expires_at REAL NOT NULL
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


# Every local account's id begins so: local.<a slug of its first name>-<32 hex> (no name the
# identity provider gives may take it while local accounts are on).
LOCAL_PREFIX = "local."
ACCOUNT_ID = re.compile(r"^local\.[a-z0-9](?:[a-z0-9-]{0,22}[a-z0-9])?-[0-9a-f]{32}$")
# The name shown at most, accounts at most, an invite's days.
NAME_MAX = 64
ACCOUNTS_MAX = 200
INVITE_DAYS = 7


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


class Store:  # pylint: disable=too-many-public-methods  # a method per change of its tables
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
        """The grants the snapshot holds, as the transaction sees them: a local account's under
        "<id>:<generation>" (a revocation, a new passkey, a disabling count the generation up, so
        its older sessions match no grant in any container), none of a disabled or removed one."""
        rows = db.execute(
            "SELECT CASE WHEN a.id IS NULL THEN g.subject ELSE g.subject || ':' || a.generation END,"
            " g.role, g.server, g.instance FROM grants g LEFT JOIN accounts a ON a.id = g.subject"
            " WHERE (a.id IS NULL AND g.subject NOT LIKE ?) OR a.disabled = 0",
            (LOCAL_PREFIX + "%",),
        ).fetchall()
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

    # The local accounts.

    ACCOUNT_COLUMNS = (
        "SELECT a.id, a.name, a.created_by, a.created_at, a.disabled, a.handle, a.generation,"
        " a.last_sign_in, (SELECT count(*) FROM credentials c WHERE c.account = a.id),"
        " coalesce((SELECT i.expires_at FROM invites i WHERE i.account = a.id), 0) FROM accounts a"
    )

    def accounts(self) -> list[Account]:
        """Every account with its passkeys' count and its invite's expiry (0: none), by name."""
        with self.connection() as db:
            rows = db.execute(self.ACCOUNT_COLUMNS + " ORDER BY a.name COLLATE NOCASE, a.id").fetchall()
        return [account_of(row) for row in rows]

    def account(self, account_id: str) -> Account | None:
        """One account, None when there is none."""
        with self.connection() as db:
            return self.account_in(db, account_id)

    def account_in(self, db: sqlite3.Connection, account_id: str) -> Account | None:
        """One account as a connection (a transaction) sees it."""
        row = db.execute(self.ACCOUNT_COLUMNS + " WHERE a.id = ?", (account_id,)).fetchone()
        return None if row is None else account_of(row)

    def consume(self, challenge: str, until: float, now: float) -> bool:
        """A ceremony's challenge taken (kept until it expires, in the database: a restart forgets
        none); False when it was taken before."""
        with self.lock, self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                db.execute("DELETE FROM challenges WHERE until <= ?", (now,))
                db.execute("INSERT INTO challenges VALUES (?, ?)", (challenge, until))
            except sqlite3.IntegrityError:
                db.execute("ROLLBACK")
                return False
            except BaseException:
                db.execute("ROLLBACK")
                raise
            db.execute("COMMIT")
            return True

    def create_account(self, name: str, by: str, now: float, players: list[tuple[str, str]]) -> tuple[str, str]:
        """A new account (no passkey yet), its first invite and the player's role on each of players
        (servers' ids and instances), in one transaction; its id and the invite's token.
        StoreRefused("account_name"), ("accounts_full")."""
        shown = clean_name(name)

        def work(db: sqlite3.Connection) -> tuple[str, str]:
            if int(db.execute("SELECT count(*) FROM accounts").fetchone()[0]) >= ACCOUNTS_MAX:
                raise StoreRefused("accounts_full")
            account_id = new_id(shown, {str(row[0]) for row in db.execute("SELECT id FROM accounts")})
            db.execute(
                "INSERT INTO accounts (id, name, created_by, created_at, handle) VALUES (?, ?, ?, ?, ?)",
                (account_id, shown, by, now, secrets.token_urlsafe(16)),
            )
            token = self.new_invite(db, account_id, by, now)
            for server, instance in players:
                found = Grant(account_id, "player", server, instance)
                if valid_grant(found):
                    db.execute("INSERT OR IGNORE INTO grants VALUES (?, ?, ?, ?, ?, ?)", (*astuple(found), by, now))
            return account_id, token

        return cast(tuple[str, str], self.change(work))

    @staticmethod
    def new_invite(db: sqlite3.Connection, account_id: str, by: str, now: float) -> str:
        """The account's invite (in place of the one before); its token (only its hash is kept)."""
        token = secrets.token_urlsafe(32)
        db.execute(
            "INSERT OR REPLACE INTO invites VALUES (?, ?, ?, ?, ?)",
            (account_id, token_hash(token), by, now, now + INVITE_DAYS * 86400),
        )
        return token

    def one(self, account_id: str, work: Callable[[sqlite3.Connection], Any]) -> Any:
        """work on one account in a transaction; StoreRefused("account_unknown") when it is not there."""

        def checked(db: sqlite3.Connection) -> Any:
            if db.execute("SELECT 1 FROM accounts WHERE id = ?", (account_id,)).fetchone() is None:
                raise StoreRefused("account_unknown")
            return work(db)

        return self.change(checked)

    def reinvite(self, account_id: str, by: str, now: float) -> str:
        """A new invite for the account (the one before no longer holds); its token."""
        return cast(str, self.one(account_id, lambda db: self.new_invite(db, account_id, by, now)))

    def revoke_invite(self, account_id: str) -> None:
        """The account's invite no longer holds."""
        self.one(account_id, lambda db: db.execute("DELETE FROM invites WHERE account = ?", (account_id,)))

    def rename(self, account_id: str, name: str) -> None:
        """The account's name to show (its id stays)."""
        shown = clean_name(name)
        self.one(account_id, lambda db: db.execute("UPDATE accounts SET name = ? WHERE id = ?", (shown, account_id)))

    def set_disabled(self, account_id: str, disabled: bool) -> None:
        """The account disabled (its sessions end, its invite goes, its grants leave the snapshot) or
        enabled (with no invite: a new one is made on purpose)."""

        def work(db: sqlite3.Connection) -> None:
            if disabled:
                db.execute("DELETE FROM invites WHERE account = ?", (account_id,))
            db.execute(
                "UPDATE accounts SET generation = generation + (CASE WHEN ? AND disabled = 0 THEN 1 ELSE 0 END),"
                " disabled = ? WHERE id = ?",
                (disabled, int(disabled), account_id),
            )

        self.one(account_id, work)

    def revoke_credentials(self, account_id: str) -> None:
        """The account's passkeys and invite removed and its sessions ended (a new invite, made on
        purpose, lets it register again)."""

        def work(db: sqlite3.Connection) -> None:
            db.execute("DELETE FROM credentials WHERE account = ?", (account_id,))
            db.execute("DELETE FROM invites WHERE account = ?", (account_id,))
            db.execute("UPDATE accounts SET generation = generation + 1 WHERE id = ?", (account_id,))

        self.one(account_id, work)

    def remove(self, account_id: str) -> None:
        """The account removed for good with its passkeys, invite and grants (its id is never given
        again: a random part)."""

        def work(db: sqlite3.Connection) -> None:
            db.execute("DELETE FROM grants WHERE subject = ?", (account_id,))
            db.execute("DELETE FROM accounts WHERE id = ?", (account_id,))

        self.one(account_id, work)

    def invite_of(self, token: str, now: float) -> Account | None:
        """The account an invite token is for while it holds (not expired, the account not
        disabled), else None."""
        with self.connection() as db:
            row = db.execute(
                "SELECT account FROM invites WHERE hash = ? AND expires_at > ?", (token_hash(token), now)
            ).fetchone()
        found = None if row is None else self.account(str(row[0]))
        return None if found is None or found.disabled else found

    def register(  # pylint: disable=too-many-arguments  # a registration's parts
        self, invite_hash: str, *, credential_id: str, key: dict[str, Any], sign_count: int, now: float
    ) -> Account:
        """A passkey registered through an invite (read again in the transaction: still there, not
        expired, the account not disabled), in place of the account's passkeys, the invite used up
        and the account's sessions ended; the account. StoreRefused("invite_invalid") when the invite
        no longer holds, ("passkey_taken") for a credential id another passkey has."""

        def work(db: sqlite3.Connection) -> Account:
            row = db.execute(
                "SELECT i.account FROM invites i JOIN accounts a ON a.id = i.account"
                " WHERE i.hash = ? AND i.expires_at > ? AND a.disabled = 0",
                (invite_hash, now),
            ).fetchone()
            if row is None:
                raise StoreRefused("invite_invalid")
            account_id = str(row[0])
            db.execute("DELETE FROM credentials WHERE account = ?", (account_id,))
            try:
                db.execute(
                    "INSERT INTO credentials VALUES (?, ?, ?, ?, ?, NULL)",
                    (credential_id, account_id, json.dumps(key, sort_keys=True), sign_count, now),
                )
            except sqlite3.IntegrityError as error:
                raise StoreRefused("passkey_taken") from error
            db.execute("DELETE FROM invites WHERE account = ?", (account_id,))
            db.execute(
                "UPDATE accounts SET generation = generation + 1, last_sign_in = ? WHERE id = ?", (now, account_id)
            )
            # The account as this transaction leaves it: a revocation after it counts its generation up.
            return cast(Account, self.account_in(db, account_id))

        return cast(Account, self.change(work))

    def credential_of(self, credential_id: str) -> tuple[Account, dict[str, Any], int] | None:
        """The account of a credential id, the credential's key and counter; None when nobody has it."""
        with self.connection() as db:
            row = db.execute(
                "SELECT account, key, sign_count FROM credentials WHERE id = ?", (credential_id,)
            ).fetchone()
        if row is None:
            return None
        found = self.account(str(row[0]))
        return None if found is None else (found, cast(dict[str, Any], json.loads(row[1])), int(row[2]))

    def signed_in(  # pylint: disable=too-many-arguments  # a sign-in's parts
        self, account_id: str, credential_id: str, count: int, now: float, *, generation: int, key: dict[str, Any]
    ) -> Account:
        """A sign-in recorded in a transaction: the credential's counter (StoreRefused("passkey_clone")
        when another sign-in took one as high meanwhile), its last use and the account's last
        sign-in; the account as the transaction leaves it. StoreRefused("passkey_unknown") when the
        account or credential is gone, the account disabled, or its generation or the credential's
        key are not the ones the assertion was checked against (a revocation meanwhile)."""

        def work(db: sqlite3.Connection) -> Account:
            row = db.execute(
                "SELECT c.sign_count FROM credentials c JOIN accounts a ON a.id = c.account"
                " WHERE c.id = ? AND a.id = ? AND a.disabled = 0 AND a.generation = ? AND c.key = ?",
                (credential_id, account_id, generation, json.dumps(key, sort_keys=True)),
            ).fetchone()
            if row is None:
                raise StoreRefused("passkey_unknown")
            if (count or row[0]) and count <= int(row[0]):
                raise StoreRefused("passkey_clone")
            db.execute("UPDATE credentials SET sign_count = ?, last_used = ? WHERE id = ?", (count, now, credential_id))
            db.execute("UPDATE accounts SET last_sign_in = ? WHERE id = ?", (now, account_id))
            return cast(Account, self.account_in(db, account_id))

        return cast(Account, self.change(work))


@dataclasses.dataclass(frozen=True)
class Account:  # pylint: disable=too-many-instance-attributes  # a row's fields
    """A local account as the pages and the sign-in read it."""

    id: str
    name: str
    created_by: str
    created_at: float
    disabled: bool
    handle: str
    generation: int
    last_sign_in: float
    passkeys: int = 0
    invite_expires: float = 0.0


def account_of(row: Any) -> Account:
    """An accounts row (with its passkeys' count and invite's expiry) as an Account."""
    return Account(
        str(row[0]),
        str(row[1]),
        str(row[2]),
        float(row[3]),
        bool(row[4]),
        str(row[5]),
        int(row[6]),
        float(row[7] or 0.0),
        int(row[8]),
        float(row[9] or 0.0),
    )


def astuple(grant: Grant) -> tuple[str, str, str, str]:
    """A grant's columns."""
    return grant.person, grant.role, grant.server, grant.instance


def token_hash(token: str) -> str:
    """An invite token's SHA-256 as the database keeps it (the token is random, 256 bits: no salt)."""
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def clean_name(text: str) -> str:
    """A name to show: its whitespace collapsed, 1 to NAME_MAX characters, no control or format
    character; StoreRefused("account_name") otherwise."""
    name = " ".join(text.split())
    if not 0 < len(name) <= NAME_MAX or any(unicodedata.category(char).startswith("C") for char in name):
        raise StoreRefused("account_name")
    return name


def new_id(name: str, taken: set[str]) -> str:
    """A new account's id: LOCAL_PREFIX, the name's ASCII letters and digits (lower case, "-"
    between words; "friend" without any), and 128 random bits (32 hex digits: an id of a removed
    account never comes again); one not taken."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    slug = "-".join(re.findall(r"[a-z0-9]+", ascii_name))[:24].strip("-") or "friend"
    while True:
        found = f"{LOCAL_PREFIX}{slug}-{secrets.token_hex(16)}"
        if found not in taken:
            return found
