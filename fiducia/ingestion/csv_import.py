"""Generic, explicitly mapped CSV ingestion.

This narrow Milestone 2 slice preserves immutable raw rows and exact cash
effects. It intentionally makes no income/principal, event-kind, schedule, or
legal decisions; imported rows remain review inputs to later canonicalization.
"""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from fiducia.domain import ApprovalStatus, ExtractedRecord, SourceDocument, make_metadata
from fiducia.domain.common import DomainValidationError, canonical_json, money
from fiducia.persistence import DomainStore


class CsvImportError(ValueError):
    """A mapped CSV cannot be imported without guessing or losing evidence."""


class DuplicateRecordError(CsvImportError):
    """Two rows resolve to the same deterministic raw-row identity."""


class CashReconciliationError(CsvImportError):
    """Exact imported cash movement does not reach the proven closing cash."""


@dataclass(frozen=True, slots=True)
class CsvMappingProfile:
    profile_id: str
    version: str
    date_column: str
    description_column: str
    amount_column: str
    external_id_column: str | None = None
    debit_credit_column: str | None = None
    debit_value: str = "debit"
    credit_value: str = "credit"
    date_format: str = "%Y-%m-%d"
    currency: str = "USD"

    def __post_init__(self) -> None:
        if not self.profile_id or not self.version:
            raise DomainValidationError("CSV mapping profiles require immutable ID and version.")
        if self.currency != "USD":
            raise DomainValidationError("The first CSV slice supports explicit USD cash only.")


@dataclass(frozen=True, slots=True)
class ImportedCashRow:
    record: ExtractedRecord
    row_number: int
    effective_date: date
    description: str
    signed_cash_delta: Decimal
    currency: str
    external_id: str | None


@dataclass(frozen=True, slots=True)
class CsvImportResult:
    source_document: SourceDocument
    rows: tuple[ImportedCashRow, ...]
    opening_cash: Decimal
    closing_cash: Decimal
    imported_cash_delta: Decimal
    reconciled_cash: Decimal


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _required_columns(mapping: CsvMappingProfile) -> set[str]:
    required = {mapping.date_column, mapping.description_column, mapping.amount_column}
    if mapping.external_id_column:
        required.add(mapping.external_id_column)
    if mapping.debit_credit_column:
        required.add(mapping.debit_credit_column)
    return required


def _signed_amount(raw: dict[str, str], mapping: CsvMappingProfile, row_number: int) -> Decimal:
    value = money(raw[mapping.amount_column])
    if not mapping.debit_credit_column:
        return value
    direction = raw[mapping.debit_credit_column].strip().lower()
    if direction == mapping.debit_value.lower():
        return -abs(value)
    if direction == mapping.credit_value.lower():
        return abs(value)
    raise CsvImportError(
        f"Row {row_number}: {mapping.debit_credit_column!r} must be "
        f"{mapping.debit_value!r} or {mapping.credit_value!r}; got {direction!r}."
    )


