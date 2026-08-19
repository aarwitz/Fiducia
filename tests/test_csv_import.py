from datetime import datetime, timezone
from decimal import Decimal
import tempfile
import unittest
from pathlib import Path

from fiducia.ingestion import (
    CashReconciliationError,
    CsvMappingProfile,
    DuplicateRecordError,
    import_mapped_csv,
)
from fiducia.persistence import DomainStore


CREATED = datetime(2025, 1, 1, tzinfo=timezone.utc)
REPOSITORY = Path(__file__).resolve().parents[1]
FIXTURE = REPOSITORY / "SampleMatters" / "ImportFixtures" / "GenericCashCsv" / "generic_cash_transactions.csv"
MAPPING = CsvMappingProfile(
    profile_id="synthetic-generic-cash-v1",
    version="1.0.0",
    date_column="date",
    description_column="description",
    amount_column="amount",
    external_id_column="record_id",
    debit_credit_column="direction",
)


class GenericCsvImportTests(unittest.TestCase):
    def test_import_preserves_raw_rows_and_reconciles_exact_cash(self):
        with tempfile.TemporaryDirectory() as temp_name:
            with DomainStore(Path(temp_name) / "import.sqlite") as store:
                result = import_mapped_csv(
                    FIXTURE,
                    matter_id="generic-csv-synthetic-001",
                    account_id="synthetic-cash-account-001",
                    mapping=MAPPING,
                    opening_cash="50000.00",
                    expected_closing_cash="48500.00",
                    created_at=CREATED,
                    store=store,
                )
                self.assertEqual(result.imported_cash_delta, Decimal("-1500.00"))
                self.assertEqual(result.reconciled_cash, Decimal("48500.00"))
                self.assertEqual(store.count("SourceDocument"), 1)
                self.assertEqual(store.count("ExtractedRecord"), 5)
                self.assertTrue(all("UNCLASSIFIED_REVIEW_REQUIRED" in row.record.normalized_candidates_json for row in result.rows))

    def test_replay_produces_identical_row_ids(self):
        first = import_mapped_csv(
            FIXTURE,
            matter_id="generic-csv-synthetic-001",
            account_id="synthetic-cash-account-001",
            mapping=MAPPING,
            opening_cash="50000.00",
            expected_closing_cash="48500.00",
            created_at=CREATED,
        )
        second = import_mapped_csv(
            FIXTURE,
            matter_id="generic-csv-synthetic-001",
            account_id="synthetic-cash-account-001",
            mapping=MAPPING,
            opening_cash="50000.00",
            expected_closing_cash="48500.00",
            created_at=CREATED,
        )
        self.assertEqual(
            [row.record.meta.revision_id for row in first.rows],
            [row.record.meta.revision_id for row in second.rows],
        )

    def test_duplicate_external_id_is_rejected_deterministically(self):
        with tempfile.TemporaryDirectory() as temp_name:
            path = Path(temp_name) / "duplicate.csv"
            path.write_text(
                "record_id,date,description,amount,direction\n"
                "same,2025-01-01,Synthetic one,1.00,credit\n"
                "same,2025-01-02,Synthetic two,1.00,credit\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(DuplicateRecordError, "deterministic duplicate"):
                import_mapped_csv(
                    path,
                    matter_id="synthetic-matter",
                    account_id="synthetic-account",
                    mapping=MAPPING,
                    opening_cash="0.00",
                    expected_closing_cash="2.00",
                    created_at=CREATED,
                )

    def test_cash_mismatch_fails_without_residual_plug(self):
        with self.assertRaisesRegex(CashReconciliationError, "residual plugs are prohibited"):
            import_mapped_csv(
                FIXTURE,
                matter_id="generic-csv-synthetic-001",
                account_id="synthetic-cash-account-001",
                mapping=MAPPING,
                opening_cash="50000.00",
                expected_closing_cash="48500.01",
                created_at=CREATED,
            )


if __name__ == "__main__":
    unittest.main()
