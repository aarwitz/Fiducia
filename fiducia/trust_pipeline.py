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

from .application import build_durable_bundle, prepare_gate0_context, write_bundle_database
from .domain import DomainValidationError, Gate0Blocked
from .rules import REPORT_PROFILE as IMMUTABLE_REPORT_PROFILE
from .rules import REPORT_PROFILE_SHA256
from .rules import RULE_PACK as IMMUTABLE_RULE_PACK
from .rules import RULE_PACK_SHA256
from .rules import thaw
from .release import PIPELINE_VERSION, RELEASE_STATUS


CENT = Decimal("0.01")
ZERO = Decimal("0.00")


# Public compatibility aliases now point at deeply immutable package objects.
RULE_PACK = IMMUTABLE_RULE_PACK
REPORT_PROFILE = IMMUTABLE_REPORT_PROFILE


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


def allocation(fund: str, value: Decimal) -> dict[str, Any]:
    return {"fund": fund, "amount": value}


def rule_for_kind(kind: str) -> tuple[str, dict[str, Any]] | None:
    matches = [
        (rule_id, definition)
        for rule_id, definition in RULE_PACK["decision_rules"].items()
        if kind in definition["event_kinds"]
    ]
    if not matches:
        return None
    if len(matches) != 1:
        raise TrustBuildError(f"Rule pack has multiple decision definitions for {kind!r}.")
    return matches[0]


