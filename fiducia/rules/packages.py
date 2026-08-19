"""Immutable, effective-dated draft rule and report packages.

These packages encode engineering behavior only. Their explicit professional
status keeps computational test results separate from Florida-counsel review.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any


class FrozenDict(dict[str, Any]):
    """A JSON-serializable mapping that rejects all in-place mutation."""

    def _immutable(self, *args: Any, **kwargs: Any) -> None:
        raise TypeError("Versioned packages are immutable; install a new package version instead.")

    __setitem__ = _immutable
    __delitem__ = _immutable
    clear = _immutable
    pop = _immutable
    popitem = _immutable
    setdefault = _immutable
    update = _immutable

    def __copy__(self) -> "FrozenDict":
        return self

    def __deepcopy__(self, memo: dict[int, Any]) -> "FrozenDict":
        return self


def freeze(value: Any) -> Any:
    if isinstance(value, dict):
        return FrozenDict({key: freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(freeze(item) for item in value)
    return value


def thaw(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: thaw(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [thaw(item) for item in value]
    return value


CHAPTER_738_URL = (
    "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&"
    "URL=0700-0799/0738/0738.html"
)
TRUST_ACCOUNTING_URL = (
    "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&"
    "URL=0700-0799/0736/Sections/0736.08135.html"
)


DECISION_RULES = {
    "fl-738.406-2-stated-interest": {
        "event_kinds": ["interest_receipt"],
        "required_facts": [
            "obligation_pays_money",
            "stated_interest",
            "special_obligation_rule_applies",
        ],
        "operation": "allocate_all_to_income",
        "projection": {"schedule": "A", "summary_effect": "receipt"},
        "authorities": ["Fla. Stat. § 738.406(1)-(2)"],
        "supported_predicate": (
            "obligation_pays_money=true; stated_interest=true; "
            "special_obligation_rule_applies=false"
        ),
    },
    "fl-738.401-public-entity-below-threshold": {
        "event_kinds": ["entity_distribution"],
        "required_facts": [
            "entity_type",
            "entity_is_listed_on_public_stock_exchange",
            "received_in_capacity_as_owner",
            "property_type",
            "entity_distribution_reduces_relative_interest",
            "entity_identified_capital_distribution",
            "ric_or_reit_capital_gain_distribution",
            "first_day_fair_market_value",
            "current_period_aggregate_public_entity_distributions",
        ],
        "operation": "public_entity_distribution_below_ten_percent_to_income",
        "projection": {"schedule": "A", "summary_effect": "receipt"},
        "authorities": [
            "Fla. Stat. § 738.401(3)(a)",
            "Fla. Stat. § 738.401(4)(b)-(d)",
            "Fla. Stat. § 738.401(11)",
        ],
        "supported_predicate": (
            "listed public entity; owner distribution of money; no paragraph (4)(b)-(d) "
            "principal exception; aggregate distributions are not greater than 10 percent "
            "of first-day fair market value"
        ),
        "unsupported_when": (
            "the 10 percent threshold is exceeded because the statutory lookback and "
            "3 percent income restoration calculation is not implemented"
        ),
    },
    "fl-738.404-1a-lifetime-contribution": {
        "event_kinds": ["additional_contribution"],
        "required_facts": [
            "contributor_is_individual",
            "received_during_contributor_lifetime",
            "governing_terms_allocate_contribution_to_income",
            "allocated_to_income_by_other_chapter_rule",
        ],
        "operation": "allocate_all_to_principal",
        "projection": {"schedule": "A", "summary_effect": "receipt"},
        "authorities": ["Fla. Stat. § 738.404(1)(a)"],
        "supported_predicate": (
            "asset received from an individual during life and not allocated to income "
            "by the governing terms or another Chapter 738 rule"
        ),
    },
    "fl-738.501-1a-regular-compensation": {
        "event_kinds": ["regular_fiduciary_compensation", "investment_advisory_fee"],
        "required_facts": [
            "regular_compensation",
            "income_sufficient",
            "section_738_501_2_determination_exercised",
        ],
        "operation": "split_half_income_half_principal",
        "projection": {"schedule": "B", "summary_effect": "disbursement"},
        "authorities": [
            "Fla. Stat. § 738.501(1)(a)-(2)",
            "Fla. Stat. § 738.502(1)(a)",
        ],
        "supported_predicate": (
            "regular compensation; income is sufficient; no discretionary determination "
            "under § 738.501(2) changes the default split"
        ),
    },
    "fl-738.501-4-principal-asset-insurance": {
        "event_kinds": ["principal_asset_insurance_premium"],
        "required_facts": ["covers_loss_of_principal_asset"],
        "operation": "allocate_all_to_income",
        "projection": {"schedule": "B", "summary_effect": "disbursement"},
        "authorities": ["Fla. Stat. § 738.501(4)"],
        "supported_predicate": "premium covers loss of a principal asset",
    },
    "fl-738.404-2-principal-asset-purchase": {
        "event_kinds": ["purchase_asset"],
        "required_facts": [
            "purchase_of_principal_asset",
            "special_receipt_rule_applies",
        ],
        "operation": "principal_change_in_form_purchase",
        "projection": {"schedule": "D", "summary_effect": "no_gain_or_loss"},
        "authorities": ["Fla. Stat. §§ 738.102(4), 738.404(2)"],
        "supported_predicate": (
            "purchase changes the form of principal and no special rule in §§ 738.401-.416 applies"
        ),
    },
    "fl-738.404-2-principal-asset-sale": {
        "event_kinds": ["sale_asset"],
        "required_facts": [
            "sale_of_principal_asset",
            "specific_lot_identified",
            "special_receipt_rule_applies",
        ],
        "operation": "principal_sale_gain_or_loss",
        "projection": {"schedule": "D", "summary_effect": "net_gain_or_loss"},
        "authorities": ["Fla. Stat. § 738.404(2)"],
        "supported_predicate": (
            "sale of an identified principal lot and no special rule in §§ 738.401-.416 applies"
        ),
    },
    "fl-terms-beneficiary-distribution": {
        "event_kinds": ["beneficiary_distribution"],
        "required_facts": [
            "source_fund",
            "governing_directive_id",
            "fiduciary_approval_recorded",
        ],
        "operation": "allocate_distribution_by_approved_governing_directive",
        "projection": {"schedule": "C", "summary_effect": "distribution"},
        "authorities": ["Governing directive", "Fla. Stat. § 738.201(1)"],
        "supported_predicate": (
            "income or principal source is established by an approved governing directive "
            "and a recorded fiduciary decision"
        ),
    },
}


RULE_PACK = freeze(
    {
        "rule_pack_id": "fl-fipa-trust-2025.2-research-draft",
        "semantic_version": "2025.2.0-research-draft",
        "jurisdiction": "FL",
        "matter_types": ["trust"],
        "effective_from": "2025-01-02",
        "effective_through": None,
        "event_effective_after": "2025-01-01",
        "authority_as_of": "2026-08-17",
        "publisher": "Florida Legislature",
        "professional_status": "RESEARCH_DRAFT_NOT_COUNSEL_APPROVED",
        "decision_engine_version": "fl-trust-decision-table-1.0.0",
        "decision_rules": DECISION_RULES,
        "authorities": [
            {
                "citation": "Fla. Stat. ch. 738",
                "url": CHAPTER_738_URL,
                "purpose": "income/principal allocation and effective-date rules",
            },
            {
                "citation": "Fla. Stat. § 736.08135",
                "url": TRUST_ACCOUNTING_URL,
                "purpose": "Florida trust-accounting content requirements",
            },
        ],
    }
)


REPORT_PROFILE = freeze(
    {
        "report_profile_id": "fl-trust-ae-2025.2-research-draft",
        "semantic_version": "2025.2.0-research-draft",
        "jurisdiction": "FL",
        "matter_type": "trust",
        "effective_from": "2025-01-01",
        "effective_through": None,
        "presentation": "Summary, opening assets, and Schedules A-E",
        "presentation_basis": (
            "Fiducia-selected familiar fiduciary-accounting format; not a statutory Florida trust form"
        ),
        "authority": "Fla. Stat. § 736.08135",
        "authorities": [
            "Fla. Stat. §§ 736.0813, 736.08135",
            "Fla. Stat. § 736.1008 (separate conditional workflow; not included)",
            "Ch. 2026-54 / Fla. Stat. § 736.10081 (separate conditional workflow; not included)",
        ],
        "final_accounting": False,
        "limitation_notice_included": False,
        "notice_workflows_supported": [],
        "required_sections": ["summary", "opening_assets", "A", "B", "C", "D", "E"],
        "prohibited_sections": [
            "probate_caption",
            "probate_verification",
            "section_736_1008_notice",
            "section_736_10081_discharge_notice",
        ],
        "professional_status": "RESEARCH_DRAFT_NOT_COUNSEL_APPROVED",
    }
)


def package_sha256(value: Any) -> str:
    """Hash the complete immutable package, including executable decision definitions."""

    payload = json.dumps(thaw(value), sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


RULE_PACK_SHA256 = package_sha256(RULE_PACK)
REPORT_PROFILE_SHA256 = package_sha256(REPORT_PROFILE)
