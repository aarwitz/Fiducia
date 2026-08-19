import json
import shutil
import tempfile
import unittest
from pathlib import Path

from fiducia.rules import RULE_PACK_SHA256
from fiducia.trust_pipeline import RELEASE_STATUS, RULE_PACK, build_trust_matter


REPOSITORY = Path(__file__).resolve().parents[1]
FIXTURE = REPOSITORY / "SampleMatters" / "FloridaTrustSynthetic"


class FloridaTrustPipelineTests(unittest.TestCase):
    def build_fixture(self):
        temp = tempfile.TemporaryDirectory()
        output = Path(temp.name) / "Output"
        result = build_trust_matter(FIXTURE, output)
        self.addCleanup(temp.cleanup)
        return result, output

    def test_synthetic_trust_build_passes_all_computational_gates(self):
        result, output = self.build_fixture()
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["event_count"], 10)
        self.assertEqual(result["review_required_count"], 0)
        self.assertTrue(result["computationally_validated"])
        self.assertFalse(result["professional_review_ready"])
        self.assertFalse(result["legal_reliance_allowed"])
        self.assertTrue((output / "florida-trust-accounting.json").is_file())
        self.assertTrue((output / "audit-manifest.json").is_file())

    def test_summary_rolls_income_and_principal_independently(self):
        result, _ = self.build_fixture()
        summary = result["report"]["summary"]
        self.assertEqual(summary["starting_balance"]["principal"], "110000.00")
        self.assertEqual(summary["receipts_schedule_a"]["income"], "2050.00")
        self.assertEqual(summary["receipts_schedule_a"]["principal"], "10000.00")
        self.assertEqual(summary["disbursements_schedule_b"]["income"], "1000.00")
        self.assertEqual(summary["disbursements_schedule_b"]["principal"], "700.00")
        self.assertEqual(summary["distributions_schedule_c"]["income"], "1050.00")
        self.assertEqual(summary["distributions_schedule_c"]["principal"], "5000.00")
        self.assertEqual(summary["capital_schedule_d"]["principal"], "1950.00")
        self.assertEqual(summary["ending_balance"]["income"], "0.00")
        self.assertEqual(summary["ending_balance"]["principal"], "116250.00")

    def test_current_value_never_changes_carrying_value(self):
        result, _ = self.build_fixture()
        summary = result["report"]["summary"]
        self.assertEqual(summary["schedule_e_carrying_value"], "116250.00")
        self.assertEqual(summary["schedule_e_estimated_current_value"], "120675.00")
        self.assertEqual(summary["ending_balance"]["total"], "116250.00")

    def test_every_decision_has_rule_version_authority_and_source(self):
        result, output = self.build_fixture()
        decisions = json.loads((output / "allocation-decisions.json").read_text(encoding="utf-8"))["decisions"]
        events = json.loads((output / "canonical-ledger.json").read_text(encoding="utf-8"))["events"]
        self.assertTrue(all(row["status"] == "AUTO_PROPOSED" for row in decisions))
        self.assertTrue(all(row["rule_pack_id"] == RULE_PACK["rule_pack_id"] for row in decisions))
        self.assertTrue(all(row["rule_pack_sha256"] == RULE_PACK_SHA256 for row in decisions))
        self.assertTrue(all(row["rule_id"] in RULE_PACK["decision_rules"] for row in decisions))
        self.assertTrue(all(row["authorities"] for row in decisions))
        self.assertTrue(all(row["source"]["sha256"] for row in events))
        self.assertTrue(all(row["source"]["record_pointer"].startswith("/transactions/") for row in events))
        self.assertEqual(result["report"]["metadata"]["release_status"], RELEASE_STATUS)

    def test_snapshot_hash_is_deterministic(self):
        first, _ = self.build_fixture()
        second, _ = self.build_fixture()
        self.assertEqual(first["snapshot_sha256"], second["snapshot_sha256"])

    def test_unknown_transaction_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp_name:
            matter = Path(temp_name) / "Matter"
            shutil.copytree(FIXTURE, matter, ignore=shutil.ignore_patterns("Output"))
            transactions_path = matter / "transactions.json"
            transactions = json.loads(transactions_path.read_text(encoding="utf-8"))
            transactions["transactions"][0]["kind"] = "unsupported_receipt"
            transactions_path.write_text(json.dumps(transactions, indent=2) + "\n", encoding="utf-8")
            result = build_trust_matter(matter, Path(temp_name) / "Output")
            self.assertEqual(result["status"], "blocked")
            self.assertEqual(result["review_required_count"], 1)
            self.assertFalse(result["professional_review_ready"])

    def test_missing_public_entity_threshold_fact_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp_name:
            matter = Path(temp_name) / "Matter"
            shutil.copytree(FIXTURE, matter, ignore=shutil.ignore_patterns("Output"))
            transactions_path = matter / "transactions.json"
            transactions = json.loads(transactions_path.read_text(encoding="utf-8"))
            del transactions["transactions"][1]["facts"]["first_day_fair_market_value"]
            transactions_path.write_text(json.dumps(transactions, indent=2) + "\n", encoding="utf-8")
            result = build_trust_matter(matter, Path(temp_name) / "Output")
            decision = result["report"]["validation"]["review_required_transaction_ids"]
            self.assertEqual(result["status"], "blocked")
            self.assertEqual(decision, ["txn-002"])

    def test_large_public_entity_distribution_requires_lookback_review(self):
        with tempfile.TemporaryDirectory() as temp_name:
            matter = Path(temp_name) / "Matter"
            shutil.copytree(FIXTURE, matter, ignore=shutil.ignore_patterns("Output"))
            transactions_path = matter / "transactions.json"
            transactions = json.loads(transactions_path.read_text(encoding="utf-8"))
            transactions["transactions"][1]["amount"] = "1200.01"
            transactions["transactions"][1]["facts"]["current_period_aggregate_public_entity_distributions"] = "1200.01"
            transactions_path.write_text(json.dumps(transactions, indent=2) + "\n", encoding="utf-8")
            result = build_trust_matter(matter, Path(temp_name) / "Output")
            self.assertEqual(result["status"], "blocked")
            decisions = json.loads((Path(temp_name) / "Output" / "allocation-decisions.json").read_text(encoding="utf-8"))
            entity_decision = next(row for row in decisions["decisions"] if row["transaction_id"] == "txn-002")
            self.assertEqual(entity_decision["status"], "REVIEW_REQUIRED")
            self.assertIn("lookback", entity_decision["rationale"])

    def test_public_entity_value_must_match_opening_valuation(self):
        with tempfile.TemporaryDirectory() as temp_name:
            matter = Path(temp_name) / "Matter"
            shutil.copytree(FIXTURE, matter, ignore=shutil.ignore_patterns("Output"))
            transactions_path = matter / "transactions.json"
            transactions = json.loads(transactions_path.read_text(encoding="utf-8"))
            transactions["transactions"][1]["facts"]["first_day_fair_market_value"] = "11999.99"
            transactions_path.write_text(json.dumps(transactions, indent=2) + "\n", encoding="utf-8")
            result = build_trust_matter(matter, Path(temp_name) / "Output")
            decisions = json.loads((Path(temp_name) / "Output" / "allocation-decisions.json").read_text(encoding="utf-8"))
            entity_decision = next(row for row in decisions["decisions"] if row["transaction_id"] == "txn-002")
            self.assertEqual(result["status"], "blocked")
            self.assertIn("opening asset valuation", entity_decision["rationale"])

    def test_fee_discretion_cannot_be_silently_treated_as_default_split(self):
        with tempfile.TemporaryDirectory() as temp_name:
            matter = Path(temp_name) / "Matter"
            shutil.copytree(FIXTURE, matter, ignore=shutil.ignore_patterns("Output"))
            transactions_path = matter / "transactions.json"
            transactions = json.loads(transactions_path.read_text(encoding="utf-8"))
            transactions["transactions"][3]["facts"]["section_738_501_2_determination_exercised"] = True
            transactions_path.write_text(json.dumps(transactions, indent=2) + "\n", encoding="utf-8")
            result = build_trust_matter(matter, Path(temp_name) / "Output")
            self.assertEqual(result["status"], "blocked")
            self.assertEqual(result["review_required_count"], 1)


if __name__ == "__main__":
    unittest.main()
