from __future__ import annotations

import hashlib, json, re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pdfplumber

PIPELINE_VERSION = "0.2.0-research"
RULESET = {
    "jurisdiction": "FL",
    "matter_type": "probate_estate",
    "rule": "Fla. Prob. R. 5.346 and Appendix A",
    "chapter": "Fla. Stat. ch. 738 (Florida Uniform Fiduciary Income and Principal Act)",
    "chapter_effective_for_events_on_or_after": "2025-01-01",
    "version": "fl-probate-research-2026-08-13",
    "authoritative_sources_as_of": "2026-08-13",
}
COMPLIANCE = {
    "court_ready": False,
    "professional_reliance_allowed": False,
    "chapter_738_allocation_engine_applied": False,
    "transaction_level_itemization_complete": False,
    "inventory_and_carrying_values_verified": False,
    "account_ownership_verified": False,
    "status": "BLOCKED_RESEARCH_ONLY",
}


def money(value: str) -> Decimal:
    value = value.replace("$", "").replace(",", "").strip()
    if value.startswith("(") and value.endswith(")"):
        value = "-" + value[1:-1]
    return Decimal(value)


def amount(value: Decimal) -> str:
    return f"{value.quantize(Decimal('0.01')):.2f}"


@dataclass(frozen=True)
class SourceRef:
    relative_path: str
    sha256: str
    page: int
    parser: str


@dataclass(frozen=True)
class Statement:
    account_id: str
    account_type: str
    period_start: str
    period_end: str
    opening: Decimal
    ending: Decimal
    components: tuple[tuple[str, Decimal, str, str, bool], ...]
    source: SourceRef


def pages(path: Path) -> list[str]:
    with pdfplumber.open(path) as pdf:
        return [page.extract_text() or "" for page in pdf.pages]


def first_page(path: Path) -> str:
    with pdfplumber.open(path) as pdf:
        return pdf.pages[0].extract_text() or ""


def match(text: str, pattern: str, label: str) -> re.Match[str]:
    found = re.search(pattern, text, re.I)
    if not found:
        raise ValueError(f"{label} not found")
    return found


def source(path: Path, estate: Path, page: int, parser: str) -> SourceRef:
    return SourceRef(str(path.relative_to(estate)), hashlib.sha256(path.read_bytes()).hexdigest(), page, parser)


def parse_bank(path: Path, estate: Path) -> Statement:
    text_pages = pages(path)
    page_no, text = next((i + 1, p) for i, p in enumerate(text_pages) if "Statement period activity summary" in p)
    compact = re.sub(r"\s+", "", text)
    end_heading = match(text, r"([A-Z][a-z]+)\s+(\d{1,2}),\s+(\d{4})", "statement date")
    end = datetime.strptime(" ".join(end_heading.groups()), "%B %d %Y").date()
    balance_matches = re.findall(r"Balance\s+on\s+(\d{1,2}/\d{1,2})\s+\$?([\d,]+\.\d{2})", text, re.I)
    if len(balance_matches) < 2:
        raise ValueError("opening/ending balances not found")
    opening_date, opening_value = balance_matches[0]
    opening = money(opening_value)
    additions = money(match(compact, r"Deposits/Additions([\d,]+\.\d{2})", "additions").group(1))
    withdrawals = -money(match(compact, r"Withdrawals/Subtractions-([\d,]+\.\d{2})", "withdrawals").group(1))
    ending = money(balance_matches[-1][1])
    raw_account = match(compact, r"Accountnumber:(\d+)", "account number").group(1)
    account = f"bank-{raw_account[-4:]}"
    start_month, start_day = map(int, opening_date.split("/"))
    start = end.replace(month=start_month, day=start_day)
    return Statement(account, "bank", start.isoformat(), end.isoformat(), opening, ending, (
        ("Deposits/additions - monthly aggregate", additions, "UNCLASSIFIED", "receipt_pending_detail", True),
        ("Withdrawals/subtractions - monthly aggregate", withdrawals, "UNCLASSIFIED", "disbursement_pending_detail", True),
    ), source(path, estate, page_no, "wells_fargo_summary_v1"))


