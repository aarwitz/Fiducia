"""Adapter from the characterized synthetic proof to the durable domain.

The report calculations remain characterized in ``trust_pipeline``.  This
module turns their source facts and results into immutable typed records and
persists those records before a report snapshot is considered frozen.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from fiducia.domain import (
    AccountOwnership,
    AllocationDecision,
    AllocationSplit,
    Approval,
    ApprovalStatus,
    AssetLot,
    BeneficiaryInterest,
    CarryingValueEntry,
    EconomicEvent,
    ExtractedRecord,
    GoverningDirective,
    Matter,
    Posting,
    ProjectionDecision,
    ReportSnapshot,
    SourceDocument,
    Valuation,
    enforce_gate0,
    make_metadata,
)
from fiducia.domain.common import canonical_json, money, sha256_json
from fiducia.persistence import DomainStore


STRUCTURED_IMPORTER_ID = "fiducia.structured-json"
STRUCTURED_IMPORTER_VERSION = "1.0.0"
STRUCTURED_PARSER_ID = "fiducia.synthetic-fixture"
STRUCTURED_PARSER_VERSION = "1.0.0"


@dataclass(frozen=True, slots=True)
class Gate0Context:
    matter: Matter
    directives: tuple[GoverningDirective, ...]
    source_documents: tuple[SourceDocument, ...]
    source_by_key: dict[str, SourceDocument]


@dataclass(frozen=True, slots=True)
class DurableTrustBundle:
    matter: Matter
    directives: tuple[GoverningDirective, ...]
    source_documents: tuple[SourceDocument, ...]
    extracted_records: tuple[ExtractedRecord, ...]
    events: tuple[EconomicEvent, ...]
    asset_lots: tuple[AssetLot, ...]
    carrying_value_entries: tuple[CarryingValueEntry, ...]
    valuations: tuple[Valuation, ...]
    allocation_decisions: tuple[AllocationDecision, ...]
    projection_decisions: tuple[ProjectionDecision, ...]
    approvals: tuple[Approval, ...]
    snapshot: ReportSnapshot

    def records_in_dependency_order(self) -> tuple[Any, ...]:
        return (
            *self.source_documents,
            *self.extracted_records,
            self.matter,
            *self.directives,
            *self.events,
            *self.asset_lots,
            *self.carrying_value_entries,
            *self.valuations,
            *self.allocation_decisions,
            *self.projection_decisions,
            *self.approvals,
            self.snapshot,
        )


def _date(value: str | None) -> date | None:
    return None if value is None else date.fromisoformat(value)


def _source_documents(
    matter_id: str,
    paths: dict[str, Path],
    refs: dict[str, dict[str, str]],
    created_at: datetime,
) -> tuple[tuple[SourceDocument, ...], dict[str, SourceDocument]]:
    document_types = {
        "matter": "legal_intake",
        "opening": "approved_opening_ledger",
        "transactions": "structured_transactions",
        "valuations": "closing_valuations",
    }
    documents: list[SourceDocument] = []
    by_key: dict[str, SourceDocument] = {}
    for key in ("matter", "opening", "transactions", "valuations"):
        path = paths[key]
        logical_id = f"source-{matter_id}-{key}"
        seed = {
            "content_sha256": refs[key]["sha256"],
            "filename": path.name,
            "importer": STRUCTURED_IMPORTER_ID,
            "importer_version": STRUCTURED_IMPORTER_VERSION,
        }
        record = SourceDocument(
            meta=make_metadata(
                "SourceDocument",
                logical_id,
                seed,
                created_at=created_at,
                approval_status=ApprovalStatus.APPROVED,
            ),
            original_filename=path.name,
            content_sha256=refs[key]["sha256"],
            mime_type="application/json",
            page_count=None,
            institution=None,
            document_type=document_types[key],
            statement_from=None,
            statement_through=None,
            custody_account_claim=None,
            importer_id=STRUCTURED_IMPORTER_ID,
            importer_version=STRUCTURED_IMPORTER_VERSION,
            parser_id=STRUCTURED_PARSER_ID,
            parser_version=STRUCTURED_PARSER_VERSION,
            storage_reference=refs[key]["relative_path"],
        )
        documents.append(record)
        by_key[key] = record
    return tuple(documents), by_key


def prepare_gate0_context(
    matter_doc: dict[str, Any],
    paths: dict[str, Path],
    refs: dict[str, dict[str, str]],
    created_at: datetime,
    report_profile_id: str,
) -> Gate0Context:
    raw = matter_doc.get("matter", {})
    matter_id = raw.get("matter_id", "")
    documents, source_by_key = _source_documents(matter_id, paths, refs, created_at)
    matter_source = source_by_key["matter"]
    beneficiaries = tuple(
        BeneficiaryInterest(
            party_id=item.get("party_id", ""),
            display_name=item.get("display_name", ""),
            roles=tuple(item.get("roles", ())),
            income_interest_established=item.get("income_interest_established") is True,
            principal_interest_established=item.get("principal_interest_established") is True,
        )
        for item in raw.get("beneficiaries", ())
    )
    ownership = tuple(
        AccountOwnership(
            account_id=item.get("account_id", ""),
            owner_matter_id=item.get("owner_matter_id", ""),
            included_from=date.fromisoformat(item["included_from"]),
            ownership_approved=item.get("ownership_approved") is True,
            authority_reference=item.get("authority_reference", ""),
        )
        for item in raw.get("account_ownership", ())
        if item.get("included_from")
    )
    instrument = raw.get("instrument", {})
    trustee = raw.get("trustee", {})
    fipa = raw.get("fipa_facts", {})
    opening_ledger = raw.get("opening_ledger", {})
    intake_approval = raw.get("legal_intake_approval", {})
    matter_seed = {
        "source_sha256": matter_source.content_sha256,
        "matter_id": matter_id,
        "period": raw.get("accounting_period"),
    }
    typed_matter = Matter(
        meta=make_metadata(
            "Matter",
            matter_id,
            matter_seed,
            created_at=created_at,
            approval_status=(ApprovalStatus.APPROVED if intake_approval.get("approved") is True else ApprovalStatus.DRAFT),
        ),
        matter_type=raw.get("matter_type", ""),
        jurisdiction=raw.get("jurisdiction", ""),
        name=raw.get("name", ""),
        principal_place_of_administration=raw.get("principal_place_of_administration", ""),
        trust_date=date.fromisoformat(raw["trust_date"]),
        trust_status=raw.get("trust_status", ""),
        irrevocable_from=_date(raw.get("irrevocable_from")),
        instrument_reference=instrument.get("current_document_reference", ""),
        instrument_is_current=instrument.get("current_document_confirmed") is True,
        amendments_accounted_for=instrument.get("amendments_accounted_for") is True,
        accounting_kind=raw.get("accounting_kind", ""),
        period_from=date.fromisoformat(raw["accounting_period"]["from"]),
        period_through=date.fromisoformat(raw["accounting_period"]["through"]),
        trustee_party_id=trustee.get("party_id", ""),
        trustee_display_name=trustee.get("display_name", ""),
        trustee_authority_reference=trustee.get("authority_reference", ""),
        trustee_service_from=date.fromisoformat(trustee["service_from"]),
        trustee_service_through=_date(trustee.get("service_through")),
        beneficiaries=beneficiaries,
        is_unitrust=fipa.get("is_unitrust") is True,
        unitrust_status_known=fipa.get("unitrust_status_known") is True,
        power_to_adjust_exercised=fipa.get("power_to_adjust_exercised") is True,
        power_to_adjust_history_known=fipa.get("power_to_adjust_history_known") is True,
        governing_directive_ids=tuple(item.get("directive_id", "") for item in raw.get("governing_directives", ())),
        account_ownership=ownership,
        opening_ledger_approved=opening_ledger.get("approved") is True,
        opening_ledger_reference=opening_ledger.get("reference", ""),
        liabilities_disclosed="known_noncontingent_liabilities" in raw,
        known_noncontingent_liabilities_json=canonical_json(raw.get("known_noncontingent_liabilities", [])),
        non_accountable_changes_disclosed="significant_non_accountable_transactions" in raw,
        significant_non_accountable_transactions_json=canonical_json(
            raw.get("significant_non_accountable_transactions", [])
        ),
        applicable_law_periods=tuple(raw.get("applicable_law_periods", ())),
        report_profile_id=report_profile_id,
        notice_profile_id=None,
        final_accounting=raw.get("notice_facts", {}).get("final_accounting") is True,
    )
    directives = tuple(
        GoverningDirective(
            meta=make_metadata(
                "GoverningDirective",
                item.get("directive_id", ""),
                {"source_sha256": matter_source.content_sha256, "pointer": f"/matter/governing_directives/{index}"},
                created_at=created_at,
                approval_status=(ApprovalStatus.APPROVED if item.get("approved_interpretation") is True else ApprovalStatus.DRAFT),
            ),
            directive_type=item.get("kind", ""),
            interpretation=item.get("text_summary", ""),
            source_document_id=str(matter_source.meta.revision_id),
            source_sha256=matter_source.content_sha256,
            source_locator=item.get("source_locator", ""),
            effective_from=typed_matter.trust_date,
            effective_through=None,
            affected_party_ids=tuple(),
            affected_asset_ids=tuple(),
            reviewer_id=item.get("reviewer_id", ""),
            approved=item.get("approved_interpretation") is True,
        )
        for index, item in enumerate(raw.get("governing_directives", ()))
    )
    enforce_gate0(typed_matter, directives)
    return Gate0Context(typed_matter, directives, documents, source_by_key)


def _extracted(
    source: SourceDocument,
    logical_suffix: str,
    pointer: str,
    raw: dict[str, Any],
    created_at: datetime,
) -> ExtractedRecord:
    logical_id = f"extract-{source.meta.logical_id}-{logical_suffix}"
    raw_json = canonical_json(raw)
    return ExtractedRecord(
        meta=make_metadata(
            "ExtractedRecord",
            logical_id,
            {"source_revision_id": str(source.meta.revision_id), "pointer": pointer, "raw": raw},
            created_at=created_at,
            approval_status=ApprovalStatus.APPROVED,
        ),
        source_document_id=str(source.meta.revision_id),
        raw_record_pointer=pointer,
        raw_fields_json=raw_json,
        normalized_candidates_json=raw_json,
        parser_confidence="EXACT",
        warnings=tuple(),
    )


def build_durable_bundle(
    *,
    context: Gate0Context,
    docs: dict[str, dict[str, Any]],
    legacy_events: list[dict[str, Any]],
    legacy_decisions: list[dict[str, Any]],
    validation: dict[str, Any],
    snapshot_sha256: str,
    rule_pack: dict[str, Any],
    report_profile: dict[str, Any],
    pipeline_version: str,
    created_at: datetime,
) -> DurableTrustBundle:
    extracted: list[ExtractedRecord] = []
    extracted_by_transaction: dict[str, ExtractedRecord] = {}
    extracted_by_asset: dict[str, ExtractedRecord] = {}
    extracted_by_valuation: dict[str, ExtractedRecord] = {}
    matter_extract = _extracted(
        context.source_by_key["matter"], "matter", "/matter", docs["matter"]["matter"], created_at
    )
    extracted.append(matter_extract)
    for index, row in enumerate(docs["opening"].get("assets", ())):
        record = _extracted(context.source_by_key["opening"], f"asset-{index}", f"/assets/{index}", row, created_at)
        extracted.append(record)
        extracted_by_asset[row["asset_id"]] = record
    for index, row in enumerate(docs["transactions"].get("transactions", ())):
        record = _extracted(
            context.source_by_key["transactions"], f"transaction-{index}", f"/transactions/{index}", row, created_at
        )
        extracted.append(record)
        extracted_by_transaction[row["transaction_id"]] = record
    for index, row in enumerate(docs["valuations"].get("valuations", ())):
        record = _extracted(
            context.source_by_key["valuations"], f"valuation-{index}", f"/valuations/{index}", row, created_at
        )
        extracted.append(record)
        extracted_by_valuation[row["asset_id"]] = record

    transactions = {
        item["transaction_id"]: item for item in docs["transactions"].get("transactions", ())
    }
    typed_events: list[EconomicEvent] = []
    for legacy in legacy_events:
        transaction = transactions[legacy["transaction_id"]]
        event_id = legacy["event_id"]
        source_record = extracted_by_transaction[legacy["transaction_id"]]
        postings = tuple(
            Posting(
                posting_id=f"posting-{event_id}-{index + 1}",
                ledger_account=item["ledger_account"],
                side=item["side"],
                amount=money(item["amount"]),
                asset_id=item.get("asset_id"),
                lot_id=(f"lot-{item['asset_id']}-opening" if item.get("asset_id") else None),
                quantity_delta=item.get("quantity_delta"),
            )
            for index, item in enumerate(legacy["postings"])
        )
        typed_events.append(
            EconomicEvent(
                meta=make_metadata(
                    "EconomicEvent",
                    event_id,
                    legacy,
                    created_at=created_at,
                    approval_status=(ApprovalStatus.REVIEW_REQUIRED if legacy["review_required"] else ApprovalStatus.AUTO_PROPOSED),
                ),
                event_type=legacy["kind"],
                effective_date=date.fromisoformat(legacy["effective_date"]),
                trade_date=None,
                settlement_date=None,
                record_date=None,
                posted_date=None,
                parties=tuple(filter(None, (transaction.get("beneficiary_id"),))),
                account_ids=tuple(filter(None, (transaction.get("account_id"),))),
                asset_ids=tuple(filter(None, (transaction.get("asset_id"),))),
                lot_ids=tuple(),
                quantity=transaction.get("quantity"),
                currency="USD",
                gross_amount=transaction.get("gross_amount", transaction.get("amount")),
                fees=money(transaction.get("fees", "0.00")),
                net_amount=transaction.get("amount"),
                withholding=money("0.00"),
                memo=transaction.get("description", ""),
                source_record_ids=(str(source_record.meta.revision_id),),
                related_event_ids=tuple(),
                postings=postings,
                review_required=legacy["review_required"],
            )
        )

    lots: list[AssetLot] = []
    lot_by_asset: dict[str, AssetLot] = {}
    opening_date = date.fromisoformat(docs["opening"]["as_of"])
    for row in docs["opening"].get("assets", ()):
        source_record = extracted_by_asset[row["asset_id"]]
        logical_id = f"lot-{row['asset_id']}-opening"
        lot = AssetLot(
            meta=make_metadata("AssetLot", logical_id, row, created_at=created_at, approval_status=ApprovalStatus.APPROVED),
            asset_id=row["asset_id"],
            account_id=row["account_id"],
            asset_type=row["asset_type"],
            description=row["description"],
            acquired_on=None,
            opening_source_record_id=str(source_record.meta.revision_id),
            quantity=row.get("quantity"),
        )
        lots.append(lot)
        lot_by_asset[row["asset_id"]] = lot
    for transaction in transactions.values():
        if transaction["kind"] != "purchase_asset" or transaction["asset_id"] in lot_by_asset:
            continue
        source_record = extracted_by_transaction[transaction["transaction_id"]]
        logical_id = f"lot-{transaction['asset_id']}-{transaction['transaction_id']}"
        lot = AssetLot(
            meta=make_metadata("AssetLot", logical_id, transaction, created_at=created_at, approval_status=ApprovalStatus.AUTO_PROPOSED),
            asset_id=transaction["asset_id"],
            account_id=transaction["account_id"],
            asset_type="public_equity",
            description=transaction["description"],
            acquired_on=date.fromisoformat(transaction["effective_date"]),
            opening_source_record_id=str(source_record.meta.revision_id),
            quantity=transaction.get("quantity"),
        )
        lots.append(lot)
        lot_by_asset[transaction["asset_id"]] = lot

    carrying_entries: list[CarryingValueEntry] = []
    for row in docs["opening"].get("assets", ()):
        source_record = extracted_by_asset[row["asset_id"]]
        carrying_entries.append(
            CarryingValueEntry(
                meta=make_metadata(
                    "CarryingValueEntry",
                    f"carrying-{row['asset_id']}-opening",
                    row,
                    created_at=created_at,
                    approval_status=ApprovalStatus.APPROVED,
                ),
                asset_id=row["asset_id"],
                lot_id=lot_by_asset[row["asset_id"]].meta.logical_id,
                effective_date=opening_date,
                amount_delta=money(row["carrying_value"]),
                reason="approved_opening_ledger",
                economic_event_id=None,
                source_record_id=str(source_record.meta.revision_id),
            )
        )
    typed_event_by_id = {item.meta.logical_id: item for item in typed_events}
    for legacy in legacy_events:
        transaction = transactions[legacy["transaction_id"]]
        source_record = extracted_by_transaction[legacy["transaction_id"]]
        for index, item in enumerate(legacy["postings"]):
            asset_id = item.get("asset_id")
            if not asset_id:
                continue
            delta = money(item["amount"]) if item["side"] == "debit" else -money(item["amount"])
            carrying_entries.append(
                CarryingValueEntry(
                    meta=make_metadata(
                        "CarryingValueEntry",
                        f"carrying-{legacy['event_id']}-{index + 1}",
                        item,
                        created_at=created_at,
                        approval_status=typed_event_by_id[legacy["event_id"]].meta.approval_status,
                    ),
                    asset_id=asset_id,
                    lot_id=lot_by_asset[asset_id].meta.logical_id,
                    effective_date=date.fromisoformat(legacy["effective_date"]),
                    amount_delta=delta,
                    reason=legacy["kind"],
                    economic_event_id=legacy["event_id"],
                    source_record_id=str(source_record.meta.revision_id),
                )
            )

    valuations: list[Valuation] = []
    valuation_date = date.fromisoformat(docs["valuations"]["as_of"])
    for row in docs["valuations"].get("valuations", ()):
        source_record = extracted_by_valuation[row["asset_id"]]
        valuations.append(
            Valuation(
                meta=make_metadata(
                    "Valuation",
                    f"valuation-{row['asset_id']}-{valuation_date.isoformat()}",
                    row,
                    created_at=created_at,
                    approval_status=ApprovalStatus.APPROVED,
                ),
                asset_id=row["asset_id"],
                lot_id=lot_by_asset[row["asset_id"]].meta.logical_id,
                valuation_date=valuation_date,
                estimated_current_value=money(row["estimated_current_value"]),
                quantity=row.get("quantity"),
                method=row["valuation_source"],
                source_record_id=str(source_record.meta.revision_id),
            )
        )

    allocations: list[AllocationDecision] = []
    projections: list[ProjectionDecision] = []
    for legacy in legacy_decisions:
        event_id = f"event-{legacy['transaction_id']}"
        status = ApprovalStatus(legacy["status"])
        allocation_record = AllocationDecision(
            meta=make_metadata(
                "AllocationDecision",
                legacy["decision_id"],
                {key: value for key, value in legacy.items() if key != "projection"},
                created_at=created_at,
                approval_status=status,
            ),
            event_id=event_id,
            effective_date=date.fromisoformat(legacy["effective_date"]),
            allocations=tuple(AllocationSplit(item["fund"], money(item["amount"])) for item in legacy["allocations"]),
            governing_directive_ids=tuple(
                authority.removeprefix("Governing directive ")
                for authority in legacy["authorities"]
                if authority.startswith("Governing directive ")
            ),
            authorities=tuple(legacy["authorities"]),
            rule_pack_id=legacy["rule_pack_id"],
            facts_used_json=canonical_json(legacy["facts_used"]),
            rationale=legacy["rationale"],
            confidence_class=("SUPPORTED_EXPLICIT" if status != ApprovalStatus.REVIEW_REQUIRED else "UNSUPPORTED"),
            review_requirements=(tuple() if status != ApprovalStatus.REVIEW_REQUIRED else (legacy["rationale"],)),
        )
        allocations.append(allocation_record)
        projection = legacy["projection"]
        projections.append(
            ProjectionDecision(
                meta=make_metadata(
                    "ProjectionDecision",
                    f"projection-{legacy['transaction_id']}",
                    projection,
                    created_at=created_at,
                    approval_status=status,
                ),
                event_id=event_id,
                report_profile_id=report_profile["report_profile_id"],
                schedule=projection["schedule"],
                section=f"Schedule {projection['schedule']}",
                presentation_amounts_json=canonical_json(legacy["allocations"]),
                description=transactions[legacy["transaction_id"]]["description"],
                authority=report_profile["authority"],
                rationale="Report placement is an independent projection from the approved profile.",
                review_requirements=(tuple() if status != ApprovalStatus.REVIEW_REQUIRED else ("Projection remains unclassified.",)),
            )
        )

    intake = docs["matter"]["matter"].get("legal_intake_approval", {})
    approval_date = date.fromisoformat(intake["date"])
    approvals: list[Approval] = []
    approval_targets = (context.matter, *context.directives)
    for target in approval_targets:
        approvals.append(
            Approval(
                meta=make_metadata(
                    "Approval",
                    f"approval-{target.meta.logical_id}-r{target.meta.revision}",
                    {"target": str(target.meta.revision_id), "actor": intake["reviewer_id"], "action": "APPROVED"},
                    created_at=created_at,
                    approval_status=ApprovalStatus.APPROVED,
                ),
                target_revision_id=str(target.meta.revision_id),
                actor_id=intake["reviewer_id"],
                action="APPROVED",
                decided_on=approval_date,
                rationale=intake["rationale"],
                authority_reference=intake["authority_reference"],
            )
        )

    validation_sha = sha256_json(validation)
    snapshot_logical_id = f"snapshot-{context.matter.meta.logical_id}-{context.matter.period_through.isoformat()}"
    snapshot = ReportSnapshot(
        meta=make_metadata(
            "ReportSnapshot",
            snapshot_logical_id,
            {"semantic_snapshot_sha256": snapshot_sha256},
            created_at=created_at,
            approval_status=ApprovalStatus.FROZEN,
        ),
        matter_revision_id=str(context.matter.meta.revision_id),
        source_revision_ids=tuple(str(item.meta.revision_id) for item in context.source_documents),
        event_revision_ids=tuple(str(item.meta.revision_id) for item in typed_events),
        asset_revision_ids=tuple(str(item.meta.revision_id) for item in (*lots, *carrying_entries, *valuations)),
        allocation_decision_revision_ids=tuple(str(item.meta.revision_id) for item in allocations),
        projection_decision_revision_ids=tuple(str(item.meta.revision_id) for item in projections),
        approval_revision_ids=tuple(str(item.meta.revision_id) for item in approvals),
        rule_pack_id=rule_pack["rule_pack_id"],
        rule_pack_sha256=rule_pack["definition_sha256"],
        report_profile_id=report_profile["report_profile_id"],
        report_profile_sha256=report_profile["definition_sha256"],
        validation_sha256=validation_sha,
        code_build=pipeline_version,
        semantic_snapshot_sha256=snapshot_sha256,
        release_status="BLOCKED_RESEARCH_FIXTURE_NOT_COUNSEL_APPROVED",
    )
    return DurableTrustBundle(
        context.matter,
        context.directives,
        context.source_documents,
        tuple(extracted),
        tuple(typed_events),
        tuple(lots),
        tuple(carrying_entries),
        tuple(valuations),
        tuple(allocations),
        tuple(projections),
        tuple(approvals),
        snapshot,
    )


def write_bundle_database(path: Path, bundle: DurableTrustBundle) -> dict[str, Any]:
    """Atomically regenerate the build database from an immutable bundle."""

    temporary = path.with_suffix(path.suffix + ".tmp")
    if temporary.exists():
        temporary.unlink()
    try:
        with DomainStore(temporary) as store:
            store.append_many(bundle.records_in_dependency_order())
            store.verify_integrity()
            result = {
                "schema_version": store.schema_version,
                "record_count": store.count(),
                "record_types": store.record_types(),
            }
        os.replace(temporary, path)
        return result
    finally:
        if temporary.exists():
            temporary.unlink()