def decision_for(
    transaction: dict[str, Any],
    matter: dict[str, Any],
    *,
    all_transactions: list[dict[str, Any]] | None = None,
    opening_assets: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Return a proposed legal allocation and independent schedule projection."""

    kind = transaction["kind"]
    value = decimal(transaction["amount"])
    selected_rule = rule_for_kind(kind)
    rule_id = selected_rule[0] if selected_rule else None
    rule = selected_rule[1] if selected_rule else None
    decision: dict[str, Any] = {
        "decision_id": f"decision-{transaction['transaction_id']}",
        "transaction_id": transaction["transaction_id"],
        "status": "REVIEW_REQUIRED",
        "rule_pack_id": RULE_PACK["rule_pack_id"],
        "rule_pack_sha256": RULE_PACK_SHA256,
        "rule_id": rule_id,
        "effective_date": transaction["effective_date"],
        "facts_used": deepcopy(transaction.get("facts", {})),
        "derived_facts": {},
        "allocations": [],
        "projection": {"schedule": "UNCLASSIFIED", "summary_effect": "none"},
        "authorities": [],
        "rationale": "",
    }

    if rule is None:
        decision["rationale"] = "No immutable rule definition supports this transaction kind."
        return decision

    missing = [key for key in rule["required_facts"] if key not in transaction.get("facts", {})]
    if missing:
        decision["rationale"] = "Missing required rule facts: " + ", ".join(missing) + "."
        return decision

    facts = transaction["facts"]

    def accept(allocations: list[dict[str, Any]], rationale: str) -> None:
        decision["status"] = "AUTO_PROPOSED"
        decision["allocations"] = allocations
        decision["projection"] = thaw(rule["projection"])
        decision["authorities"] = list(rule["authorities"])
        decision["rationale"] = rationale

    if kind == "interest_receipt":
        if not facts["obligation_pays_money"] or not facts["stated_interest"]:
            decision["rationale"] = "The receipt is not proven to be stated interest on an obligation to pay money."
        elif facts["special_obligation_rule_applies"]:
            decision["rationale"] = (
                "A special obligation rule in § 738.406(1) may apply; use the specialized rule branch."
            )
        else:
            accept(
                [allocation("income", value)],
                "Stated interest on an obligation to pay money is income and no § 738.406(1) special rule applies.",
            )
    elif kind == "entity_distribution":
        first_day_value = decimal(facts["first_day_fair_market_value"])
        aggregate = decimal(facts["current_period_aggregate_public_entity_distributions"])
        threshold = (first_day_value * Decimal("0.10")).quantize(CENT)
        opening_asset = next(
            (
                row
                for row in (opening_assets or [])
                if row.get("asset_id") == transaction.get("asset_id")
            ),
            None,
        )
        computed_aggregate = (
            sum(
                (
                    decimal(row["amount"])
                    for row in all_transactions
                    if row.get("kind") == "entity_distribution"
                    and row.get("asset_id") == transaction.get("asset_id")
                ),
                ZERO,
            )
            if all_transactions is not None
            else None
        )
        if opening_asset is not None:
            decision["derived_facts"]["opening_asset_id"] = opening_asset["asset_id"]
            decision["derived_facts"]["opening_estimated_current_value"] = decimal(
                opening_asset["estimated_current_value"]
            )
        if computed_aggregate is not None:
            decision["derived_facts"]["computed_current_period_aggregate"] = computed_aggregate
        if opening_asset is None or computed_aggregate is None:
            decision["rationale"] = (
                "The public-entity threshold must be verified against the opening asset ledger and complete-period activity."
            )
        elif decimal(opening_asset["estimated_current_value"]) != first_day_value:
            decision["rationale"] = (
                "Claimed first-day fair market value does not match the opening asset valuation."
            )
        elif computed_aggregate != aggregate:
            decision["rationale"] = (
                "Claimed aggregate public-entity distributions do not match complete-period transaction activity."
            )
        elif (
            facts["entity_type"] != "public_corporation"
            or not facts["entity_is_listed_on_public_stock_exchange"]
            or not facts["received_in_capacity_as_owner"]
            or facts["property_type"] != "money"
        ):
            decision["rationale"] = "The supported listed-public-entity money-distribution branch is not established."
        elif (
            facts["entity_distribution_reduces_relative_interest"]
            or facts["entity_identified_capital_distribution"]
            or facts["ric_or_reit_capital_gain_distribution"]
        ):
            decision["rationale"] = (
                "A § 738.401(4) principal exception is present and requires a different rule branch."
            )
        elif first_day_value <= ZERO or aggregate < value:
            decision["rationale"] = (
                "Public-entity threshold facts are internally invalid: beginning value must be positive and "
                "aggregate distributions cannot be less than this distribution."
            )
        elif aggregate > threshold:
            decision["rationale"] = (
                "Public-entity distributions exceed 10 percent of first-day fair market value; the statutory "
                "lookback and 3 percent calculation is not implemented."
            )
        else:
            accept(
                [allocation("income", value)],
                "The listed-public-entity money distribution has no § 738.401(4) exception and aggregate "
                "distributions do not exceed 10 percent of first-day fair market value.",
            )
    elif kind == "additional_contribution":
        if (
            facts["contributor_is_individual"]
            and facts["received_during_contributor_lifetime"]
            and not facts["governing_terms_allocate_contribution_to_income"]
            and not facts["allocated_to_income_by_other_chapter_rule"]
        ):
            accept(
                [allocation("principal", value)],
                "The asset was received from an individual during life and no Chapter 738 rule allocates it to income.",
            )
        else:
            decision["rationale"] = "The lifetime-contribution principal predicates are not all established."
    elif kind in {"regular_fiduciary_compensation", "investment_advisory_fee"}:
        if not facts["regular_compensation"] or not facts["income_sufficient"]:
            decision["rationale"] = "The regular-compensation and sufficient-income predicates are not established."
        elif facts["section_738_501_2_determination_exercised"]:
            decision["rationale"] = (
                "A discretionary § 738.501(2) determination was exercised; its approved amount and rationale "
                "require a separate decision branch."
            )
        else:
            income_part = (value / Decimal("2")).quantize(CENT)
            principal_part = value - income_part
            accept(
                [allocation("income", income_part), allocation("principal", principal_part)],
                "One-half of regular fiduciary/advisory compensation is charged to income and the balance to "
                "principal; no § 738.501(2) determination changes the default split.",
            )
    elif kind == "principal_asset_insurance_premium":
        if facts["covers_loss_of_principal_asset"]:
            accept(
                [allocation("income", value)],
                "A premium covering loss of a principal asset is disbursed from income.",
            )
        else:
            decision["rationale"] = "The insurance coverage predicate for § 738.501(4) is not established."
    elif kind == "purchase_asset":
        if facts["purchase_of_principal_asset"] and not facts["special_receipt_rule_applies"]:
            accept(
                [allocation("principal", value)],
                "The purchase changes the form of principal; acquisition cost becomes carrying value.",
            )
        else:
            decision["rationale"] = "The ordinary principal-asset purchase branch is not established."
    elif kind == "sale_asset":
        if "carrying_value_relief" not in transaction:
            decision["rationale"] = "An identified carrying-value relief amount is required for a principal-asset sale."
        elif (
            facts["sale_of_principal_asset"]
            and facts["specific_lot_identified"]
            and not facts["special_receipt_rule_applies"]
        ):
            carrying = decimal(transaction["carrying_value_relief"])
            accept(
                [allocation("principal", value - carrying)],
                "Net sale proceeds remain principal; the difference from identified carrying value is realized "
                "principal gain or loss.",
            )
        else:
            decision["rationale"] = "The ordinary identified-lot principal-asset sale branch is not established."
    elif kind == "beneficiary_distribution":
        fund = facts["source_fund"]
        directives = {item["directive_id"] for item in matter.get("governing_directives", [])}
        if (
            fund in {"income", "principal"}
            and facts["governing_directive_id"] in directives
            and facts["fiduciary_approval_recorded"]
        ):
            accept(
                [allocation(fund, value)],
                "The distribution source is established by the governing directive and recorded fiduciary decision.",
            )
            decision["authorities"] = [
                f"Governing directive {facts['governing_directive_id']}",
                "Fla. Stat. § 738.201(1)",
            ]
        else:
            decision["rationale"] = "Distribution fund, governing authority, or fiduciary approval is not established."
    else:
        decision["rationale"] = "The installed rule definition has no matching decision-engine operation."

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
    check(
        "gate-0-legal-intake",
        True,
        "Typed Gate 0 legal intake and ownership validation passed before accounting decisions were evaluated.",
    )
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
        "**SYNTHETIC DATA — COMPUTATIONALLY VALIDATED RESEARCH FIXTURE — NOT FOR BENEFICIARY DELIVERY OR LEGAL RELIANCE**",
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
            "- No beneficiary limitation or trustee-discharge notice is included.",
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
    generated_at = datetime.now(timezone.utc)
    try:
        gate0 = prepare_gate0_context(
            matter_doc,
            paths,
            refs,
            generated_at,
            REPORT_PROFILE["report_profile_id"],
        )
    except Gate0Blocked as exc:
        raise TrustBuildError(str(exc)) from exc
    except (DomainValidationError, KeyError, TypeError, ValueError) as exc:
        raise TrustBuildError(f"Gate 0 legal intake is invalid: {exc}") from exc

    decisions = [
        decision_for(
            transaction,
            matter,
            all_transactions=transactions,
            opening_assets=opening,
        )
        for transaction in transactions
    ]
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

    rule_pack = thaw(RULE_PACK)
    rule_pack["definition_sha256"] = RULE_PACK_SHA256
    report_profile = thaw(REPORT_PROFILE)
    report_profile["definition_sha256"] = REPORT_PROFILE_SHA256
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
            "generated_at": generated_at.isoformat(),
            "synthetic_data": True,
            "research_fixture_only": True,
            "artifact_status": (
                "COMPUTATIONALLY_VALIDATED_SYNTHETIC_RESEARCH_FIXTURE"
                if validation["status"] == "pass"
                else "BLOCKED_SYNTHETIC_RESEARCH_FIXTURE"
            ),
            "computationally_validated": validation["status"] == "pass",
            "legal_reliance_allowed": False,
            "professional_review_ready": False,
            "release_status": RELEASE_STATUS,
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

    bundle = build_durable_bundle(
        context=gate0,
        docs=docs,
        legacy_events=events,
        legacy_decisions=decisions,
        validation=validation,
        snapshot_sha256=snapshot_sha,
        rule_pack=rule_pack,
        report_profile=report_profile,
        pipeline_version=PIPELINE_VERSION,
        created_at=generated_at,
    )
    database_path = output / "fiducia.sqlite"
    database = write_bundle_database(database_path, bundle)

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
    output_paths.append(database_path)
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
        "computationally_validated": validation["status"] == "pass",
        "professional_review_ready": False,
        "legal_reliance_allowed": False,
        "snapshot_sha256": snapshot_sha,
        "output": str(output),
        "database": {
            "path": str(database_path),
            **database,
        },
        "report": serialized_report,
    }