def parse_brokerage(path: Path, estate: Path) -> Statement:
    text = first_page(path)
    compact = re.sub(r"\s+", "", text)
    period = match(compact, r"([A-Z][a-z]+)(\d{1,2})-(\d{1,2}),(\d{4})", "statement period")
    month, day1, day2, year = period.groups()
    start = datetime.strptime(f"{month} {day1} {year}", "%B %d %Y").date()
    end = datetime.strptime(f"{month} {day2} {year}", "%B %d %Y").date()
    opening = money(match(compact, r"BeginningAccountValue\$([\d,]+\.\d{2})", "opening value").group(1))
    ending = money(match(compact, r"EndingAccountValue\$([\d,]+\.\d{2})", "ending value").group(1))
    values = []
    specs = [
        (r"Deposits(-?[\d,]+\.\d{2})", "Brokerage deposits", "D", "capital_transaction_pending_detail"),
        (r"Withdrawals(-?[\d,]+\.\d{2})", "Brokerage withdrawals", "D", "capital_transaction_pending_detail"),
        (r"DividendsandInterest(-?[\d,]+\.\d{2})", "Dividends and interest - statement aggregate", "UNCLASSIFIED", "investment_income_pending_transaction_detail"),
        (r"MarketAppreciation/\(Depreciation\)(-?[\d,]+\.\d{2})", "Market appreciation/(depreciation) - valuation bridge only", "VALUATION", "unrealized_market_value_change"),
        (r"Expenses(-?[\d,]+\.\d{2})", "Brokerage expenses", "B", "investment_expense"),
    ]
    for pattern, description, schedule, classification in specs:
        found = re.search(pattern, compact, re.I)
        value = money(found.group(1)) if found else Decimal()
        if description in {"Brokerage withdrawals", "Brokerage expenses"}:
            value = -abs(value)
        values.append((description, value, schedule, classification, schedule not in {"VALUATION"}))
    residual = ending - opening - sum((item[1] for item in values), Decimal())
    if residual:
        values.append(("Unresolved parser residual - not a fiduciary transaction", residual, "UNRESOLVED", "parser_residual_pending_detail", True))
    account_match = re.search(r"(\d{4}-\d{4}|XXXX-X\d{3})", compact)
    raw_account = account_match.group(1) if account_match else "903"
    account_digits = re.sub(r"\D", "", raw_account)
    account = f"brokerage-{account_digits[-4:]}"
    return Statement(account, "brokerage", start.isoformat(), end.isoformat(), opening, ending, tuple(values), source(path, estate, 1, "schwab_summary_v1"))


def reconcile(statements: list[Statement]) -> dict:
    arithmetic = []
    for row in statements:
        computed = row.opening + sum((part[1] for part in row.components), Decimal())
        delta = row.ending - computed
        arithmetic.append({"account_id": row.account_id, "period_end": row.period_end, "opening": amount(row.opening),
            "computed_ending": amount(computed), "reported_ending": amount(row.ending), "delta": amount(delta), "status": "pass" if delta == 0 else "fail"})
    continuity = []
    for account in sorted({s.account_id for s in statements}):
        rows = sorted((s for s in statements if s.account_id == account), key=lambda s: s.period_end)
        for prior, current in zip(rows, rows[1:]):
            delta = current.opening - prior.ending
            continuity.append({"account_id": account, "prior_period_end": prior.period_end, "current_period_start": current.period_start,
                "delta": amount(delta), "status": "pass" if delta == 0 else "fail"})
    all_checks = arithmetic + continuity
    residuals = [{"account_id": s.account_id, "period_end": s.period_end, "amount": amount(part[1])}
        for s in statements for part in s.components if part[3] == "parser_residual_pending_detail"]
    status = "pass" if all(c["status"] == "pass" for c in all_checks) and not residuals else "blocked"
    return {"statement_checks": arithmetic, "continuity_checks": continuity, "unresolved_parser_residuals": residuals,
        "arithmetic_status": "pass" if all(c["status"] == "pass" for c in all_checks) else "fail", "status": status}


def json_default(value):
    if isinstance(value, Decimal): return amount(value)
    raise TypeError(type(value).__name__)


