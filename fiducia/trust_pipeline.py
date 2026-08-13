"""Auditable Florida trust-accounting pipeline for structured matter data.

This module intentionally separates source facts, canonical postings, legal
allocation decisions, report projections, and rendering.  The bundled rule
pack is a documented engineering implementation for professional review; it
is not represented as legal advice or a substitute for Florida counsel.
"""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any


PIPELINE_VERSION = "0.3.0-trust-synthetic"
CENT = Decimal("0.01")
ZERO = Decimal("0.00")

CHAPTER_738_URL = (
    "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&"
    "URL=0700-0799/0738/0738.html"
)
TRUST_ACCOUNTING_URL = (
    "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&"
    "URL=0700-0799/0736/Sections/0736.08135.html"
)

RULE_PACK: dict[str, Any] = {
    "rule_pack_id": "fl-fipa-trust-common-2025.1-draft",
    "jurisdiction": "FL",
    "matter_types": ["trust", "probate_estate"],
    "event_effective_after": "2025-01-01",
    "authority_as_of": "2026-08-13",
    "professional_status": "DRAFT_PENDING_FLORIDA_COUNSEL_APPROVAL",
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

REPORT_PROFILE: dict[str, Any] = {
    "report_profile_id": "fl-trust-ae-2025.1-draft",
    "matter_type": "trust",
    "presentation": "Summary, opening assets, and Schedules A-E",
    "authority": "Fla. Stat. § 736.08135",
    "final_accounting": False,
    "limitation_notice_included": False,
    "professional_status": "DRAFT_PENDING_FLORIDA_COUNSEL_APPROVAL",
}


class TrustBuildError(ValueError):
    """Raised when a matter cannot be loaded into the canonical pipeline."""


def decimal(value: Any) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value)).quantize(CENT)


def amount(value: Decimal) -> str:
    return f"{value.quantize(CENT):.2f}"


def human_amount(value: str | Decimal) -> str:
    return f"{decimal(value):,.2f}"


def quantity(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return format(value.normalize(), "f")


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=json_default).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def json_default(value: Any) -> str:
    if isinstance(value, Decimal):
        return amount(value)
    raise TypeError(type(value).__name__)


def load_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TrustBuildError(f"Cannot load {path.name}: {exc}") from exc


def source_ref(path: Path, matter_dir: Path, pointer: str) -> dict[str, str]:
    return {
        "relative_path": path.relative_to(matter_dir).as_posix(),
        "sha256": sha256_file(path),
        "record_pointer": pointer,
    }


def require_facts(transaction: dict[str, Any], *keys: str) -> bool:
    facts = transaction.get("facts", {})
    return all(key in facts for key in keys)


def allocation(fund: str, value: Decimal) -> dict[str, Any]:
    return {"fund": fund, "amount": value}


