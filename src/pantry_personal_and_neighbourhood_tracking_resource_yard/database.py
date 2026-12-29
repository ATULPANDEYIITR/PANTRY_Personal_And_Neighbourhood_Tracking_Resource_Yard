"""SQLite database lifecycle, transactions, and versioned schema setup."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from .audit_integrity import event_digest


SCHEMA_VERSION = 2


class Database:
    def __init__(self, path: str):
        self.path = path
        if path != ":memory:":
            Path(path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def initialize(self) -> None:
        connection = self.connect()
        try:
            if self.path != ":memory:":
                connection.execute("PRAGMA journal_mode = WAL")
                connection.execute("PRAGMA synchronous = NORMAL")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise RuntimeError(
                    f"database schema {version} is newer than supported schema {SCHEMA_VERSION}"
                )
            if version < 1:
                migration = Path(__file__).with_name("migrations") / "001_initial_schema.sql"
                connection.executescript(migration.read_text(encoding="utf-8"))
                connection.execute("PRAGMA user_version = 1")
                version = 1
            if version < 2:
                self._migrate_audit_integrity(connection)
        finally:
            connection.close()

    @staticmethod
    def _migrate_audit_integrity(connection: sqlite3.Connection) -> None:
        """Backfill a stable per-household hash chain and enable append-only guards."""
        migration = Path(__file__).with_name("migrations") / "002_audit_integrity.sql"
        statements = [part.strip() for part in migration.read_text(encoding="utf-8").split(";") if part.strip()]
        connection.execute("BEGIN IMMEDIATE")
        try:
            for statement in statements:
                connection.execute(statement)

            rows = connection.execute(
                "SELECT * FROM audit_events ORDER BY household_id, created_at, id"
            ).fetchall()
            sequences: dict[str, int] = {}
            previous_hashes: dict[str, str] = {}
            for row in rows:
                event = dict(row)
                household_id = event["household_id"]
                sequence = sequences.get(household_id, 0) + 1
                previous_hash = previous_hashes.get(household_id, "")
                digest = event_digest(event, sequence, previous_hash)
                connection.execute(
                    """UPDATE audit_events
                       SET sequence = ?, previous_hash = ?, event_hash = ?
                       WHERE id = ?""",
                    (sequence, previous_hash, digest, event["id"]),
                )
                sequences[household_id] = sequence
                previous_hashes[household_id] = digest

            connection.execute(
                """CREATE UNIQUE INDEX IF NOT EXISTS idx_audit_household_sequence
                   ON audit_events(household_id, sequence)"""
            )
            connection.execute(
                """CREATE TRIGGER IF NOT EXISTS audit_events_no_update
                   BEFORE UPDATE ON audit_events
                   BEGIN
                       SELECT RAISE(ABORT, 'audit_events are append-only');
                   END"""
            )
            connection.execute(
                """CREATE TRIGGER IF NOT EXISTS audit_events_no_delete
                   BEFORE DELETE ON audit_events
                   BEGIN
                       SELECT RAISE(ABORT, 'audit_events are append-only');
                   END"""
            )
            connection.execute("PRAGMA user_version = 2")
            connection.commit()
        except Exception:
            connection.rollback()
            raise

    @contextmanager
    def transaction(self, *, immediate: bool = True) -> Iterator[sqlite3.Connection]:
        connection = self.connect()
        try:
            connection.execute("BEGIN IMMEDIATE" if immediate else "BEGIN")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def health(self) -> dict[str, str]:
        connection = self.connect()
        try:
            connection.execute("SELECT 1").fetchone()
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            return {"database": "ok", "schema_version": str(version)}
        finally:
            connection.close()