def run_pipeline(estate: Path, output: Path) -> dict:
    paths_bank = sorted((estate / "BankStatements").glob("*.pdf"))
    paths_broker = sorted(p for p in (estate / "BrokerageStatements").iterdir() if p.suffix.lower() == ".pdf")
    statements = [parse_bank(p, estate) for p in paths_bank] + [parse_brokerage(p, estate) for p in paths_broker]
    statements.sort(key=lambda s: (s.period_end, s.account_id))
    ledger = []
    for statement in statements:
        for index, (description, value, schedule, classification, review) in enumerate(statement.components):
            if value == 0: continue
            identity = hashlib.sha256(f"{statement.source.sha256}|{statement.period_end}|{index}|{value}".encode()).hexdigest()[:20]
            ledger.append({"id": identity, "effective_date": statement.period_end, "account_id": statement.account_id,
                "description": description, "amount": value, "schedule": schedule, "classification": classification,
                "confidence": "aggregate_only" if review else "high", "review_required": review, "source": asdict(statement.source)})
    checks = reconcile(statements)
    schedules = {key: [e for e in ledger if e["schedule"] == key] for key in "ABCD"}
    latest, earliest = {}, {}
    for statement in statements:
        earliest.setdefault(statement.account_id, statement); latest[statement.account_id] = statement
    schedules["E"] = [{"account_id": s.account_id, "description": f"{s.account_type.title()} account ending value",
        "carrying_value": s.ending, "as_of": s.period_end, "review_required": True, "source": asdict(s.source)} for s in latest.values()]
    totals = {key: sum((r.get("amount", r.get("carrying_value", Decimal())) for r in rows), Decimal()) for key, rows in schedules.items()}
    summary = {"opening_assets": sum((s.opening for s in earliest.values()), Decimal()), "schedule_a_receipts": totals["A"],
        "schedule_b_disbursements": totals["B"], "schedule_c_distributions": Decimal(),
        "schedule_d_capital_transactions_adjustments": totals["D"], "schedule_e_assets_on_hand": totals["E"], "reconciliation_status": checks["status"]}
    metadata = {"pipeline_version": PIPELINE_VERSION, "ruleset": RULESET, "compliance": COMPLIANCE,
        "generated_at": datetime.now(timezone.utc).isoformat(), "status": "BLOCKED RESEARCH ARTIFACT - NOT A FIDUCIARY ACCOUNTING",
        "accounting_period": {"from": min(s.period_start for s in statements), "through": max(s.period_end for s in statements)}}
    accounting = {"metadata": metadata, "summary": summary, "schedules": schedules, "reconciliation": checks}
    output.mkdir(parents=True, exist_ok=True)
    write = lambda name, data: (output / name).write_text(json.dumps(data, default=json_default, indent=2), encoding="utf-8")
    write("canonical-ledger.json", ledger); write("reconciliation.json", checks); write("florida-probate-accounting.json", accounting)
    write("audit-manifest.json", {"pipeline_version": PIPELINE_VERSION, "ruleset": RULESET, "compliance": COMPLIANCE,
        "source_files": [asdict(s.source) for s in statements]})
    lines = ["# Research Extraction - Not a Florida Probate Accounting", "",
        "**BLOCKED: DO NOT FILE, RELY ON, OR PRESENT THIS AS A FIDUCIARY ACCOUNTING.**", "",
        "This output does not apply Chapter 738, does not itemize every transaction, does not establish estate ownership, and does not establish Florida carrying values.", "",
        f"Source period observed: {metadata['accounting_period']['from']} through {metadata['accounting_period']['through']}",
        f"Ruleset: {RULESET['rule']} ({RULESET['version']})", "", "## Summary", "", "| Item | Amount |", "|---|---:|"]
    for label, key in [("Opening assets", "opening_assets"), ("Schedule A - Receipts", "schedule_a_receipts"), ("Schedule B - Disbursements", "schedule_b_disbursements"), ("Schedule C - Distributions", "schedule_c_distributions"), ("Schedule D - Capital transactions/adjustments", "schedule_d_capital_transactions_adjustments"), ("Schedule E - Assets on hand", "schedule_e_assets_on_hand")]:
        lines.append(f"| {label} | ${amount(summary[key])} |")
    names = {"A":"Receipts", "B":"Disbursements", "C":"Distributions", "D":"Capital Transactions and Adjustments", "E":"Assets on Hand"}
    for key in "ABCDE":
        lines += ["", f"## Schedule {key} - {names[key]}", "", "| Date | Account | Description | Amount | Review |", "|---|---|---|---:|---|"]
        rows = schedules.get(key, [])
        if not rows: lines.append("| - | - | No items classified | $0.00 | Yes |")
        for row in rows:
            lines.append(f"| {row.get('effective_date', row.get('as_of'))} | {row['account_id']} | {row['description']} | ${amount(row.get('amount', row.get('carrying_value')))} | {'Yes' if row.get('review_required') else 'No'} |")
    lines += ["", "## Validation and Review Notes", "", f"- Custodian statement arithmetic and month-to-month continuity: **{checks['arithmetic_status'].upper()}**.",
        f"- Overall extraction status: **{checks['status'].upper()}** because unresolved parser residuals remain.",
        "- Bank activity is represented by monthly aggregates; Rule 5.346 transaction itemization is not satisfied.", "- Brokerage market changes are valuation bridges, not Schedule D carrying-value adjustments.",
        "- Chapter 738 income/principal allocation has not been performed.",
        "- Schedule C remains empty until distributions are identified from transaction detail.", "- Opening inventory, date of death, case caption, fiduciary, beneficiaries, and acquisition values were not present."]
    (output / "florida-probate-accounting.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"ledger_count": len(ledger), "reconciliation_status": checks["status"], "court_ready": False,
        "review_flag_count": sum(e["review_required"] for e in ledger) + len(schedules["E"])}
