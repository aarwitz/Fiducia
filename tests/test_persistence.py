from datetime import datetime, timezone
import sqlite3
import tempfile
import unittest
from pathlib import Path

from fiducia.domain import ApprovalStatus, ImmutableRecordError, SourceDocument, make_metadata, replacement
from fiducia.persistence import CURRENT_SCHEMA_VERSION, DomainStore, MigrationError, connect_database, migrate


CREATED = datetime(2025, 1, 1, tzinfo=timezone.utc)


def source_record(content_hash: str = "a" * 64) -> SourceDocument:
    return SourceDocument(
        meta=make_metadata(
            "SourceDocument",
            "source-test",
            {"hash": content_hash},
            created_at=CREATED,
            approval_status=ApprovalStatus.APPROVED,
        ),
        original_filename="synthetic.json",
        content_sha256=content_hash,
        mime_type="application/json",
        page_count=None,
        institution=None,
        document_type="synthetic",
        statement_from=None,
        statement_through=None,
        custody_account_claim=None,
        importer_id="test-importer",
        importer_version="1.0",
        parser_id="test-parser",
        parser_version="1.0",
        storage_reference="synthetic.json",
    )


class MigrationAndPersistenceTests(unittest.TestCase):
    def test_fresh_database_migrates_and_upgrade_is_idempotent(self):
        connection = sqlite3.connect(":memory:")
        self.assertEqual(migrate(connection, 1), 1)
        self.assertEqual(migrate(connection, CURRENT_SCHEMA_VERSION), CURRENT_SCHEMA_VERSION)
        self.assertEqual(migrate(connection, CURRENT_SCHEMA_VERSION), CURRENT_SCHEMA_VERSION)
        versions = connection.execute("SELECT version FROM schema_migrations ORDER BY version").fetchall()
        self.assertEqual(versions, [(1,), (2,)])
        connection.close()

    def test_database_prevents_update_and_delete_and_accepts_replacement(self):
        with tempfile.TemporaryDirectory() as temp_name:
            path = Path(temp_name) / "store.sqlite"
            original = source_record()
            with DomainStore(path) as store:
                store.append(original)
                with self.assertRaisesRegex(sqlite3.DatabaseError, "cannot be updated"):
                    store.connection.execute(
                        "UPDATE records SET approval_status='REJECTED' WHERE revision_id=?",
                        (str(original.meta.revision_id),),
                    )
                with self.assertRaisesRegex(sqlite3.DatabaseError, "cannot be deleted"):
                    store.connection.execute(
                        "DELETE FROM records WHERE revision_id=?", (str(original.meta.revision_id),)
                    )
                corrected = replacement(original, content_sha256="b" * 64, created_at=CREATED)
                store.append(corrected)
                store.verify_integrity()
                self.assertEqual(store.count("SourceDocument"), 2)
                latest = store.latest_payload("SourceDocument", "source-test")
                self.assertEqual(latest["meta"]["revision"], 2)

    def test_replacement_without_predecessor_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_name:
            original = source_record()
            corrected = replacement(original, content_sha256="b" * 64, created_at=CREATED)
            with DomainStore(Path(temp_name) / "store.sqlite") as store:
                with self.assertRaisesRegex(ImmutableRecordError, "predecessor"):
                    store.append(corrected)

    def test_broken_or_renamed_migration_history_is_rejected(self):
        for version, name, expected in (
            (2, "approval_snapshot_and_immutability", "not contiguous"),
            (1, "renamed_migration", "names do not match"),
        ):
            with self.subTest(version=version, name=name):
                connection = sqlite3.connect(":memory:")
                connection.execute(
                    "CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE)"
                )
                connection.execute(
                    "INSERT INTO schema_migrations(version, name) VALUES (?, ?)",
                    (version, name),
                )
                connection.commit()
                with self.assertRaisesRegex(MigrationError, expected):
                    migrate(connection)
                connection.close()


if __name__ == "__main__":
    unittest.main()
