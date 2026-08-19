import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

import fiducia
from fiducia.persistence import CURRENT_SCHEMA_VERSION
from fiducia.release import (
    ACCOUNTING_CHARACTERIZATION_SHA256,
    CHECKPOINT_DATE,
    CHECKPOINT_ID,
    LEGAL_RELIANCE_ALLOWED,
    PACKAGE_VERSION,
    PIPELINE_VERSION,
    PROFESSIONAL_STATUS,
    RELEASE_STATUS,
)
from fiducia.rules import REPORT_PROFILE, RULE_PACK


REPOSITORY = Path(__file__).resolve().parents[1]
EXPECTED_ACCOUNTING_SHA256 = "7b4213327bbc9a39f9a1844422819f774326b82f82b07e22ac61650dbf61307e"


class ReleaseCheckpointTests(unittest.TestCase):
    def test_version_schema_and_characterization_checkpoint_cannot_drift_silently(self):
        project = tomllib.loads((REPOSITORY / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(project["project"]["version"], PACKAGE_VERSION)
        self.assertEqual(fiducia.__version__, PACKAGE_VERSION)
        self.assertEqual(PIPELINE_VERSION, "0.5.0-florida-trust-research")
        self.assertEqual(CURRENT_SCHEMA_VERSION, 2)
        self.assertEqual(ACCOUNTING_CHARACTERIZATION_SHA256, EXPECTED_ACCOUNTING_SHA256)
        self.assertEqual(CHECKPOINT_ID, "milestone-1-plus-generic-csv-intake")
        self.assertEqual(CHECKPOINT_DATE, "2026-08-19")

    def test_release_checkpoint_remains_explicitly_non_legal(self):
        self.assertFalse(LEGAL_RELIANCE_ALLOWED)
        self.assertEqual(RELEASE_STATUS, "BLOCKED_RESEARCH_FIXTURE_NOT_COUNSEL_APPROVED")
        self.assertEqual(PROFESSIONAL_STATUS, "RESEARCH_DRAFT_NOT_COUNSEL_APPROVED")
        self.assertEqual(RULE_PACK["professional_status"], PROFESSIONAL_STATUS)
        self.assertEqual(REPORT_PROFILE["professional_status"], PROFESSIONAL_STATUS)

    def test_cli_exposes_checkpoint_version(self):
        result = subprocess.run(
            [sys.executable, "-m", "fiducia.cli", "--version"],
            cwd=REPOSITORY,
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.stdout.strip(), f"cli.py {PACKAGE_VERSION}")


if __name__ == "__main__":
    unittest.main()