def import_mapped_csv(
    path: Path,
    *,
    matter_id: str,
    account_id: str,
    mapping: CsvMappingProfile,
    opening_cash: Decimal | str,
    expected_closing_cash: Decimal | str,
    created_at: datetime,
    store: DomainStore | None = None,
) -> CsvImportResult:
    path = path.resolve()
    if not path.is_file():
        raise CsvImportError(f"CSV source does not exist: {path.name}")
    content_sha256 = _file_sha256(path)
    source_logical_id = f"source-csv-{matter_id}-{account_id}-{content_sha256[:16]}"
    source = SourceDocument(
        meta=make_metadata(
            "SourceDocument",
            source_logical_id,
            {"sha256": content_sha256, "mapping_profile": mapping.profile_id, "version": mapping.version},
            created_at=created_at,
            approval_status=ApprovalStatus.DRAFT,
        ),
        original_filename=path.name,
        content_sha256=content_sha256,
        mime_type="text/csv",
        page_count=None,
        institution=None,
        document_type="mapped_cash_transactions",
        statement_from=None,
        statement_through=None,
        custody_account_claim=account_id,
        importer_id="fiducia.generic-mapped-csv",
        importer_version="1.0.0",
        parser_id=mapping.profile_id,
        parser_version=mapping.version,
        storage_reference=path.name,
    )
    imported: list[ImportedCashRow] = []
    seen: set[str] = set()
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = set(reader.fieldnames or ())
        missing = sorted(_required_columns(mapping) - columns)
        if missing:
            raise CsvImportError(f"CSV mapping columns are missing: {', '.join(missing)}")
        for row_number, raw in enumerate(reader, start=2):
            if None in raw:
                raise CsvImportError(f"Row {row_number}: extra unmapped columns are not allowed.")
            exact_raw = {key: value for key, value in raw.items()}
            if any(value is None for value in exact_raw.values()):
                raise CsvImportError(f"Row {row_number}: incomplete CSV fields are not allowed.")
            try:
                effective_date = datetime.strptime(exact_raw[mapping.date_column].strip(), mapping.date_format).date()
            except ValueError as exc:
                raise CsvImportError(f"Row {row_number}: invalid date: {exc}") from exc
            description = exact_raw[mapping.description_column].strip()
            if not description:
                raise CsvImportError(f"Row {row_number}: description is required.")
            signed = _signed_amount(exact_raw, mapping, row_number)
            external_id = (
                exact_raw[mapping.external_id_column].strip() if mapping.external_id_column else None
            )
            identity_seed: dict[str, Any]
            if external_id:
                identity_seed = {
                    "matter_id": matter_id,
                    "account_id": account_id,
                    "mapping_profile": mapping.profile_id,
                    "external_id": external_id,
                }
            else:
                identity_seed = {
                    "matter_id": matter_id,
                    "account_id": account_id,
                    "mapping_profile": mapping.profile_id,
                    "effective_date": effective_date.isoformat(),
                    "description": description,
                    "signed_cash_delta": format(signed, "f"),
                    "raw_fields": exact_raw,
                }
            duplicate_key = hashlib.sha256(canonical_json(identity_seed).encode("utf-8")).hexdigest()
            if duplicate_key in seen:
                raise DuplicateRecordError(
                    f"Row {row_number}: deterministic duplicate raw record {duplicate_key}; import aborted."
                )
            seen.add(duplicate_key)
            logical_id = f"csv-row-{duplicate_key}"
            normalized = {
                "account_id": account_id,
                "effective_date": effective_date.isoformat(),
                "description": description,
                "signed_cash_delta": format(signed, "f"),
                "currency": mapping.currency,
                "external_id": external_id,
                "classification_status": "UNCLASSIFIED_REVIEW_REQUIRED",
            }
            record = ExtractedRecord(
                meta=make_metadata(
                    "ExtractedRecord",
                    logical_id,
                    {"source_revision": str(source.meta.revision_id), "identity": identity_seed},
                    created_at=created_at,
                    approval_status=ApprovalStatus.REVIEW_REQUIRED,
                ),
                source_document_id=str(source.meta.revision_id),
                raw_record_pointer=f"/rows/{row_number - 1}",
                raw_fields_json=json.dumps(exact_raw, sort_keys=True, separators=(",", ":")),
                normalized_candidates_json=json.dumps(normalized, sort_keys=True, separators=(",", ":")),
                parser_confidence="EXACT",
                warnings=("Economic event type, legal allocation, and report projection remain unclassified.",),
            )
            imported.append(
                ImportedCashRow(record, row_number, effective_date, description, signed, mapping.currency, external_id)
            )
    opening = money(opening_cash)
    expected = money(expected_closing_cash)
    movement = sum((row.signed_cash_delta for row in imported), Decimal("0.00"))
    reconciled = opening + movement
    if reconciled != expected:
        raise CashReconciliationError(
            "CSV cash does not reconcile exactly: "
            f"opening {opening:.2f} + imported {movement:.2f} = {reconciled:.2f}, "
            f"expected {expected:.2f}; residual plugs are prohibited."
        )
    if store is not None:
        store.append_many((source, *(row.record for row in imported)))
        store.verify_integrity()
    return CsvImportResult(source, tuple(imported), opening, expected, movement, reconciled)
