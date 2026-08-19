"""SQLite append-only persistence for typed Fiducia domain records."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable

from fiducia.domain import Approval, ExtractedRecord, ImmutableRecordError, ReportSnapshot, SourceDocument
from fiducia.domain.common import RecordMetadata, canonical_json, to_primitive

from .migrations import CURRENT_SCHEMA_VERSION, MIGRATIONS


class MigrationError(RuntimeError):
    """The database schema cannot be migrated safely."""


class IntegrityError(RuntimeError):
    """Persisted payload or revision lineage failed verification."""


def connect_database(path: str | Path) -> sqlite3.Connection:
    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = DELETE")
    return connection


def migrate(connection: sqlite3.Connection, target_version: int = CURRENT_SCHEMA_VERSION) -> int:
    if target_version < 0 or target_version > CURRENT_SCHEMA_VERSION:
        raise MigrationError(f"Unsupported target schema version {target_version}.")
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            applied_at_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
        )
        """
    )
    connection.commit()
    applied_rows = {
        int(row[0]): str(row[1])
        for row in connection.execute("SELECT version, name FROM schema_migrations")
    }
    applied = set(applied_rows)
    unknown = [item for item in applied if item > CURRENT_SCHEMA_VERSION]
    if unknown:
        raise MigrationError(f"Database contains unknown future migrations: {unknown}.")
    known = {item.version: item for item in MIGRATIONS}
    renamed = [
        version
        for version, name in applied_rows.items()
        if version in known and known[version].name != name
    ]
    if renamed:
        raise MigrationError(f"Database migration names do not match the versioned schema: {renamed}.")
    if applied:
        missing = sorted(set(range(1, max(applied) + 1)) - applied)
        if missing:
            raise MigrationError(f"Database migration history is not contiguous; missing: {missing}.")
        if max(applied) > target_version:
            raise MigrationError(
                f"Database schema version {max(applied)} cannot be downgraded to {target_version}."
            )
    for migration in MIGRATIONS:
        if migration.version > target_version or migration.version in applied:
            continue
        escaped_name = migration.name.replace("'", "''")
        script = (
            "BEGIN IMMEDIATE;\n"
            + migration.sql
            + f"\nINSERT INTO schema_migrations(version, name) VALUES ({migration.version}, '{escaped_name}');\n"
            + "COMMIT;"
        )
        try:
            connection.executescript(script)
        except sqlite3.DatabaseError as exc:
            if connection.in_transaction:
                connection.rollback()
            raise MigrationError(f"Migration {migration.version} ({migration.name}) failed: {exc}") from exc
    current = connection.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations").fetchone()[0]
    return int(current)


