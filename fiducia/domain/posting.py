"""Canonical double-entry posting records."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .common import DomainValidationError, exact_quantity, money


@dataclass(frozen=True, slots=True)
class Posting:
    posting_id: str
    ledger_account: str
    side: str
    amount: Decimal
    currency: str = "USD"
    asset_id: str | None = None
    lot_id: str | None = None
    quantity_delta: Decimal | None = None
    reversal_of_posting_id: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "amount", money(self.amount))
        object.__setattr__(self, "quantity_delta", exact_quantity(self.quantity_delta))
        if self.side not in {"debit", "credit"}:
            raise DomainValidationError("Posting side must be debit or credit.")
        if self.amount <= Decimal("0.00"):
            raise DomainValidationError("Posting amounts must be positive; direction is represented by side.")
        if not self.ledger_account:
            raise DomainValidationError("A ledger account is required.")
        if len(self.currency) != 3:
            raise DomainValidationError("Currency must be a three-letter code.")
