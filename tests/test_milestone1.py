import hashlib
import json
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from fiducia.audit import verify_audit_manifest
from fiducia.trust_pipeline import TrustBuildError, build_trust_matter


REPOSITORY = Path(__file__).resolve().parents[1]
FIXTURE = REPOSITORY / "SampleMatters" / "FloridaTrustSynthetic"
EXPECTED_ACCOUNTING_SHA256 = "7b4213327bbc9a39f9a1844422819f774326b82f82b07e22ac61650dbf61307e"


def normalized_accounting_hash(report):
    def without_source(value):
        if isinstance(value, dict):
            return {key: without_source(item) for key, item in value.items() if key != "source"}
        if isinstance(value, list):
            return [without_source(item) for item in value]
        return value

    payload = without_source({"summary": report["summary"], "schedules": report["schedules"]})
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class MilestoneOneAcceptanceTests(unittest.TestCase):
    def test_full_summary_and_schedules_characterization_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp_name:
            result = build_trust_matter(FIXTURE, Path(temp_name) / "Output")
            self.assertEqual(normalized_accounting_hash(result["report"]), EXPECTED_ACCOUNTING_SHA256)

    def test_missing_gate0_fact_blocks_before_report_generation_with_actionable_code(self):
        with tempfile.TemporaryDirectory() as temp_name:
            matter = Path(temp_name) / "Matter"
            shutil.copytree(FIXTURE, matter, ignore=shutil.ignore_patterns("Output"))
            path = matter / "matter.json"
            document = json.loads(path.read_text(encoding="utf-8"))
            del document["matter"]["instrument"]["current_document_reference"]
            path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
            output = Path(temp_name) / "Output"
            with self.assertRaisesRegex(TrustBuildError, "GATE0_INSTRUMENT.*Current instrument"):
                build_trust_matter(matter, output)
            self.assertFalse((output / "florida-trust-accounting.json").exists())

    def test_durable_database_contains_every_required_domain_type(self):
        with tempfile.TemporaryDirectory() as temp_name:
            result = build_trust_matter(FIXTURE, Path(temp_name) / "Output")
            self.assertEqual(result["database"]["schema_version"], 2)
            required = {
                "Matter",
                "GoverningDirective",
                "SourceDocument",
                "ExtractedRecord",
                "EconomicEvent",
                "AssetLot",
                "CarryingValueEntry",
                "Valuation",
                "AllocationDecision",
                "ProjectionDecision",
                "Approval",
                "ReportSnapshot",
            }
            self.assertEqual(set(result["database"]["record_types"]), required)

    def test_deterministic_record_and_snapshot_ids_survive_replay(self):
        with tempfile.TemporaryDirectory() as first_name, tempfile.TemporaryDirectory() as second_name:
            first = build_trust_matter(FIXTURE, Path(first_name) / "Output")
            second = build_trust_matter(FIXTURE, Path(second_name) / "Output")
            self.assertEqual(first["snapshot_sha256"], second["snapshot_sha256"])
            ids = []
            for result in (first, second):
                connection = sqlite3.connect(result["database"]["path"])
                ids.append(connection.execute("SELECT revision_id FROM records ORDER BY revision_id").fetchall())
                connection.close()
            self.assertEqual(ids[0], ids[1])

    def test_every_manifest_and_semantic_hash_verifies_independently(self):
        with tempfile.TemporaryDirectory() as temp_name:
            output = Path(temp_name) / "Output"
            build_trust_matter(FIXTURE, output)
            verification = verify_audit_manifest(FIXTURE, output)
            self.assertTrue(verification.passed, [item for item in verification.checks if not item.passed])
            self.assertGreaterEqual(len(verification.checks), 15)


if __name__ == "__main__":
    unittest.main()
