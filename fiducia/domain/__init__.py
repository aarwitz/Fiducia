"""Public typed-domain API for Fiducia."""

from .asset import AssetLot, CarryingValueEntry, Valuation
from .common import (
    ApprovalStatus,
    DomainValidationError,
    ImmutableRecordError,
    RecordMetadata,
    deterministic_uuid,
    make_metadata,
    money,
    production_uuid,
    replacement,
)
from .decision import AllocationDecision, AllocationSplit, Approval, ProjectionDecision
from .event import EconomicEvent
from .matter import (
    AccountOwnership,
    BeneficiaryInterest,
    Gate0Blocked,
    Gate0Blocker,
    GoverningDirective,
    Matter,
    enforce_gate0,
    gate0_blockers,
)
from .posting import Posting
from .snapshot import ReportSnapshot
from .source import ExtractedRecord, SourceDocument

__all__ = [
    "AccountOwnership",
    "AllocationDecision",
    "AllocationSplit",
    "Approval",
    "ApprovalStatus",
    "AssetLot",
    "BeneficiaryInterest",
    "CarryingValueEntry",
    "DomainValidationError",
    "EconomicEvent",
    "ExtractedRecord",
    "Gate0Blocked",
    "Gate0Blocker",
    "GoverningDirective",
    "ImmutableRecordError",
    "Matter",
    "Posting",
    "ProjectionDecision",
    "RecordMetadata",
    "ReportSnapshot",
    "SourceDocument",
    "Valuation",
    "deterministic_uuid",
    "enforce_gate0",
    "gate0_blockers",
    "make_metadata",
    "money",
    "production_uuid",
    "replacement",
]