class DomainStore:
    def __init__(self, path: str | Path, *, target_version: int = CURRENT_SCHEMA_VERSION):
        self.path = Path(path)
        self.connection = connect_database(self.path)
        migrate(self.connection, target_version)

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "DomainStore":
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self.close()

    @property
    def schema_version(self) -> int:
        row = self.connection.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations").fetchone()
        return int(row[0])

    def append(self, record: Any) -> str:
        with self.connection:
            return self._append(record)

    def append_many(self, records: Iterable[Any]) -> tuple[str, ...]:
        revision_ids: list[str] = []
        with self.connection:
            for record in records:
                revision_ids.append(self._append(record))
        return tuple(revision_ids)

    def _append(self, record: Any) -> str:
        meta = getattr(record, "meta", None)
        if not isinstance(meta, RecordMetadata):
            raise TypeError(f"{type(record).__name__} is not a revisioned domain record.")
        record_type = type(record).__name__
        revision_id = str(meta.revision_id)
        payload_json = canonical_json(record)
        payload_sha = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
        existing = self.connection.execute(
            "SELECT payload_sha256 FROM records WHERE revision_id = ?", (revision_id,)
        ).fetchone()
        if existing:
            if existing[0] != payload_sha:
                raise ImmutableRecordError(f"Revision {revision_id} already exists with a different payload.")
            return revision_id
        if meta.revision > 1:
            predecessor = self.connection.execute(
                "SELECT record_type, logical_id, revision FROM records WHERE revision_id = ?",
                (str(meta.supersedes_revision_id),),
            ).fetchone()
            if not predecessor:
                raise ImmutableRecordError("Replacement predecessor is missing from the append-only store.")
            if (
                predecessor["record_type"] != record_type
                or predecessor["logical_id"] != meta.logical_id
                or predecessor["revision"] != meta.revision - 1
            ):
                raise ImmutableRecordError("Replacement lineage must target the immediately preceding logical revision.")
        try:
            self.connection.execute(
                """
                INSERT INTO records(
                    revision_id, logical_id, record_type, revision, schema_version,
                    created_at_utc, supersedes_revision_id, approval_status,
                    payload_json, payload_sha256
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    revision_id,
                    meta.logical_id,
                    record_type,
                    meta.revision,
                    meta.schema_version,
                    meta.created_at.isoformat(),
                    None if meta.supersedes_revision_id is None else str(meta.supersedes_revision_id),
                    meta.approval_status.value,
                    payload_json,
                    payload_sha,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise ImmutableRecordError(
                f"Cannot append {record_type} {meta.logical_id} revision {meta.revision}: {exc}"
            ) from exc
        if isinstance(record, SourceDocument):
            self.connection.execute(
                """
                INSERT INTO source_documents(
                    record_revision_id, content_sha256, original_filename, mime_type, page_count,
                    importer_id, importer_version, parser_id, parser_version, storage_reference,
                    correction_of_revision_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    revision_id,
                    record.content_sha256,
                    record.original_filename,
                    record.mime_type,
                    record.page_count,
                    record.importer_id,
                    record.importer_version,
                    record.parser_id,
                    record.parser_version,
                    record.storage_reference,
                    record.correction_of_revision_id,
                ),
            )
        elif isinstance(record, ExtractedRecord):
            self.connection.execute(
                """
                INSERT INTO extracted_records(
                    record_revision_id, source_revision_id, raw_record_pointer, raw_fields_json,
                    normalized_candidates_json, parser_confidence, warnings_json,
                    correction_of_revision_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    revision_id,
                    record.source_document_id,
                    record.raw_record_pointer,
                    record.raw_fields_json,
                    record.normalized_candidates_json,
                    record.parser_confidence,
                    json.dumps(record.warnings, separators=(",", ":")),
                    record.correction_of_revision_id,
                ),
            )
        elif isinstance(record, Approval):
            self.connection.execute(
                """
                INSERT INTO approvals(
                    record_revision_id, target_revision_id, actor_id, action, decided_on,
                    rationale, authority_reference
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    revision_id,
                    record.target_revision_id,
                    record.actor_id,
                    record.action,
                    record.decided_on.isoformat(),
                    record.rationale,
                    record.authority_reference,
                ),
            )
        elif isinstance(record, ReportSnapshot):
            self.connection.execute(
                """
                INSERT INTO report_snapshots(record_revision_id, semantic_snapshot_sha256, release_status)
                VALUES (?, ?, ?)
                """,
                (revision_id, record.semantic_snapshot_sha256, record.release_status),
            )
        return revision_id

    def latest_payload(self, record_type: str, logical_id: str) -> dict[str, Any] | None:
        row = self.connection.execute(
            """
            SELECT payload_json FROM records
            WHERE record_type = ? AND logical_id = ?
            ORDER BY revision DESC LIMIT 1
            """,
            (record_type, logical_id),
        ).fetchone()
        return None if row is None else json.loads(row[0])

    def count(self, record_type: str | None = None) -> int:
        if record_type is None:
            return int(self.connection.execute("SELECT COUNT(*) FROM records").fetchone()[0])
        return int(
            self.connection.execute("SELECT COUNT(*) FROM records WHERE record_type = ?", (record_type,)).fetchone()[0]
        )

    def verify_integrity(self) -> None:
        rows = self.connection.execute(
            "SELECT revision_id, logical_id, record_type, revision, supersedes_revision_id, payload_json, payload_sha256 FROM records"
        ).fetchall()
        by_id = {row["revision_id"]: row for row in rows}
        for row in rows:
            actual = hashlib.sha256(row["payload_json"].encode("utf-8")).hexdigest()
            if actual != row["payload_sha256"]:
                raise IntegrityError(f"Payload hash mismatch for revision {row['revision_id']}.")
            if row["revision"] == 1:
                if row["supersedes_revision_id"] is not None:
                    raise IntegrityError(f"First revision {row['revision_id']} has a predecessor.")
                continue
            predecessor = by_id.get(row["supersedes_revision_id"])
            if predecessor is None:
                raise IntegrityError(f"Missing predecessor for revision {row['revision_id']}.")
            if (
                predecessor["logical_id"] != row["logical_id"]
                or predecessor["record_type"] != row["record_type"]
                or predecessor["revision"] != row["revision"] - 1
            ):
                raise IntegrityError(f"Invalid predecessor chain for revision {row['revision_id']}.")

    def record_types(self) -> dict[str, int]:
        return {
            row[0]: int(row[1])
            for row in self.connection.execute(
                "SELECT record_type, COUNT(*) FROM records GROUP BY record_type ORDER BY record_type"
            )
        }
