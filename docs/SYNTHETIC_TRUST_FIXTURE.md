# Synthetic Florida trust fixture specification

## Purpose

`SampleMatters/FloridaTrustSynthetic` is the first golden domain fixture for Fiducia. It is wholly fictional and may be committed, shared, modified, and used in automated tests without exposing customer data or copying a vendor report.

It serves three distinct purposes:

1. prove canonical accounting mechanics;
2. exercise documented post-2025 Florida income/principal branches; and
3. define the semantic contract for a Florida trust Summary and Schedules A-E.

It does not prove bank/brokerage extraction, accountant approval, counsel approval, professional readiness, or legal compliance. The files were hand-authored as fictional research data for this repository; they were not imported from a bank, brokerage, customer, public dataset, or `SampleEstates/`.

## Matter facts

- Florida principal place of administration.
- Irrevocable non-unitrust family trust.
- Annual accounting, January 1 through December 31, 2025.
- One current income/discretionary principal beneficiary and one remainder beneficiary.
- Instrument directs annual distribution of net income and permits discretionary support distributions from principal.
- Instrument contains no override of Chapter 738 default allocations.
- No power-to-adjust exercise.
- No known noncontingent liabilities or significant non-accountable changes.
- Not a final accounting; no limitation, settlement, or discharge workflow is requested. The trust is currently irrevocable and therefore within chapter 2026-54's trust-type scope, but there is no trust termination or trustee resignation/removal trigger for § 736.10081.

All events occur after January 1, 2025 so the research-draft `fl-fipa-trust-2025.2` pack is the only pack exercised. A separate crossover fixture is required before pre-2025 activity can be supported.

The fixture also includes affirmative Gate 0 facts: current instrument and amendment coverage; trustee authority and service period; beneficiary income/principal interests; known unitrust and power-to-adjust status; approved directive interpretations; approved trust account ownership and inclusion date; approved opening ledger; liability and non-accountable-change disclosures; and applicable-law-period coverage. Deleting any required fact blocks the build before accounting decisions or rendering.

## Expected roll-forward

| Component | Income | Principal |
|---|---:|---:|
| Opening carrying value | $0.00 | $110,000.00 |
| Receipts | $2,050.00 | $10,000.00 |
| Disbursements | ($1,000.00) | ($700.00) |
| Distributions | ($1,050.00) | ($5,000.00) |
| Net realized gain | $0.00 | $1,950.00 |
| Ending carrying value | $0.00 | $116,250.00 |

Ending estimated current value is `$120,675.00`. The `$4,425.00` difference is unrealized valuation movement and must not enter fiduciary income, principal, or Schedule D gain/loss.

## Source files

| File | Role |
|---|---|
| `matter.json` | Trust, trustee, beneficiary, directive, report, and legal facts |
| `opening_assets.json` | Approved opening carrying and current values |
| `transactions.json` | Ten synthetic economic records and their factual predicates |
| `closing_valuations.json` | Expected quantities/carrying values and independent current values |

The generic CSV contract fixture was moved to `SampleMatters/ImportFixtures/GenericCashCsv` so it cannot be mistaken for source evidence or cash reconciliation of this trust matter.

The pipeline hashes every trust-build source file and assigns JSON record pointers. The evidence descriptions in `transactions.json` are invented labels, not actual statements, invoices, confirmations, or approvals. Production sources must retain original documents, pages/bounding boxes or institution record IDs, parser versions, statement coverage, and correction history.

The durable build stores each source file as immutable `SourceDocument` metadata and each JSON item as an immutable `ExtractedRecord`, including importer/parser ID and version, exact raw fields, JSON pointer, and correction lineage. These records and all downstream records are written to the generated `Output/fiducia.sqlite`; `Output/audit-manifest.json` includes its hash.

## Transaction coverage

| Event | Expected treatment | Authority encoded |
|---|---|---|
| Bond interest | Schedule A, income | § 738.406(1)-(2), including an explicit fact that no listed special-obligation rule applies |
| Listed-public-entity cash distribution | Schedule A, income | § 738.401(3)(a), (4)(b)-(d), and (11): no principal exception and `$800` aggregate distributions do not exceed 10% of `$12,000` first-day FMV |
| Additional individual contribution | Schedule A, principal | § 738.404(1)(a) |
| Regular trustee compensation | Schedule B, 50% income / 50% principal | §§ 738.501(1)(a)-(2), 738.502(1)(a); fixture states no discretionary § 738.501(2) determination was exercised |
| Regular investment advisory fee | Schedule B, 50% income / 50% principal | §§ 738.501(1)(a)-(2), 738.502(1)(a); fixture states no discretionary § 738.501(2) determination was exercised |
| Insurance covering a principal asset | Schedule B, income | § 738.501(4) |
| Security purchase | Schedule D, change in form of principal, no gain/loss | §§ 738.102(4), 738.404(2) |
| Security sale | Schedule D, $1,950 realized principal gain | § 738.404(2) |
| Support distribution | Schedule C, principal | Governing directive plus § 738.201(1) |
| Net-income distribution | Schedule C, income | Governing directive plus § 738.201(1) |

These are proposed engineering decisions. The rule branches and their precise facts must be reviewed by Florida counsel before a production pack is signed.

## Validation gates

The current fixture passes:

- unmistakable synthetic-data marking;
- Gate 0 legal-intake and account-ownership readiness;
- trust identity and statutory disclosure fields;
- event-period and effective-date coverage;
- unique transaction IDs and evidence references;
- decision completeness;
- double-entry balance and posting completeness;
- exactly-once A-D schedule projection;
- closing valuation completeness;
- carrying-value and position roll-forwards;
- Summary-to-Schedule-E equality;
- full mandatory-income distribution; and
- isolation of estimated current value from carrying value.

There are 18 passing gates in the current build. The complete Summary and Schedules A-E have a source-pointer-normalized semantic SHA-256 characterization of `7b4213327bbc9a39f9a1844422819f774326b82f82b07e22ac61650dbf61307e`.

Negative tests prove the build becomes blocked with `REVIEW_REQUIRED` rather than guessing when a transaction kind is unknown, the public-entity beginning-value fact is missing, aggregate public-entity distributions exceed the supported 10% branch, or a discretionary § 738.501(2) fee determination is asserted without a separate approved decision.

## Next fixture set

Add independently reviewable synthetic matters for:

1. ordinary checking and custody CSV imports with internal transfers;
2. return of capital and liquidation distributions;
3. RIC/REIT capital-gain distributions;
4. private investment entity lookback facts;
5. refundable rental deposits;
6. bond redemption and accrued/incremental interest;
7. dividend reinvestment and multiple tax lots;
8. in-kind and disproportionate distributions;
9. insufficient income for split expenses;
10. power-to-adjust proposal and rejection paths;
11. unitrust election/conversion as unsupported until implemented;
12. a period crossing January 1, 2025; and
13. final accounting with liabilities and undistributed assets, plus separate positive and negative eligibility scenarios for §§ 736.1008 and 736.10081 after counsel approval.