def decision_for(transaction: dict[str, Any], matter: dict[str, Any]) -> dict[str, Any]:
    """Return a proposed legal allocation and independent schedule projection."""

    kind = transaction["kind"]
    value = decimal(transaction["amount"])
    decision: dict[str, Any] = {
        "decision_id": f"decision-{transaction['transaction_id']}",
        "transaction_id": transaction["transaction_id"],
        "status": "AUTO_PROPOSED",
        "rule_pack_id": RULE_PACK["rule_pack_id"],
        "effective_date": transaction["effective_date"],
        "facts_used": deepcopy(transaction.get("facts", {})),
        "allocations": [],
        "projection": {"schedule": "UNCLASSIFIED", "summary_effect": "none"},
        "authorities": [],
        "rationale": "",
    }

    if kind == "interest_receipt" and require_facts(transaction, "obligation_pays_money", "stated_interest"):
        decision["allocations"] = [allocation("income", value)]
        decision["projection"] = {"schedule": "A", "summary_effect": "receipt"}
        decision["authorities"] = ["Fla. Stat. § 738.406(2)"]
        decision["rationale"] = "Stated interest on an obligation to pay money is allocated to income."
    elif kind == "entity_distribution" and require_facts(
        transaction,
        "entity_type",
        "property_type",
        "distribution_character",
        "capital_distribution",
        "exceeds_twenty_percent_asset_threshold",
        "exchange_for_ownership_interest",
        "regulated_investment_company_capital_gain",
    ):
        facts = transaction["facts"]
        ordinary_money = (
            facts["property_type"] == "money"
            and facts["distribution_character"] == "ordinary"
            and not facts["capital_distribution"]
            and not facts["exceeds_twenty_percent_asset_threshold"]
            and not facts["exchange_for_ownership_interest"]
            and not facts["regulated_investment_company_capital_gain"]
        )
        if ordinary_money:
            decision["allocations"] = [allocation("income", value)]
            decision["projection"] = {"schedule": "A", "summary_effect": "receipt"}
            decision["authorities"] = ["Fla. Stat. § 738.401(3)"]
            decision["rationale"] = "An ordinary money distribution from an entity is income when no principal exception applies."
        else:
            decision["status"] = "REVIEW_REQUIRED"
            decision["rationale"] = "Entity distributions require the applicable § 738.401 principal, lookback, and entity-type branch."
    elif kind == "additional_contribution" and require_facts(
        transaction, "contributor_is_individual", "accepted_as_trust_principal"
    ):
        decision["allocations"] = [allocation("principal", value)]
        decision["projection"] = {"schedule": "A", "summary_effect": "receipt"}
        decision["authorities"] = ["Fla. Stat. § 738.404(1)(a)"]
        decision["rationale"] = "An asset received from an individual and not allocated to income is principal."
    elif kind in {"regular_fiduciary_compensation", "investment_advisory_fee"} and require_facts(
        transaction, "regular_compensation", "income_sufficient"
    ):
        income_part = (value / Decimal("2")).quantize(CENT)
        principal_part = value - income_part
        decision["allocations"] = [allocation("income", income_part), allocation("principal", principal_part)]
        decision["projection"] = {"schedule": "B", "summary_effect": "disbursement"}
        decision["authorities"] = ["Fla. Stat. § 738.501(1)(a)", "Fla. Stat. § 738.502(1)(a)"]
        decision["rationale"] = "One-half of regular fiduciary/advisory compensation is charged to income and the balance to principal."
    elif kind == "principal_asset_insurance_premium" and require_facts(transaction, "covers_loss_of_principal_asset"):
        decision["allocations"] = [allocation("income", value)]
        decision["projection"] = {"schedule": "B", "summary_effect": "disbursement"}
        decision["authorities"] = ["Fla. Stat. § 738.501(4)"]
        decision["rationale"] = "A premium covering loss of a principal asset is disbursed from income."
    elif kind == "purchase_asset" and require_facts(transaction, "purchase_of_principal_asset"):
        decision["allocations"] = [allocation("principal", value)]
        decision["projection"] = {"schedule": "D", "summary_effect": "no_gain_or_loss"}
        decision["authorities"] = ["Fla. Stat. §§ 738.102(4), 738.404(2)"]
        decision["rationale"] = "The purchase changes the form of principal; acquisition cost becomes carrying value."
    elif kind == "sale_asset" and require_facts(transaction, "sale_of_principal_asset", "specific_lot_identified"):
        carrying = decimal(transaction.get("carrying_value_relief", "0"))
        gain_or_loss = value - carrying
        decision["allocations"] = [allocation("principal", gain_or_loss)]
        decision["projection"] = {"schedule": "D", "summary_effect": "net_gain_or_loss"}
        decision["authorities"] = ["Fla. Stat. § 738.404(2)"]
        decision["rationale"] = "Net proceeds from sale of a principal asset remain principal; realized gain or loss adjusts principal."
    elif kind == "beneficiary_distribution" and require_facts(
        transaction, "source_fund", "governing_directive_id", "fiduciary_approval_recorded"
    ):
        fund = transaction["facts"]["source_fund"]
        directives = {item["directive_id"] for item in matter.get("governing_directives", [])}
        if fund in {"income", "principal"} and transaction["facts"]["governing_directive_id"] in directives:
            decision["allocations"] = [allocation(fund, value)]
            decision["projection"] = {"schedule": "C", "summary_effect": "distribution"}
            decision["authorities"] = [
                f"Governing directive {transaction['facts']['governing_directive_id']}",
                "Fla. Stat. § 738.201(1)",
            ]
            decision["rationale"] = "The distribution source is established by the governing directive and recorded fiduciary decision."
        else:
            decision["status"] = "REVIEW_REQUIRED"
            decision["rationale"] = "Distribution fund or governing authority is not established."
    else:
        decision["status"] = "REVIEW_REQUIRED"
        decision["rationale"] = "No implemented rule branch has all required factual predicates."

    return decision


