"""Independent verification of a generated matter's audit chain."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .persistence import DomainStore


@dataclass(frozen=True, slots=True)
class AuditCheck:
    check_id: str
    passed: bool
    detail: str


@dataclass(frozen=True, slots=True)
class AuditVerification:
    passed: bool
    checks: tuple[AuditCheck, ...]


def _canonical(value: Any) -> bytes:
    # Match the established snapshot contract: canonical JSON uses Python's
    # default ASCII escaping, sorted keys, and no insignificant whitespace.
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _json_hash(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_audit_manifest(matter_dir: Path, output: Path | None = None) -> AuditVerification:
    matter_dir = matter_dir.resolve()
    output = (output or matter_dir / "Output").resolve()
    manifest_path = output / "audit-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    checks: list[AuditCheck] = []

    def check(check_id: str, passed: bool, detail: str) -> None:
        checks.append(AuditCheck(check_id, passed, detail))

    for entry in manifest["source_files"]:
        path = matter_dir / entry["relative_path"]
        actual = _file_hash(path) if path.is_file() else "missing"
        check(
            f"source:{entry['relative_path']}",
            actual == entry["sha256"],
            f"expected={entry['sha256']} actual={actual}",
        )
    for entry in manifest["generated_outputs"]:
        path = output / entry["relative_path"]
        actual = _file_hash(path) if path.is_file() else "missing"
        check(
            f"output:{entry['relative_path']}",
            actual == entry["sha256"],
            f"expected={entry['sha256']} actual={actual}",
        )

    rule_pack = dict(manifest["rule_pack"])
    expected_rule_hash = rule_pack.pop("definition_sha256")
    actual_rule_hash = _json_hash(rule_pack)
    check(
        "rule-pack-definition",
        actual_rule_hash == expected_rule_hash,
        f"expected={expected_rule_hash} actual={actual_rule_hash}",
    )
    report_profile = dict(manifest["report_profile"])
    expected_profile_hash = report_profile.pop("definition_sha256")
    actual_profile_hash = _json_hash(report_profile)
    check(
        "report-profile-definition",
        actual_profile_hash == expected_profile_hash,
        f"expected={expected_profile_hash} actual={actual_profile_hash}",
    )

    source_by_name = {entry["relative_path"]: entry["sha256"] for entry in manifest["source_files"]}
    report = json.loads((output / "florida-trust-accounting.json").read_text(encoding="utf-8"))
    events = json.loads((output / "canonical-ledger.json").read_text(encoding="utf-8"))["events"]
    decisions = json.loads((output / "allocation-decisions.json").read_text(encoding="utf-8"))["decisions"]
    validation = json.loads((output / "validation.json").read_text(encoding="utf-8"))
    snapshot_payload = {
        "source_hashes": {
            "matter": source_by_name["matter.json"],
            "opening": source_by_name["opening_assets.json"],
            "transactions": source_by_name["transactions.json"],
            "valuations": source_by_name["closing_valuations.json"],
        },
        "matter": report["matter"],
        "events": events,
        "decisions": decisions,
        "schedules": report["schedules"],
        "summary": report["summary"],
        "validation": validation,
        "rule_pack": manifest["rule_pack"],
        "report_profile": manifest["report_profile"],
        "pipeline_version": manifest["pipeline_version"],
    }
    actual_snapshot_hash = _json_hash(snapshot_payload)
    check(
        "semantic-snapshot",
        actual_snapshot_hash == manifest["snapshot_sha256"],
        f"expected={manifest['snapshot_sha256']} actual={actual_snapshot_hash}",
    )

    database_path = output / "fiducia.sqlite"
    try:
        with DomainStore(database_path) as store:
            store.verify_integrity()
            snapshot_payload_row = store.latest_payload(
                "ReportSnapshot", f"snapshot-{report['matter']['matter_id']}-{report['matter']['accounting_period']['through']}"
            )
            persisted_hash = None if snapshot_payload_row is None else snapshot_payload_row["semantic_snapshot_sha256"]
            check(
                "database-snapshot",
                persisted_hash == manifest["snapshot_sha256"],
                f"expected={manifest['snapshot_sha256']} actual={persisted_hash}",
            )
            check("database-integrity", True, f"{store.count()} append-only records verified.")
    except Exception as exc:  # verification must report failure rather than partially succeed
        check("database-integrity", False, str(exc))

    return AuditVerification(all(item.passed for item in checks), tuple(checks))
