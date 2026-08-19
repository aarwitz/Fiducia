# Fiducia product vision

- **Status date:** August 17, 2026
- **Product direction:** take Florida trust accounting all the way from bank and brokerage evidence to a professionally reviewable fiduciary accounting
- **Comparable workflow target:** the useful accounting and report capabilities associated with GEMAcct, implemented independently with stronger source traceability and review controls

## The product in one sentence

Fiducia turns trust instruments, bank activity, brokerage activity, approvals, and valuations into a reconciled double-entry fiduciary ledger and then produces a Florida trust accounting in which every displayed amount can be traced back to its source and accounting decision.

Fiducia is for fiduciary accountants, trust-and-estate lawyers, professional trustees, and their reviewers. It is not a tax-return program, legal-advice engine, statement summarizer, or PDF form filler.

## Florida is the complete first product

“Florida all the way through” means the Florida trust product must eventually support the complete working cycle:

1. establish the trust, governing instrument, trustee authority, beneficiaries, accounting period, account ownership, reporting purpose, and applicable law;
2. receive bank statements, brokerage statements, transaction exports, trade confirmations, invoices, distribution records, and valuations without losing the original evidence;
3. prove statement coverage and opening-to-closing cash and position reconciliation;
4. normalize deposits, checks, wires, fees, interest, dividends, purchases, sales, transfers, corporate actions, and beneficiary distributions into balanced economic events;
5. maintain security lots, quantities, carrying value, realized gains and losses, and estimated current value as separate records;
6. propose income/principal treatment and report placement under an effective-dated Florida rule pack, while routing unsupported or discretionary matters to a human reviewer;
7. record approvals and corrections without overwriting history;
8. freeze a validated accounting snapshot; and
9. render professional PDF, spreadsheet, and machine-readable workpapers and reports from that frozen snapshot.

Annual trust accountings are the first release path. Interim, trustee-change, termination, and final-accounting workflows belong to the same Florida trust product, with additional intake, liability, distribution-plan, recipient, delivery, objection, and discharge requirements. Florida probate estates remain a later sibling product over the same ledger; they are not part of the current executable release.

## What “like GEMAcct” means

Fiducia should reach functional parity with the accounting work an experienced GEMAcct user expects, not copy GEMAcct’s source code, wording, or visual design. Official GEMAcct materials describe a double-entry fiduciary system with principal/income accounting, transactions, assets, gains and losses, distributions, cash reconciliation, trial balance, investment statements, and selectable fiduciary-accounting reports. Those are legitimate workflow requirements.

The target Florida trust report package includes, as applicable:

- a Summary of Account with separate income, principal, and total columns;
- opening assets;
- itemized receipts, disbursements, and beneficiary distributions;
- purchases, sales, carrying-value relief, and realized gains/losses;
- assets on hand with quantities, carrying value, valuation date, and estimated current value;
- cash-account reconciliation and chronological cash activity;
- position and lot reconciliation, investment holdings, and realized-gain workpapers;
- chart of accounts, journals, and trial balance for reviewer use;
- liabilities and significant changes that are not reflected in the accounting;
- a plan for remaining assets when a final accounting requires one;
- an audit/provenance manifest; and
- only those notices, delivery records, and discharge components that a reviewed legal workflow affirmatively authorizes.

Summary and Schedules A–E are Fiducia’s chosen familiar trust-accounting presentation. They are not a universal Florida statutory form. The controlling trust-report requirements come from the applicable Florida authorities, especially §§ 736.0813 and 736.08135; Chapter 738 governs fiduciary income/principal treatment. Rendering cannot make legal or accounting decisions.

## Bank and brokerage intake

The product accepts transaction-level data, not unexplained monthly aggregates. Intake proceeds in layers:

- generic mapped CSV and other open exports first;
- institution-specific statement/export adapters only after the generic source, reconciliation, and duplicate contracts are proven;
- direct account connections later, after import reliability, authorization, security, and operational support are mature.

