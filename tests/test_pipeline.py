import unittest
from decimal import Decimal

from fiducia.pipeline import COMPLIANCE, RULESET, money


class ResearchPipelineTests(unittest.TestCase):
    def test_money_formats(self):
        self.assertEqual(money("$1,234.56"), Decimal("1234.56"))
        self.assertEqual(money("(12.34)"), Decimal("-12.34"))

    def test_legacy_pipeline_cannot_claim_compliance(self):
        self.assertFalse(COMPLIANCE["court_ready"])
        self.assertFalse(COMPLIANCE["chapter_738_allocation_engine_applied"])
        self.assertEqual(COMPLIANCE["status"], "BLOCKED_RESEARCH_ONLY")

    def test_fufipa_effective_date_is_explicit(self):
        self.assertEqual(RULESET["chapter_effective_for_events_on_or_after"], "2025-01-01")


if __name__ == "__main__":
    unittest.main()