def posting(
    ledger_account: str,
    side: str,
    value: Decimal,
    fund: str,
    asset_id: str | None = None,
    quantity_delta: Decimal | None = None,
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "ledger_account": ledger_account,
        "side": side,
        "amount": value,
        "fund": fund,
    }
    if asset_id:
        row["asset_id"] = asset_id
    if quantity_delta is not None:
        row["quantity_delta"] = quantity_delta
    return row


def event_for(
    transaction: dict[str, Any], decision: dict[str, Any], transaction_source: dict[str, str]
) -> dict[str, Any]:
    value = decimal(transaction["amount"])
    kind = transaction["kind"]
    cash_id = "asset-cash-001"
    posts: list[dict[str, Any]] = []

    if decision["status"] == "REVIEW_REQUIRED":
        return {
            "event_id": f"event-{transaction['transaction_id']}",
            "transaction_id": transaction["transaction_id"],
            "effective_date": transaction["effective_date"],
            "kind": kind,
            "description": transaction["description"],
            "evidence": transaction.get("evidence"),
            "source": transaction_source,
            "decision_id": decision["decision_id"],
            "postings": [],
            "review_required": True,
        }

    if kind in {"interest_receipt", "entity_distribution", "additional_contribution"}:
        fund = decision["allocations"][0]["fund"]
        posts = [
            posting("asset:cash", "debit", value, fund, cash_id),
            posting(f"receipt:{kind}", "credit", value, fund),
        ]
    elif kind in {"regular_fiduciary_compensation", "investment_advisory_fee", "principal_asset_insurance_premium"}:
        for part in decision["allocations"]:
            fund, part_value = part["fund"], part["amount"]
            posts.extend(
                [
                    posting(f"expense:{kind}", "debit", part_value, fund),
                    posting("asset:cash", "credit", part_value, fund, cash_id),
                ]
            )
    elif kind == "purchase_asset":
        asset_id = transaction["asset_id"]
        posts = [
            posting(
                f"asset:security:{asset_id}",
                "debit",
                value,
                "principal",
                asset_id,
                Decimal(str(transaction["quantity"])),
            ),
            posting("asset:cash", "credit", value, "principal", cash_id),
        ]
    elif kind == "sale_asset":
        asset_id = transaction["asset_id"]
        carrying = decimal(transaction["carrying_value_relief"])
        gain_or_loss = value - carrying
        posts = [
            posting("asset:cash", "debit", value, "principal", cash_id),
            posting(
                f"asset:security:{asset_id}",
                "credit",
                carrying,
                "principal",
                asset_id,
                -Decimal(str(transaction["quantity"])),
            ),
        ]
        if gain_or_loss >= ZERO:
            posts.append(posting("principal:realized_gain", "credit", gain_or_loss, "principal"))
        else:
            posts.append(posting("principal:realized_loss", "debit", -gain_or_loss, "principal"))
    elif kind == "beneficiary_distribution":
        fund = decision["allocations"][0]["fund"]
        beneficiary = transaction["beneficiary_id"]
        posts = [
            posting(f"distribution:{beneficiary}", "debit", value, fund),
            posting("asset:cash", "credit", value, fund, cash_id),
        ]

    return {
        "event_id": f"event-{transaction['transaction_id']}",
        "transaction_id": transaction["transaction_id"],
        "effective_date": transaction["effective_date"],
        "kind": kind,
        "description": transaction["description"],
        "evidence": transaction.get("evidence"),
        "source": transaction_source,
        "decision_id": decision["decision_id"],
        "postings": posts,
        "review_required": False,
    }


def event_balance(event: dict[str, Any]) -> Decimal:
    debits = sum((row["amount"] for row in event["postings"] if row["side"] == "debit"), ZERO)
    credits = sum((row["amount"] for row in event["postings"] if row["side"] == "credit"), ZERO)
    return (debits - credits).quantize(CENT)


