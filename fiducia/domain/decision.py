"""Allocation, report-projection, and approval records."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .common import DomainValidationError, RecordMetadata, money


@dataclass(frozen=True, slots=True)
class AllocationSplit:
    fund: str
    amount: Decimal

    def __post_init__(self) -> None:
        object.__setattr__(self, "amount", money(self.amount))
        if self.fund not in {"income", "principal"}:
            raise DomainValidationError("Allocations must identify income or principal.")


@dataclass(frozen=True, slots=True)
class AllocationDecision:
    meta: RecordMetadata
    event_id: str
    effective_date: date
    allocations: tuple[AllocationSplit, ...]
    governing_directive_ids: tuple[str, ...]
    authorities: tuple[str, ...]
    rule_pack_id: str
    facts_used_json: str
    rationale: str
    confidence_class: str
    review_requirements: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.rule_pack_id or not self.rationale:
            raise DomainValidationError("Allocation decisions require a rule pack and rationale.")
        if self.meta.approval_status.value != "REVIEW_REQUIRED" and not self.authorities:
            raise DomainValidationError("A supported allocation decision requires authority.")


@dataclass(frozen=True, slots=True)
class ProjectionDecision:
    meta: RecordMetadata
    event_id: str
    report_profile_id: str
    schedule: str
    section: str
    presentation_amounts_json: str
    description: str
    authority: str
    rationale: str
    review_requirements: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.schedule not in {"A", "B", "C", "D", "UNCLASSIFIED"}:
            raise DomainValidationError("Unknown report schedule.")


@dataclass(frozen=True, slots=True)
class Approval:
    meta: RecordMetadata
    target_revision_id: str
    actor_id: str
    action: str
    decided_on: date
    rationale: str
    authority_reference: str

    def __post_init__(self) -> None:
        if self.action not in {"APPROVED", "REJECTED"}:
            raise DomainValidationError("Approval action must be APPROVED or REJECTED.")
        if not self.actor_id or not self.rationale:
            raise DomainValidationError("Approval actor and rationale are required.")
