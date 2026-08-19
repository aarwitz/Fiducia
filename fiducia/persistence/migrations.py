"""Explicit, ordered SQLite migrations for the durable domain store."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Migration:
    version: int
    name: str
    sql: str


MIGRATIONS = (
    Migration(
        1,
        "initial_append_ledger",
        """
        CREATE TABLE records (
            revision_id TEXT PRIMARY KEY,
            logical_id TEXT NOT NULL,
            record_type TEXT NOT NULL,
            revision INTEGER NOT NULL CHECK (revision >= 1),
            schema_version INTEGER NOT NULL CHECK (schema_version >= 1),
            created_at_utc TEXT NOT NULL,
            supersedes_revision_id TEXT REFERENCES records(revision_id),
            approval_status TEXT NOT NULL,
            payload_json TEXT NOT NULL CHECK (json_valid(payload_json)),
            payload_sha256 TEXT NOT NULL CHECK (length(payload_sha256) = 64),
            UNIQUE (record_type, logical_id, revision),
            CHECK (
                (revision = 1 AND supersedes_revision_id IS NULL)
                OR (revision > 1 AND supersedes_revision_id IS NOT NULL)
            )
        );

        CREATE INDEX records_current_lookup
            ON records(record_type, logical_id, revision DESC);
        CREATE INDEX records_supersession_lookup
            ON records(supersedes_revision_id);

        CREATE TABLE source_documents (
            record_revision_id TEXT PRIMARY KEY REFERENCES records(revision_id),
            content_sha256 TEXT NOT NULL CHECK (length(content_sha256) = 64),
            original_filename TEXT NOT NULL,
            mime_type TEXT NOT NULL,
            page_count INTEGER,
            importer_id TEXT NOT NULL,
            importer_version TEXT NOT NULL,
            parser_id TEXT NOT NULL,
            parser_version TEXT NOT NULL,
            storage_reference TEXT NOT NULL,
            correction_of_revision_id TEXT REFERENCES records(revision_id)
        );

        CREATE UNIQUE INDEX source_content_import_identity
            ON source_documents(content_sha256, importer_id, importer_version, parser_id, parser_version);

        CREATE TABLE extracted_records (
            record_revision_id TEXT PRIMARY KEY REFERENCES records(revision_id),
            source_revision_id TEXT NOT NULL REFERENCES records(revision_id),
            raw_record_pointer TEXT NOT NULL,
            raw_fields_json TEXT NOT NULL CHECK (json_valid(raw_fields_json)),
            normalized_candidates_json TEXT NOT NULL CHECK (json_valid(normalized_candidates_json)),
            parser_confidence TEXT NOT NULL,
            warnings_json TEXT NOT NULL CHECK (json_valid(warnings_json)),
            correction_of_revision_id TEXT REFERENCES records(revision_id),
            UNIQUE(source_revision_id, raw_record_pointer)
        );
        """,
    ),
    Migration(
        2,
        "approval_snapshot_and_immutability",
        """
        CREATE TABLE approvals (
            record_revision_id TEXT PRIMARY KEY REFERENCES records(revision_id),
            target_revision_id TEXT NOT NULL REFERENCES records(revision_id),
            actor_id TEXT NOT NULL,
            action TEXT NOT NULL CHECK (action IN ('APPROVED', 'REJECTED')),
            decided_on TEXT NOT NULL,
            rationale TEXT NOT NULL,
            authority_reference TEXT NOT NULL
        );

        CREATE TABLE report_snapshots (
            record_revision_id TEXT PRIMARY KEY REFERENCES records(revision_id),
            semantic_snapshot_sha256 TEXT NOT NULL CHECK (length(semantic_snapshot_sha256) = 64),
            release_status TEXT NOT NULL
        );

        CREATE TRIGGER records_no_update
        BEFORE UPDATE ON records
        BEGIN
            SELECT RAISE(ABORT, 'append-only records cannot be updated');
        END;
        CREATE TRIGGER records_no_delete
        BEFORE DELETE ON records
        BEGIN
            SELECT RAISE(ABORT, 'append-only records cannot be deleted');
        END;
        CREATE TRIGGER source_documents_no_update
        BEFORE UPDATE ON source_documents
        BEGIN
            SELECT RAISE(ABORT, 'immutable source metadata cannot be updated');
        END;
        CREATE TRIGGER source_documents_no_delete
        BEFORE DELETE ON source_documents
        BEGIN
            SELECT RAISE(ABORT, 'immutable source metadata cannot be deleted');
        END;
        CREATE TRIGGER extracted_records_no_update
        BEFORE UPDATE ON extracted_records
        BEGIN
            SELECT RAISE(ABORT, 'immutable extracted records cannot be updated');
        END;
        CREATE TRIGGER extracted_records_no_delete
        BEFORE DELETE ON extracted_records
        BEGIN
            SELECT RAISE(ABORT, 'immutable extracted records cannot be deleted');
        END;
        CREATE TRIGGER approvals_no_update
        BEFORE UPDATE ON approvals
        BEGIN
            SELECT RAISE(ABORT, 'append-only approvals cannot be updated');
        END;
        CREATE TRIGGER approvals_no_delete
        BEFORE DELETE ON approvals
        BEGIN
            SELECT RAISE(ABORT, 'append-only approvals cannot be deleted');
        END;
        CREATE TRIGGER report_snapshots_no_update
        BEFORE UPDATE ON report_snapshots
        BEGIN
            SELECT RAISE(ABORT, 'frozen snapshots cannot be updated');
        END;
        CREATE TRIGGER report_snapshots_no_delete
        BEFORE DELETE ON report_snapshots
        BEGIN
            SELECT RAISE(ABORT, 'frozen snapshots cannot be deleted');
        END;
        """,
    ),
)

CURRENT_SCHEMA_VERSION = MIGRATIONS[-1].version
