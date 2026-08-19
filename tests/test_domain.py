from dataclasses import FrozenInstanceError
from datetime import date, datetime, timezone
from decimal import Decimal
import unittest

from fiducia.domain import (
    ApprovalStatus,
    CarryingValueEntry,
    DomainValidationError,
    EconomicEvent,
    Posting,
    SourceDocument,
    money,
    make_metadata,
    replacement,
)
from fiducia.rules import RULE_PACK, RULE_PACK_SHA256, package_sha256


CREATED = datetime(2025, 1, 1, tzinfo=timezone.utc)


class DomainInvariantTests(unittest.TestCase):
    def test_money_rejects_binary_float_and_fractional_cent_rounding(self):
        with self.assertRaisesRegex(DomainValidationError, "Binary floating-point"):
            money(10.25)
        with self.assertRaisesRegex(DomainValidationError, "implicit rounding"):
            money(Decimal("10.251"))

    def test_unbalanced_event_is_rejected(self):
        with self.assertRaisesRegex(DomainValidationError, "unbalanced"):
            EconomicEvent(
                meta=make_metadata("EconomicEvent", "event-test", {"seed": 1}, created_at=CREATED),
                event_type="test",
                effective_date=date(2025, 1, 1),
                trade_date=None,
                settlement_date=None,
                record_date=None,
                posted_date=None,
                parties=(),
                account_ids=("account-test",),
                asset_ids=(),
                lot_ids=(),
                quantity=None,
                currency="USD",
                gross_amount=Decimal("10.00"),
                fees=Decimal("0.00"),
                net_amount=Decimal("10.00"),
                withholding=Decimal("0.00"),
                memo="Synthetic unbalanced test",
                source_record_ids=("source-test",),
                related_event_ids=(),
                postings=(Posting("posting-1", "asset:cash", "debit", Decimal("10.00")),),
            )

    def test_current_value_movement_cannot_enter_carrying_value(self):
        with self.assertRaisesRegex(DomainValidationError, "Market movement"):
            CarryingValueEntry(
                meta=make_metadata("CarryingValueEntry", "cv-test", {"seed": 1}, created_at=CREATED),
                asset_id="asset-test",
                lot_id="lot-test",
                effective_date=date(2025, 12, 31),
                amount_delta=Decimal("1.00"),
                reason="market_movement",
                economic_event_id=None,
                source_record_id="source-test",
            )

    def test_source_replacement_is_append_only_and_retains_correction_lineage(self):
        source = SourceDocument(
            meta=make_metadata(
                "SourceDocument",
                "source-test",
                {"hash": "a" * 64},
                created_at=CREATED,
                approval_status=ApprovalStatus.APPROVED,
            ),
            original_filename="synthetic.json",
            content_sha256="a" * 64,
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
        with self.assertRaises(FrozenInstanceError):
            source.original_filename = "changed.json"
        corrected = replacement(source, content_sha256="b" * 64, created_at=CREATED)
        self.assertEqual(corrected.meta.revision, 2)
        self.assertEqual(corrected.meta.supersedes_revision_id, source.meta.revision_id)
        self.assertEqual(corrected.correction_of_revision_id, str(source.meta.revision_id))
        self.assertEqual(corrected.meta.approval_status, ApprovalStatus.DRAFT)

    def test_source_storage_reference_rejects_local_and_parent_paths(self):
        base = dict(
            meta=make_metadata("SourceDocument", "source-path-test", {"hash": "a" * 64}, created_at=CREATED),
            original_filename="synthetic.json",
            content_sha256="a" * 64,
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
        )
        for reference in ("C:\\private\\source.json", "C:/private/source.json", "../source.json", "/source.json"):
            with self.subTest(reference=reference):
                with self.assertRaisesRegex(DomainValidationError, "storage references"):
                    SourceDocument(storage_reference=reference, **base)

    def test_rule_package_rejects_in_place_mutation(self):
        with self.assertRaises(TypeError):
            RULE_PACK["rule_pack_id"] = "mutated"

    def test_rule_package_hash_covers_decision_definitions(self):
        self.assertEqual(RULE_PACK_SHA256, package_sha256(RULE_PACK))
        self.assertIn("fl-738.401-public-entity-below-threshold", RULE_PACK["decision_rules"])
        with self.assertRaises(TypeError):
            RULE_PACK["decision_rules"]["fl-738.401-public-entity-below-threshold"]["operation"] = "changed"


if __name__ == "__main__":
    unittest.main()
