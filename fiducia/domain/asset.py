"""Asset lots, carrying-value entries, and independent valuations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .common import DomainValidationError, RecordMetadata, exact_quantity, money


@dataclass(frozen=True, slots=True)
class AssetLot:
    meta: RecordMetadata
    asset_id: str
    account_id: str
    asset_type: str
    description: str
    acquired_on: date | None
    opening_source_record_id: str
    quantity: Decimal | None
    currency: str = "USD"

    def __post_init__(self) -> None:
        object.__setattr__(self, "quantity", exact_quantity(self.quantity))


@dataclass(frozen=True, slots=True)
class CarryingValueEntry:
    meta: RecordMetadata
    asset_id: str
    lot_id: str
    effective_date: date
    amount_delta: Decimal
    reason: str
    economic_event_id: str | None
    source_record_id: str
    authorized_adjustment_id: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "amount_delta", money(self.amount_delta))
        if self.amount_delta == Decimal("0.00"):
            raise DomainValidationError("Carrying-value entries cannot be zero.")
        if self.reason == "market_movement":
            raise DomainValidationError("Market movement cannot alter carrying value.")


@dataclass(frozen=True, slots=True)
class Valuation:
    meta: RecordMetadata
    asset_id: str
    lot_id: str | None
    valuation_date: date
    estimated_current_value: Decimal
    quantity: Decimal | None
    method: str
    source_record_id: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "estimated_current_value", money(self.estimated_current_value))
        object.__setattr__(self, "quantity", exact_quantity(self.quantity))
        if not self.method:
            raise DomainValidationError("Valuation method/source is required.")
