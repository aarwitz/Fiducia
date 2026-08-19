"""Shared immutable-domain primitives.

Domain records are frozen value objects.  Their logical identifier survives
correction, while every append-only revision receives a deterministic UUID.
Runtime creation timestamps are deliberately excluded from UUID derivation so
replaying the same import produces the same identity.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import asdict, dataclass, is_dataclass, replace
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, TypeVar


MONEY_QUANTUM = Decimal("0.01")
FIDUCIA_NAMESPACE = uuid.UUID("0a34677c-b9b7-5cc3-bc8b-bbfb95cc60c8")


class DomainValidationError(ValueError):
    """A typed record violates a domain invariant."""


class ImmutableRecordError(RuntimeError):
    """An append-only record was targeted for mutation or invalid replacement."""


class ApprovalStatus(str, Enum):
    DRAFT = "DRAFT"
    AUTO_PROPOSED = "AUTO_PROPOSED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    FROZEN = "FROZEN"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def money(value: Decimal | str | int) -> Decimal:
    """Return exact, two-place money without accepting binary floats or rounding."""

    if isinstance(value, float):
        raise DomainValidationError("Binary floating-point money is prohibited; use Decimal or a string.")
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
        quantized = result.quantize(MONEY_QUANTUM)
    except (InvalidOperation, ValueError) as exc:
        raise DomainValidationError(f"Invalid monetary value: {value!r}") from exc
    if not quantized.is_finite():
        raise DomainValidationError("Money must be finite.")
    if result != quantized:
        raise DomainValidationError("Money must be exact to the cent; implicit rounding is prohibited.")
    return quantized


def exact_quantity(value: Decimal | str | int | None) -> Decimal | None:
    if value is None:
        return None
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise DomainValidationError(f"Invalid quantity: {value!r}") from exc
    if not result.is_finite():
        raise DomainValidationError("Quantity must be finite.")
    return result


def to_primitive(value: Any) -> Any:
    if is_dataclass(value):
        return {key: to_primitive(item) for key, item in asdict(value).items()}
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): to_primitive(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [to_primitive(item) for item in value]
    return value


def canonical_json(value: Any) -> str:
    return json.dumps(to_primitive(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def deterministic_uuid(record_type: str, logical_id: str, revision: int, payload_seed: Any) -> uuid.UUID:
    seed = f"{record_type}|{logical_id}|{revision}|{sha256_json(payload_seed)}"
    return uuid.uuid5(FIDUCIA_NAMESPACE, seed)


def production_uuid() -> uuid.UUID:
    """Create a random production identity when replay stability is not needed."""

    return uuid.uuid4()


@dataclass(frozen=True, slots=True)
class RecordMetadata:
    logical_id: str
    revision_id: uuid.UUID
    revision: int
    schema_version: int
    created_at: datetime
    supersedes_revision_id: uuid.UUID | None = None
    approval_status: ApprovalStatus = ApprovalStatus.DRAFT

    def __post_init__(self) -> None:
        if not self.logical_id.strip():
            raise DomainValidationError("A logical record ID is required.")
        if self.revision < 1:
            raise DomainValidationError("Revision numbers start at 1.")
        if self.schema_version < 1:
            raise DomainValidationError("Schema versions start at 1.")
        if self.created_at.tzinfo is None or self.created_at.utcoffset() is None:
            raise DomainValidationError("Record creation timestamps must be timezone-aware UTC values.")
        if self.revision == 1 and self.supersedes_revision_id is not None:
            raise DomainValidationError("A first revision cannot supersede another revision.")
        if self.revision > 1 and self.supersedes_revision_id is None:
            raise DomainValidationError("A replacement revision must retain supersession lineage.")


def make_metadata(
    record_type: str,
    logical_id: str,
    payload_seed: Any,
    *,
    created_at: datetime | None = None,
    revision: int = 1,
    supersedes_revision_id: uuid.UUID | None = None,
    approval_status: ApprovalStatus = ApprovalStatus.DRAFT,
    schema_version: int = 1,
) -> RecordMetadata:
    return RecordMetadata(
        logical_id=logical_id,
        revision_id=deterministic_uuid(record_type, logical_id, revision, payload_seed),
        revision=revision,
        schema_version=schema_version,
        created_at=created_at or utc_now(),
        supersedes_revision_id=supersedes_revision_id,
        approval_status=approval_status,
    )


RecordT = TypeVar("RecordT")


def replacement(record: RecordT, *, created_at: datetime | None = None, **changes: Any) -> RecordT:
    """Return the next immutable revision while preserving explicit lineage."""

    old_meta = getattr(record, "meta", None)
    if not isinstance(old_meta, RecordMetadata):
        raise ImmutableRecordError("Only revisioned domain records can be replaced.")
    candidate = replace(record, **changes)
    if hasattr(candidate, "correction_of_revision_id") and getattr(candidate, "correction_of_revision_id") is None:
        candidate = replace(candidate, correction_of_revision_id=str(old_meta.revision_id))
    seed = to_primitive(candidate)
    seed.pop("meta", None)
    new_meta = make_metadata(
        type(record).__name__,
        old_meta.logical_id,
        seed,
        created_at=created_at,
        revision=old_meta.revision + 1,
        supersedes_revision_id=old_meta.revision_id,
        approval_status=(
            ApprovalStatus.FROZEN
            if old_meta.approval_status == ApprovalStatus.FROZEN
            else ApprovalStatus.DRAFT
        ),
        schema_version=old_meta.schema_version,
    )
    return replace(candidate, meta=new_meta)
