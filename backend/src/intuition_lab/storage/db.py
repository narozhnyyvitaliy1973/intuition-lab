"""SQLite access for the research database (design section 5.1).

One writer connection, explicit `BEGIN IMMEDIATE` transactions, WAL with `synchronous=FULL`.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from importlib import resources
from pathlib import Path

SCHEMA_VERSION = 1
DB_KIND = "research"
MIN_SQLITE = (3, 37, 0)  # STRICT tables


class DatabaseError(Exception):
    pass


def _connect(path: Path | str) -> sqlite3.Connection:
    if sqlite3.sqlite_version_info < MIN_SQLITE:
        raise DatabaseError(f"SQLite >= 3.37 required, found {sqlite3.sqlite_version}")
    conn = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    if str(path) != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = FULL")
    return conn


def _schema_sql() -> str:
    return resources.files("intuition_lab.storage").joinpath("schema_001.sql").read_text("utf-8")


class Database:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self._in_tx = False

    @classmethod
    def open(cls, path: Path | str, *, create: bool = True) -> Database:
        """Open (and if needed create) a research database. Refuses other database kinds."""
        is_new = str(path) == ":memory:" or not Path(path).exists()
        if is_new and not create:
            raise DatabaseError("database does not exist")
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        db = cls(_connect(path))
        if is_new:
            db.migrate()
        db.check_kind()
        return db

    def migrate(self) -> None:
        """Create schema 001 and the meta rows in one script (atomic)."""
        meta = (
            f"INSERT INTO meta VALUES ('schema_version', '{SCHEMA_VERSION}');\n"
            f"INSERT INTO meta VALUES ('db_kind', '{DB_KIND}');\n"
        )
        try:
            self.conn.executescript("BEGIN IMMEDIATE;\n" + _schema_sql() + "\n" + meta + "COMMIT;")
        except sqlite3.Error:
            if self.conn.in_transaction:
                self.conn.execute("ROLLBACK")
            raise

    def check_kind(self) -> None:
        row = self.conn.execute("SELECT value FROM meta WHERE key = 'db_kind'").fetchone()
        if row is None or row["value"] != DB_KIND:
            raise DatabaseError("not a research database (meta.db_kind mismatch)")

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """`BEGIN IMMEDIATE ... COMMIT`; any exception (also BaseException) rolls back."""
        if self._in_tx:
            raise DatabaseError("nested transactions are not supported")
        self._in_tx = True
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            yield self.conn
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise
        else:
            self.conn.execute("COMMIT")
        finally:
            self._in_tx = False

    def close(self) -> None:
        self.conn.close()