def roll_assets(opening: list[dict[str, Any]], events: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    state: dict[str, dict[str, Any]] = {}
    for row in opening:
        state[row["asset_id"]] = {
            "asset_id": row["asset_id"],
            "description": row["description"],
            "account_id": row["account_id"],
            "carrying_value": decimal(row["carrying_value"]),
            "quantity": Decimal(str(row["quantity"])) if row.get("quantity") is not None else None,
        }
    for event in events:
        for post in event["postings"]:
            asset_id = post.get("asset_id")
            if not asset_id:
                continue
            if asset_id not in state:
                state[asset_id] = {
                    "asset_id": asset_id,
                    "description": event["description"],
                    "account_id": "account-custody-001",
                    "carrying_value": ZERO,
                    "quantity": ZERO if "quantity_delta" in post else None,
                }
            sign = Decimal("1") if post["side"] == "debit" else Decimal("-1")
            state[asset_id]["carrying_value"] += sign * post["amount"]
            if "quantity_delta" in post:
                current = state[asset_id]["quantity"] or ZERO
                state[asset_id]["quantity"] = current + post["quantity_delta"]
    return state


def split_totals(rows: list[dict[str, Any]]) -> dict[str, Decimal]:
    return {
        "income": sum((decimal(row["income"]) for row in rows), ZERO),
        "principal": sum((decimal(row["principal"]) for row in rows), ZERO),
    }


def schedule_row(transaction: dict[str, Any], decision: dict[str, Any], source: dict[str, str]) -> dict[str, Any]:
    by_fund = {"income": ZERO, "principal": ZERO}
    for item in decision["allocations"]:
        by_fund[item["fund"]] += item["amount"]
    return {
        "transaction_id": transaction["transaction_id"],
        "date": transaction["effective_date"],
        "description": transaction["description"],
        "income": by_fund["income"],
        "principal": by_fund["principal"],
        "decision_id": decision["decision_id"],
        "source": source,
    }


def build_schedules(
    transactions: list[dict[str, Any]],
    decisions: list[dict[str, Any]],
    opening: list[dict[str, Any]],
    valuations: list[dict[str, Any]],
    asset_state: dict[str, dict[str, Any]],
    source_refs: dict[str, dict[str, str]],
) -> dict[str, Any]:
    decision_by_tx = {row["transaction_id"]: row for row in decisions}
    schedules: dict[str, list[dict[str, Any]]] = {key: [] for key in "ABCD"}
    for index, transaction in enumerate(transactions):
        decision = decision_by_tx[transaction["transaction_id"]]
        schedule = decision["projection"]["schedule"]
        row_source = dict(source_refs["transactions"])
        row_source["record_pointer"] = f"/transactions/{index}"
        if schedule in {"A", "B", "C"}:
            schedules[schedule].append(schedule_row(transaction, decision, row_source))
        elif schedule == "D":
            base = {
                "transaction_id": transaction["transaction_id"],
                "date": transaction["effective_date"],
                "description": transaction["description"],
                "asset_id": transaction["asset_id"],
                "quantity": transaction.get("quantity"),
                "decision_id": decision["decision_id"],
                "source": row_source,
            }
            if transaction["kind"] == "purchase_asset":
                base.update(
                    {
                        "transaction_type": "purchase",
                        "gross_amount": decimal(transaction["gross_amount"]),
                        "fees": decimal(transaction["fees"]),
                        "net_proceeds_or_total_paid": decimal(transaction["amount"]),
                        "carrying_value_relief": ZERO,
                        "net_gain": ZERO,
                        "net_loss": ZERO,
                    }
                )
            else:
                net = decimal(transaction["amount"])
                carrying = decimal(transaction["carrying_value_relief"])
                gain = net - carrying
                base.update(
                    {
                        "transaction_type": "sale",
                        "gross_amount": decimal(transaction["gross_amount"]),
                        "fees": decimal(transaction["fees"]),
                        "net_proceeds_or_total_paid": net,
                        "carrying_value_relief": carrying,
                        "net_gain": max(gain, ZERO),
                        "net_loss": max(-gain, ZERO),
                    }
                )
            schedules["D"].append(base)

    opening_rows = []
    for index, row in enumerate(opening):
        row_source = dict(source_refs["opening"])
        row_source["record_pointer"] = f"/assets/{index}"
        opening_rows.append(
            {
                "asset_id": row["asset_id"],
                "description": row["description"],
                "quantity": row.get("quantity"),
                "carrying_value": decimal(row["carrying_value"]),
                "estimated_current_value": decimal(row["estimated_current_value"]),
                "value_source": row["value_source"],
                "source": row_source,
            }
        )

    closing_rows = []
    for index, row in enumerate(valuations):
        state = asset_state.get(row["asset_id"], {"carrying_value": ZERO, "quantity": None})
        row_source = dict(source_refs["valuations"])
        row_source["record_pointer"] = f"/valuations/{index}"
        closing_rows.append(
            {
                "asset_id": row["asset_id"],
                "description": row["description"],
                "quantity": quantity(state["quantity"]),
                "carrying_value": state["carrying_value"],
                "estimated_current_value": decimal(row["estimated_current_value"]),
                "valuation_source": row["valuation_source"],
                "source": row_source,
            }
        )
    schedules["E"] = closing_rows
    schedules["opening_assets"] = opening_rows
    return schedules


def build_summary(schedules: dict[str, Any]) -> dict[str, Any]:
    opening_principal = sum((row["carrying_value"] for row in schedules["opening_assets"]), ZERO)
    totals_a, totals_b, totals_c = (split_totals(schedules[key]) for key in "ABC")
    net_gain = sum((row["net_gain"] - row["net_loss"] for row in schedules["D"]), ZERO)
    ending_income = totals_a["income"] - totals_b["income"] - totals_c["income"]
    ending_principal = opening_principal + totals_a["principal"] - totals_b["principal"] - totals_c["principal"] + net_gain
    ending_carrying = sum((row["carrying_value"] for row in schedules["E"]), ZERO)
    ending_current = sum((row["estimated_current_value"] for row in schedules["E"]), ZERO)
    return {
        "starting_balance": {"income": ZERO, "principal": opening_principal, "total": opening_principal},
        "receipts_schedule_a": {**totals_a, "total": totals_a["income"] + totals_a["principal"]},
        "disbursements_schedule_b": {**totals_b, "total": totals_b["income"] + totals_b["principal"]},
        "distributions_schedule_c": {**totals_c, "total": totals_c["income"] + totals_c["principal"]},
        "capital_schedule_d": {"income": ZERO, "principal": net_gain, "total": net_gain},
        "ending_balance": {"income": ending_income, "principal": ending_principal, "total": ending_income + ending_principal},
        "schedule_e_carrying_value": ending_carrying,
        "schedule_e_estimated_current_value": ending_current,
    }


def validate(
    matter_doc: dict[str, Any],
    transactions: list[dict[str, Any]],
    decisions: list[dict[str, Any]],
    events: list[dict[str, Any]],
    schedules: dict[str, Any],
    summary: dict[str, Any],
    valuations: list[dict[str, Any]],
    asset_state: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def check(check_id: str, passed: bool, detail: str, blocking: bool = True) -> None:
        checks.append(
            {
                "check_id": check_id,
                "status": "pass" if passed else "fail",
                "blocking": blocking,
                "detail": detail,
            }
        )

    matter = matter_doc.get("matter", {})
    check("synthetic-marker", matter_doc.get("synthetic_data") is True, "Matter must be unmistakably marked synthetic.")
    check(
        "trust-matter-facts",
        matter.get("matter_type") == "trust"
        and matter.get("jurisdiction") == "FL"
        and bool(matter.get("name"))
        and bool(matter.get("trustee")),
        "Florida trust identity and trustee must be present.",
    )
    check(
        "statutory-disclosures-modeled",
        "known_noncontingent_liabilities" in matter and "significant_non_accountable_transactions" in matter,
        "Known liabilities and significant non-accountable transactions must be affirmatively disclosed, even when none.",
    )
    period = matter.get("accounting_period", {})
    period_start = date.fromisoformat(period["from"])
    period_end = date.fromisoformat(period["through"])
    event_dates = [date.fromisoformat(row["effective_date"]) for row in transactions]
    check(
        "event-date-rule-selection",
        all(period_start <= item <= period_end and item > date(2025, 1, 1) for item in event_dates),
        "Every synthetic event must be within the report period and inside the post-January 1, 2025 rule pack.",
    )
    ids = [row["transaction_id"] for row in transactions]
    check("unique-transaction-ids", len(ids) == len(set(ids)), "Transaction IDs must be unique.")
    check(
        "evidence-present",
        all(bool(row.get("evidence")) for row in transactions),
        "Every transaction must identify evidence.",
    )
    review_ids = [row["transaction_id"] for row in decisions if row["status"] == "REVIEW_REQUIRED"]
    check("allocation-completeness", not review_ids, f"Review-required allocations: {review_ids or 'none'}.")
    unbalanced = [row["event_id"] for row in events if event_balance(row) != ZERO]
    check("double-entry-balance", not unbalanced, f"Unbalanced canonical events: {unbalanced or 'none'}.")
    empty_posts = [row["event_id"] for row in events if not row["postings"]]
    check("posting-completeness", not empty_posts, f"Events without postings: {empty_posts or 'none'}.")
    scheduled_ids = {
        row["transaction_id"] for key in "ABCD" for row in schedules[key]
    }
    check(
        "schedule-completeness",
        scheduled_ids == set(ids),
        "Every transaction must appear exactly once in Schedules A-D.",
    )
    duplicate_schedule_count = sum(len(schedules[key]) for key in "ABCD")
    check(
        "schedule-no-duplicates",
        duplicate_schedule_count == len(ids),
        "A transaction may not be projected into multiple transaction schedules.",
    )
    valuation_by_asset = {row["asset_id"]: row for row in valuations}
    state_ids = {key for key, row in asset_state.items() if row["carrying_value"] != ZERO}
    check(
        "ending-valuation-completeness",
        state_ids == set(valuation_by_asset),
        "Every ending asset must have one closing valuation and no extra valuation may appear.",
    )
    carrying_mismatches = []
    quantity_mismatches = []
    for asset_id, valuation in valuation_by_asset.items():
        state = asset_state.get(asset_id)
        if state is None or state["carrying_value"] != decimal(valuation["expected_carrying_value"]):
            carrying_mismatches.append(asset_id)
        expected_quantity = valuation.get("quantity")
        if expected_quantity is not None and (state is None or state["quantity"] != Decimal(str(expected_quantity))):
            quantity_mismatches.append(asset_id)
    check("carrying-value-roll-forward", not carrying_mismatches, f"Carrying-value mismatches: {carrying_mismatches or 'none'}.")
    check("position-roll-forward", not quantity_mismatches, f"Quantity mismatches: {quantity_mismatches or 'none'}.")
    check(
        "summary-to-schedule-e",
        summary["ending_balance"]["total"] == summary["schedule_e_carrying_value"],
        "Summary ending balance must equal Schedule E carrying value.",
    )
    check(
        "income-distribution-roll-forward",
        summary["ending_balance"]["income"] == ZERO,
        "Synthetic mandatory net income is fully distributed by period end.",
    )
    check(
        "current-value-isolation",
        summary["schedule_e_estimated_current_value"] != summary["schedule_e_carrying_value"]
        and summary["ending_balance"]["total"] == summary["schedule_e_carrying_value"],
        "Estimated current value must be disclosed without entering the carrying-value roll-forward.",
    )
    blocking_failures = [row for row in checks if row["blocking"] and row["status"] == "fail"]
    return {
        "status": "pass" if not blocking_failures else "blocked",
        "checks": checks,
        "blocking_failure_count": len(blocking_failures),
        "review_required_transaction_ids": review_ids,
    }


def serialize(value: Any) -> Any:
    if isinstance(value, Decimal):
        return amount(value)
    if isinstance(value, dict):
        return {key: serialize(item) for key, item in value.items()}
    if isinstance(value, list):
        return [serialize(item) for item in value]
    return value


def markdown_report(report: dict[str, Any]) -> str:
    matter = report["matter"]
    summary = report["summary"]
    schedules = report["schedules"]
    lines = [
        "# Florida Trust Accounting — Synthetic Draft",
        "",
        "**SYNTHETIC DATA — DRAFT FOR PROFESSIONAL REVIEW — NOT FOR BENEFICIARY DELIVERY OR LEGAL RELIANCE**",
        "",
        f"**Trust:** {matter['name']}  ",
        f"**Trustee:** {matter['trustee']['display_name']}  ",
        f"**Period:** {matter['accounting_period']['from']} through {matter['accounting_period']['through']}  ",
        f"**Accounting:** {matter['accounting_kind'].title()}  ",
        "",
        "This report is structured to disclose the trust's transactions, realized gains and losses, income/principal allocations, and ending assets with separate carrying and estimated current values.",
        "",
        "## Summary",
        "",
        "| Item | Income | Principal | Total |",
        "|---|---:|---:|---:|",
    ]
    summary_rows = [
        ("Starting balance", "starting_balance"),
        ("Receipts — Schedule A", "receipts_schedule_a"),
        ("Disbursements — Schedule B", "disbursements_schedule_b"),
        ("Distributions — Schedule C", "distributions_schedule_c"),
        ("Net capital gain/(loss) — Schedule D", "capital_schedule_d"),
        ("Ending balance at carrying value", "ending_balance"),
    ]
    for label, key in summary_rows:
        row = summary[key]
        lines.append(
            f"| {label} | ${human_amount(row['income'])} | ${human_amount(row['principal'])} | ${human_amount(row['total'])} |"
        )
    lines.extend(
        [
            "",
            f"Schedule E estimated current value: **${human_amount(summary['schedule_e_estimated_current_value'])}**  ",
            f"Schedule E carrying value: **${human_amount(summary['schedule_e_carrying_value'])}**",
            "",
            "## Opening Assets",
            "",
            "| Asset | Quantity | Estimated Current Value | Carrying Value |",
            "|---|---:|---:|---:|",
        ]
    )
    for row in schedules["opening_assets"]:
        lines.append(
            f"| {row['description']} | {row.get('quantity') or '—'} | ${human_amount(row['estimated_current_value'])} | ${human_amount(row['carrying_value'])} |"
        )
    names = {"A": "Receipts", "B": "Disbursements", "C": "Distributions"}
    for key in "ABC":
        lines.extend(
            [
                "",
                f"## Schedule {key} — {names[key]}",
                "",
                "| Date | Description | Income | Principal |",
                "|---|---|---:|---:|",
            ]
        )
        for row in schedules[key]:
            lines.append(
                f"| {row['date']} | {row['description']} | ${human_amount(row['income'])} | ${human_amount(row['principal'])} |"
            )
    lines.extend(
        [
            "",
            "## Schedule D — Capital Transactions and Adjustments",
            "",
            "| Date | Description | Type | Gross | Fees | Net Proceeds/Total Paid | Carrying Value Relieved | Net Gain | Net Loss |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in schedules["D"]:
        lines.append(
            f"| {row['date']} | {row['description']} | {row['transaction_type']} | ${human_amount(row['gross_amount'])} | "
            f"${human_amount(row['fees'])} | ${human_amount(row['net_proceeds_or_total_paid'])} | "
            f"${human_amount(row['carrying_value_relief'])} | ${human_amount(row['net_gain'])} | ${human_amount(row['net_loss'])} |"
        )
    lines.extend(
        [
            "",
            "## Schedule E — Assets on Hand",
            "",
            "| Asset | Quantity | Estimated Current Value | Carrying Value | Valuation Source |",
            "|---|---:|---:|---:|---|",
        ]
    )
    for row in schedules["E"]:
        lines.append(
            f"| {row['description']} | {row.get('quantity') or '—'} | ${human_amount(row['estimated_current_value'])} | "
            f"${human_amount(row['carrying_value'])} | {row['valuation_source']} |"
        )
    liabilities = matter["known_noncontingent_liabilities"]
    changes = matter["significant_non_accountable_transactions"]
    lines.extend(
        [
            "",
            "## Required Disclosures and Status",
            "",
            f"- Known noncontingent liabilities: {'None' if not liabilities else liabilities}",
            f"- Significant non-accountable transactions: {'None' if not changes else changes}",
            "- This is an annual, not final, accounting; no final plan of distribution is required by this synthetic profile.",
            "- No § 736.1008 limitation notice is included.",
            f"- Computational validation: **{report['validation']['status'].upper()}**.",
            f"- Rule pack: `{report['metadata']['rule_pack']['rule_pack_id']}`.",
            f"- Snapshot SHA-256: `{report['metadata']['snapshot_sha256']}`.",
            "- Legal release remains blocked pending independent Florida-counsel approval of the rule pack and report language.",
        ]
    )
    return "\n".join(lines) + "\n"


def build_trust_matter(matter_dir: Path, output: Path | None = None) -> dict[str, Any]:
    matter_dir = matter_dir.resolve()
    paths = {
        "matter": matter_dir / "matter.json",
        "opening": matter_dir / "opening_assets.json",
        "transactions": matter_dir / "transactions.json",
        "valuations": matter_dir / "closing_valuations.json",
    }
    missing = [path.name for path in paths.values() if not path.is_file()]
    if missing:
        raise TrustBuildError(f"Missing required matter files: {', '.join(missing)}")

    docs = {key: load_json(path) for key, path in paths.items()}
    matter_doc = docs["matter"]
    matter = matter_doc.get("matter", {})
    if matter.get("matter_type") != "trust":
        raise TrustBuildError("This pipeline requires matter_type='trust'.")
    opening = docs["opening"].get("assets", [])
    transactions = docs["transactions"].get("transactions", [])
    valuations = docs["valuations"].get("valuations", [])
    refs = {
        key: source_ref(path, matter_dir, "/")
        for key, path in paths.items()
    }

    decisions = [decision_for(transaction, matter) for transaction in transactions]
    events = []
    for index, (transaction, decision) in enumerate(zip(transactions, decisions)):
        ref = dict(refs["transactions"])
        ref["record_pointer"] = f"/transactions/{index}"
        events.append(event_for(transaction, decision, ref))
    asset_state = roll_assets(opening, events)
    schedules = build_schedules(transactions, decisions, opening, valuations, asset_state, refs)
    summary = build_summary(schedules)
    validation = validate(
        matter_doc, transactions, decisions, events, schedules, summary, valuations, asset_state
    )

    rule_pack = deepcopy(RULE_PACK)
    rule_pack["definition_sha256"] = sha256_bytes(canonical_bytes(RULE_PACK))
    report_profile = deepcopy(REPORT_PROFILE)
    report_profile["definition_sha256"] = sha256_bytes(canonical_bytes(REPORT_PROFILE))
    snapshot_payload = {
        "source_hashes": {key: ref["sha256"] for key, ref in refs.items()},
        "matter": matter,
        "events": events,
        "decisions": decisions,
        "schedules": schedules,
        "summary": summary,
        "validation": validation,
        "rule_pack": rule_pack,
        "report_profile": report_profile,
        "pipeline_version": PIPELINE_VERSION,
    }
    snapshot_sha = sha256_bytes(canonical_bytes(snapshot_payload))
    report = {
        "metadata": {
            "pipeline_version": PIPELINE_VERSION,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "synthetic_data": True,
            "draft_for_professional_review": True,
            "legal_reliance_allowed": False,
            "professional_review_ready": validation["status"] == "pass",
            "release_status": "BLOCKED_PENDING_FLORIDA_COUNSEL_RULE_PACK_APPROVAL",
            "rule_pack": rule_pack,
            "report_profile": report_profile,
            "snapshot_sha256": snapshot_sha,
        },
        "matter": matter,
        "summary": summary,
        "schedules": schedules,
        "validation": validation,
    }
    serialized_report = serialize(report)
    serialized_events = serialize(events)
    serialized_decisions = serialize(decisions)
    serialized_validation = serialize(validation)

    output = (output or matter_dir / "Output").resolve()
    output.mkdir(parents=True, exist_ok=True)

    def write_json(name: str, value: Any) -> Path:
        path = output / name
        path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return path

    output_paths = [
        write_json("canonical-ledger.json", {"events": serialized_events}),
        write_json("allocation-decisions.json", {"decisions": serialized_decisions}),
        write_json("validation.json", serialized_validation),
        write_json("florida-trust-accounting.json", serialized_report),
    ]
    markdown_path = output / "florida-trust-accounting.md"
    markdown_path.write_text(markdown_report(serialized_report), encoding="utf-8")
    output_paths.append(markdown_path)
    audit = {
        "pipeline_version": PIPELINE_VERSION,
        "snapshot_sha256": snapshot_sha,
        "source_files": [
            {"relative_path": ref["relative_path"], "sha256": ref["sha256"]}
            for ref in refs.values()
        ],
        "rule_pack": rule_pack,
        "report_profile": report_profile,
        "generated_outputs": [
            {
                "relative_path": path.relative_to(output).as_posix(),
                "sha256": sha256_file(path),
            }
            for path in output_paths
        ],
    }
    write_json("audit-manifest.json", audit)
    return {
        "status": validation["status"],
        "event_count": len(events),
        "decision_count": len(decisions),
        "review_required_count": len(validation["review_required_transaction_ids"]),
        "professional_review_ready": validation["status"] == "pass",
        "legal_reliance_allowed": False,
        "snapshot_sha256": snapshot_sha,
        "output": str(output),
        "report": serialized_report,
    }
