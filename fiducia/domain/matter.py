"""Typed trust identity, governing facts, and Gate 0 validation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .common import DomainValidationError, RecordMetadata


@dataclass(frozen=True, slots=True)
class BeneficiaryInterest:
    party_id: str
    display_name: str
    roles: tuple[str, ...]
    income_interest_established: bool
    principal_interest_established: bool


@dataclass(frozen=True, slots=True)
class AccountOwnership:
    account_id: str
    owner_matter_id: str
    included_from: date
    ownership_approved: bool
    authority_reference: str


@dataclass(frozen=True, slots=True)
class Matter:
    meta: RecordMetadata
    matter_type: str
    jurisdiction: str
    name: str
    principal_place_of_administration: str
    trust_date: date
    trust_status: str
    irrevocable_from: date | None
    instrument_reference: str
    instrument_is_current: bool
    amendments_accounted_for: bool
    accounting_kind: str
    period_from: date
    period_through: date
    trustee_party_id: str
    trustee_display_name: str
    trustee_authority_reference: str
    trustee_service_from: date
    trustee_service_through: date | None
    beneficiaries: tuple[BeneficiaryInterest, ...]
    is_unitrust: bool
    unitrust_status_known: bool
    power_to_adjust_exercised: bool
    power_to_adjust_history_known: bool
    governing_directive_ids: tuple[str, ...]
    account_ownership: tuple[AccountOwnership, ...]
    opening_ledger_approved: bool
    opening_ledger_reference: str
    liabilities_disclosed: bool
    known_noncontingent_liabilities_json: str
    non_accountable_changes_disclosed: bool
    significant_non_accountable_transactions_json: str
    applicable_law_periods: tuple[str, ...]
    report_profile_id: str
    notice_profile_id: str | None
    final_accounting: bool

    def __post_init__(self) -> None:
        if self.period_from > self.period_through:
            raise DomainValidationError("Accounting period start must not follow its end.")
        if self.trustee_service_from > self.period_through:
            raise DomainValidationError("Trustee service must begin by the accounting period end.")


@dataclass(frozen=True, slots=True)
class GoverningDirective:
    meta: RecordMetadata
    directive_type: str
    interpretation: str
    source_document_id: str
    source_sha256: str
    source_locator: str
    effective_from: date
    effective_through: date | None
    affected_party_ids: tuple[str, ...]
    affected_asset_ids: tuple[str, ...]
    reviewer_id: str
    approved: bool


@dataclass(frozen=True, slots=True)
class Gate0Blocker:
    code: str
    field: str
    message: str


class Gate0Blocked(DomainValidationError):
    def __init__(self, blockers: tuple[Gate0Blocker, ...]):
        self.blockers = blockers
        detail = "; ".join(f"{item.code} ({item.field}): {item.message}" for item in blockers)
        super().__init__(f"Gate 0 blocked report eligibility: {detail}")


def gate0_blockers(matter: Matter, directives: tuple[GoverningDirective, ...]) -> tuple[Gate0Blocker, ...]:
    blockers: list[Gate0Blocker] = []

    def require(condition: bool, code: str, field: str, message: str) -> None:
        if not condition:
            blockers.append(Gate0Blocker(code, field, message))

    require(matter.matter_type == "trust", "GATE0_MATTER_TYPE", "matter_type", "Florida trust profile requires a trust matter.")
    require(matter.jurisdiction == "FL", "GATE0_JURISDICTION", "jurisdiction", "Florida governing scope must be established.")
    require(bool(matter.name.strip()), "GATE0_TRUST_IDENTITY", "name", "Trust identity is required.")
    require(
        bool(matter.principal_place_of_administration.strip()),
        "GATE0_ADMINISTRATION_PLACE",
        "principal_place_of_administration",
        "Principal place of administration is required.",
    )
    require(
        matter.meta.approval_status.value == "APPROVED",
        "GATE0_INTAKE_APPROVAL",
        "legal_intake_approval",
        "Legal-intake facts require a recorded reviewer approval.",
    )
    require(
        matter.instrument_is_current and matter.amendments_accounted_for and bool(matter.instrument_reference.strip()),
        "GATE0_INSTRUMENT",
        "instrument",
        "Current instrument and amendment coverage must be approved.",
    )
    require(matter.trust_status in {"revocable", "irrevocable"}, "GATE0_TRUST_STATUS", "trust_status", "Revocable or irrevocable status is required.")
    require(
        bool(matter.trustee_party_id and matter.trustee_authority_reference),
        "GATE0_TRUSTEE_AUTHORITY",
        "trustee.authority_reference",
        "Trustee identity and authority source are required.",
    )
    require(bool(matter.accounting_kind), "GATE0_ACCOUNTING_PURPOSE", "accounting_kind", "Annual, interim, or final purpose is required.")
    require(
        bool(matter.beneficiaries)
        and any(item.income_interest_established for item in matter.beneficiaries)
        and any(item.principal_interest_established for item in matter.beneficiaries),
        "GATE0_BENEFICIARY_INTERESTS",
        "beneficiaries",
        "Income and principal beneficiary interests must be established.",
    )
    require(matter.unitrust_status_known, "GATE0_UNITRUST_STATUS", "fipa_facts.unitrust_status_known", "Unitrust status must be established.")
    require(not matter.is_unitrust, "GATE0_UNSUPPORTED_UNITRUST", "fipa_facts.is_unitrust", "Unitrust matters are not supported by this draft profile.")
    require(
        matter.power_to_adjust_history_known,
        "GATE0_POWER_TO_ADJUST_HISTORY",
        "fipa_facts.power_to_adjust_history_known",
        "Power-to-adjust history must be established.",
    )
    require(
        not matter.power_to_adjust_exercised,
        "GATE0_UNSUPPORTED_POWER_TO_ADJUST",
        "fipa_facts.power_to_adjust_exercised",
        "An exercised power to adjust requires unsupported review.",
    )
    require(bool(directives) and all(item.approved for item in directives), "GATE0_DIRECTIVES", "governing_directives", "Governing directives require approved interpretations.")
    require(
        bool(matter.account_ownership)
        and all(
            item.ownership_approved
            and item.owner_matter_id == matter.meta.logical_id
            and item.included_from <= matter.period_through
            and bool(item.authority_reference)
            for item in matter.account_ownership
        ),
        "GATE0_ACCOUNT_OWNERSHIP",
        "account_ownership",
        "Every included account requires approved trust ownership and an inclusion date.",
    )
    require(
        matter.opening_ledger_approved and bool(matter.opening_ledger_reference),
        "GATE0_OPENING_LEDGER",
        "opening_ledger",
        "A previous accounting or approved opening ledger is required.",
    )
    require(matter.liabilities_disclosed, "GATE0_LIABILITIES", "known_noncontingent_liabilities", "Known liabilities must be affirmatively disclosed, including none.")
    require(
        matter.non_accountable_changes_disclosed,
        "GATE0_NON_ACCOUNTABLE_CHANGES",
        "significant_non_accountable_transactions",
        "Significant non-accountable changes must be affirmatively disclosed, including none.",
    )
    require(bool(matter.applicable_law_periods), "GATE0_LAW_PERIOD", "applicable_law_periods", "Applicable effective-dated law coverage is required.")
    return tuple(blockers)


def enforce_gate0(matter: Matter, directives: tuple[GoverningDirective, ...]) -> None:
    blockers = gate0_blockers(matter, directives)
    if blockers:
        raise Gate0Blocked(blockers)
