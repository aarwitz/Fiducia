"""Economic events independent of allocation and report projection."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .common import DomainValidationError, RecordMetadata, exact_quantity, money
from .posting import Posting


@dataclass(frozen=True, slots=True)
class EconomicEvent:
    meta: RecordMetadata
    event_type: str
    effective_date: date
    trade_date: date | None
    settlement_date: date | None
    record_date: date | None
    posted_date: date | None
    parties: tuple[str, ...]
    account_ids: tuple[str, ...]
    asset_ids: tuple[str, ...]
    lot_ids: tuple[str, ...]
    quantity: Decimal | None
    currency: str
    gross_amount: Decimal | None
    fees: Decimal
    net_amount: Decimal | None
    withholding: Decimal
    memo: str
    source_record_ids: tuple[str, ...]
    related_event_ids: tuple[str, ...]
    postings: tuple[Posting, ...]
    review_required: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "quantity", exact_quantity(self.quantity))
        object.__setattr__(self, "gross_amount", None if self.gross_amount is None else money(self.gross_amount))
        object.__setattr__(self, "fees", money(self.fees))
        object.__setattr__(self, "net_amount", None if self.net_amount is None else money(self.net_amount))
        object.__setattr__(self, "withholding", money(self.withholding))
        if not self.source_record_ids:
            raise DomainValidationError("Every event must retain at least one extracted-source record.")
        if self.review_required:
            if self.postings:
                raise DomainValidationError("Review-blocked events cannot create canonical postings.")
            return
        if not self.postings:
            raise DomainValidationError("A supported economic event requires postings.")
        debits = sum((item.amount for item in self.postings if item.side == "debit"), Decimal("0.00"))
        credits = sum((item.amount for item in self.postings if item.side == "credit"), Decimal("0.00"))
        if debits != credits:
            raise DomainValidationError(
                f"Economic event {self.meta.logical_id} is unbalanced: debits={debits:.2f}, credits={credits:.2f}."
            )