Every import must retain the original file hash, institution/account claim, covered period, importer/parser name and version, exact raw record, record pointer, and correction lineage. Duplicate detection must be deterministic. Internal transfers must link two sides without becoming external receipts or disbursements. Cash, positions, and lots must reconcile exactly; there are no residual plugs.

An importer may identify evidence and propose an economic event. It may not silently choose fiduciary income/principal treatment or a report schedule when facts are incomplete.

## Accounting model

The durable accounting model has separate layers:

```text
Source evidence
    → extracted raw record
    → economic event with balanced postings
    → asset lot / quantity / carrying-value effects
    → income-principal allocation decision
    → report-projection decision
    → approval
    → frozen report snapshot
    → PDF / workbook / JSON
```

The separation matters:

- “This was a $1,000 payment” is an economic fact.
- “Charge $500 to income and $500 to principal” is an allocation decision.
- “Show it on Schedule B” is a report decision.
- “The security cost is $10,000” is carrying value.
- “The security was worth $11,200 at year end” is a valuation.

Combining those facts would make corrections, legal review, and audit tracing unreliable.

## Human review and release states

Fiducia uses distinct status concepts:

1. **Computationally validated** — the encoded arithmetic, reconciliation, invariants, and fixture expectations pass.
2. **Accounting review complete** — a qualified reviewer has approved the source coverage, event treatment, allocations, projections, exceptions, and report snapshot.
3. **Legal workflow approved** — qualified Florida counsel has approved the applicable rule/report package and any notice or discharge language for its stated scope.
4. **Released** — the approved snapshot was rendered and delivered through the correct workflow.

One state never implies another. Passing automated tests does not establish legal compliance or make a synthetic fixture a professional work product.

## What the current synthetic matter is

`SampleMatters/FloridaTrustSynthetic` is hand-authored fictional research data created for this repository. Its people, trust, assets, evidence labels, transactions, amounts, approvals, and valuations were invented; they were not imported from a bank, brokerage, customer, public dataset, or `SampleEstates/`.

The fixture deliberately contains ten events that exercise the current narrow rule branches and produce a stable 2025 annual accounting. Its “source” labels stand in for evidence that a future importer must preserve; they are not actual statements or confirmations. Its approval records are synthetic test facts, not approvals by an accountant or Florida lawyer. The fixture can prove software behavior, but not data-extraction quality or professional readiness.

## Definition of the Florida trust product being complete

The Florida trust product is not complete until all of the following are true:

- supported bank and brokerage files produce transaction-level records with exact source provenance;
- opening balances, all statement periods, cash, positions, lots, carrying values, and valuations reconcile without plugs;
- every supported economic event has positive and fail-closed negative fixtures;
- the post-January 1, 2025 Florida rule pack covers the declared release scope and has qualified Florida-counsel approval;
- annual and applicable final/termination trust reports satisfy their approved content and workflow profiles;
- every report amount drills through to source, event, postings, allocation, projection, and approval;
- immutable corrections and snapshot supersession work in production storage;
- deterministic PDF, workbook, JSON, and audit outputs pass arithmetic, accessibility, and visual regression tests; and
- fictional pilot matters and professionally authorized, privacy-controlled validation matters pass reviewer acceptance.

## Current work order

Milestone 1—the typed, append-only trust domain and SQLite migration boundary—is implemented. A narrow generic CSV preservation/reconciliation function also exists. The next implementation sequence is:

1. convert generic bank/custody rows into reviewed canonical-event proposals;
2. add statement-coverage, duplicate-across-files, and transfer-matching workflows;
3. build richer fictional bank and brokerage fixture sets, including multiple periods and exact holdings/lot reconciliation;
4. expand the declarative Florida rule pack branch by branch with positive and negative cases;
5. add deterministic professional report/workpaper renderers; and
6. obtain qualified Florida accounting and legal review before any production-release claim.

Institution-specific adapters come only after the generic contracts are green. Direct account aggregation, tax preparation, autogenerated legal advice/notices, multi-state claims, and desktop polish do not displace this sequence.
