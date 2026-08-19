"""Frozen report snapshot identity and provenance."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .common import DomainValidationError, RecordMetadata


@dataclass(frozen=True, slots=True)
class ReportSnapshot:
    meta: RecordMetadata
    matter_revision_id: str
    source_revision_ids: tuple[str, ...]
    event_revision_ids: tuple[str, ...]
    asset_revision_ids: tuple[str, ...]
    allocation_decision_revision_ids: tuple[str, ...]
    projection_decision_revision_ids: tuple[str, ...]
    approval_revision_ids: tuple[str, ...]
    rule_pack_id: str
    rule_pack_sha256: str
    report_profile_id: str
    report_profile_sha256: str
    validation_sha256: str
    code_build: str
    semantic_snapshot_sha256: str
    release_status: str

    def __post_init__(self) -> None:
        for label, digest in {
            "rule pack": self.rule_pack_sha256,
            "report profile": self.report_profile_sha256,
            "validation": self.validation_sha256,
            "semantic snapshot": self.semantic_snapshot_sha256,
        }.items():
            if not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise DomainValidationError(f"{label.title()} hash must be SHA-256.")
        if self.meta.approval_status.value != "FROZEN":
            raise DomainValidationError("Report snapshots must be frozen immutable revisions.")
