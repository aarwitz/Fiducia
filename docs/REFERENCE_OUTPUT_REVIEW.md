# Florida Trust Sample Output Review

**Review date:** 2026-08-13  
**Artifact:** `Florida Trust Accounting Template - SAMPLE.pdf` (16 pages)  
**Local source supplied by product owner:** `C:\Users\mhorw\Downloads\Florida Trust Accounting Template - SAMPLE.pdf`  
**SHA-256:** `619442cedfe5408356aa1d90dbd3039d01a027fc11a3bd69ef87b7b6213ac2a3`  
**Published from:** [Estateably, “Florida: Trust Accounting Template”](https://support.estateably.com/en/articles/10736347-florida-trust-accounting-template)  
**Artifact marking:** © Florida Lawyers Support Services Inc.; every page is watermarked `SAMPLE`.

## 1. Conclusion

This is a useful **visual and semantic reference for a Florida trust accounting report**, but it is not a controlling authority, a verified calculation fixture, or the probate-estate filing template. Use it to validate information architecture, table density, pagination, labels, and reviewer expectations. Do not copy its proprietary wording or layout pixel-for-pixel, and do not infer legal rules from its example classifications.

The artifact confirms the shared reporting spine that Fiducia should support:

1. introductory/notice material appropriate to the matter and report purpose;
2. Summary with separate income, principal, and total columns;
3. opening assets;
4. Schedule A — receipts;
5. Schedule B — disbursements;
6. Schedule C — distributions;
7. Schedule D — capital transactions and adjustments/net gains and losses; and
8. Schedule E — assets on hand, showing estimated current value separately from carrying value.

It supports the current product direction: implement `fl_trust` as the first complete report and notice profile against Fla. Stat. § 736.08135, while preserving `fl_probate_estate` against Florida Probate Rule 5.346 and its appendices. Both profiles consume the same canonical event, posting, asset/lot, carrying-value, valuation, allocation, and provenance records.

## 2. Page-by-page map

| Pages | Content observed | Fiducia interpretation |
|---|---|---|
| 1 | Trustee cover letter for an irrevocable trust; period; asset-scope statement; tax text; reference to a petition under § 736.1001 | Trust-only front matter. Generate from reviewed clauses, report facts, and selected legal profile—not a universal probate cover page. |
| 2 | Summary: starting balance, Schedules A-D, and assets on hand; income/principal/total columns | Confirms summary projection. All values must be derived from frozen schedule rows, never independently entered. |
| 3 | `NOTICE TO BENEFICIARIES` stating a 60-day objection period and referring to § 736.1008 | Do **not** reuse this language. Current [Fla. Stat. § 736.1008](https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0700-0799/0736/Sections/0736.1008.html) describes a 6-month limitations mechanism for adequately disclosed matters and specifies when a limitation notice applies; the sample's 60-day statement does not match that current text. A trust limitation notice must be conditional on the trust workflow, delivery facts, applicable subsection, and counsel-approved current language. Never render it in a probate-estate profile by default. |
| 4-6 | Opening assets itemized by security; `Estimated Current Value` and `Carrying Value`; separate cash section | Confirms two-value presentation. Opening carrying value is the roll-forward base; estimated current value is valuation disclosure and must not create accounting income or principal. |
| 7-8 | Schedule A receipts, dated and described, split between income and principal | Each displayed row needs drill-down to source record, economic event, schedule decision, income/principal decision, citation, and approval. |
| 9 | Schedule B disbursements, split between income and principal | Same provenance requirements; expense allocation is a separate decision from schedule placement. |
| 10 | Schedule C distributions, split between income and principal | Distribution source and beneficiary/payee must remain structured even if the PDF shows a short description. |
| 11-12 | Schedule D capital transactions, presenting net gains and losses | Preserve proceeds, carrying value relieved, fees, quantity/lots, and calculation workpapers even when the presentation collapses them into net gain/loss columns. |
| 13-16 | Schedule E assets on hand, itemized securities and cash; estimated current and carrying values; totals | Confirms asset-level two-value output and a distinct cash section. Positions and cash must independently reconcile to source statements and the ledger. |

## 3. What can be adopted

- The information hierarchy and familiar Summary/A-E naming.
- Side-by-side income/principal columns for transactional schedules.
- Side-by-side estimated-current/carrying-value columns for opening and ending assets.
- Repeated schedule headings, stable column alignment, continuation pages, subtotals, and final totals.
- A report package that separates explanatory notices from accounting schedules.
- Human-readable descriptions while retaining richer internal workpapers.

These are report-contract requirements, not ledger fields. A renderer must receive an immutable, validated report snapshot and must not perform allocation, classification, valuation, or reconciliation logic.

## 4. What must not be treated as authoritative

- The sample is vendor/support material, not a Florida statute, court rule, court form, order, or legal opinion.
- It is a **trust** report and includes trust-specific cover and beneficiary-notice language. The probate model has different caption, petition, service, objection, plan-of-distribution, and verification requirements.
- Its accounting period runs from March 1, 2023 through March 11, 2026. That crosses the January 1, 2025 transition in Fla. Stat. § 738.804. A compliant engine must select the governing income/principal law per event date; the appearance of the final PDF does not prove that occurred.
- The cover letter contains bracketed placeholders and generalized tax statements, so it is visibly illustrative rather than filing-ready.
- Page 3's 60-day notice purports to invoke § 736.1008, but the current statute uses a 6-month period for the limitation notice described there and includes document-delivery conditions. Treat the sample notice as stale or otherwise unsupported unless Florida counsel identifies a different valid authority and workflow.
- Some example rows are internally suspicious—for example, 2023 dates paired with descriptions naming 2024, and a `Mortgage Payment` shown among receipts. These are regression cases for validation warnings, not classifications to imitate.
- Labels such as `qualified dividend` describe tax treatment but do not alone determine fiduciary income/principal treatment under Chapter 738.
- Sample totals are useful for testing report arithmetic only after an independent fixture reconstruction. They must not become a legal-allocation golden oracle.

## 5. Required report-profile architecture

Use a shared `ReportSnapshot` plus explicit profiles:

```text
ReportSnapshot
├── shared accounting projections
│   ├── summary
│   ├── opening assets
│   ├── schedules A-E
│   └── validation/provenance manifest
└── ReportProfile (effective-dated and reviewed)
    ├── fl_probate_estate
    │   ├── Rule 5.346 Appendix A presentation
    │   ├── probate caption/petition/plan components
    │   └── verification and service components
    └── fl_trust
        ├── § 736.08135 presentation requirements
        ├── trust report/cover components
        └── conditional § 736.1008 notice components
```

Minimum `ReportProfile` metadata:

- profile ID and semantic version;
- jurisdiction and matter type;
- authority citations and source hashes;
- effective-from/effective-to dates;
- required and prohibited sections;
- approved label/notice template IDs and text hashes;
- reviewer, approval date, and superseded profile;
- renderer/template version and visual-regression baseline ID.

Do not let `matter_type`, `report_purpose`, notice eligibility, or accounting period be inferred from a folder name or document title. They are approved matter facts and snapshot inputs.

## 6. Output invariants derived from the sample and authorities

Before rendering any review/final document:

1. Summary amounts equal recomputed schedule totals.
2. Opening carrying value + principal receipts − principal disbursements − principal distributions ± net Schedule D adjustments = ending carrying value, subject only to explicit non-accountable changes disclosed and proven in the roll-forward.
3. Income receipts − income disbursements − income distributions = undistributed income included in ending assets or otherwise explicitly resolved.
4. Every Schedule A-D row maps to one or more balanced postings and exactly one approved presentation decision.
5. Every income/principal amount maps to an approved allocation decision with rule-pack version, event-date law selector, facts, rationale, and citation.
6. Every opening and Schedule E asset has carrying value provenance; every estimated current value has valuation date, source, and method.
7. Cash and position quantities reconcile to source statements without residual plugs.
8. Cross-account transfers are not duplicated as external receipts/disbursements.
9. Required notices and verification blocks are selected by the reviewed profile; prohibited cross-profile components are absent.
10. The snapshot records the data, rules, approvals, template, and code hashes that produced the PDF.

## 7. Testing use

Create a **synthetic, non-copyrighted** fixture that exercises the same structural features rather than checking for a pixel copy of this PDF. Golden testing should include:

- semantic JSON assertions for all rows/totals and provenance IDs;
- independent arithmetic recomputation outside production aggregators;
- rendered-page image comparison for layout regression;
- pagination cases for multi-page opening assets, Schedule A, Schedule D, and Schedule E;
- profile tests proving trust notices cannot appear in a probate output and vice versa;
- a transition-period fixture with events on both sides of January 1, 2025; and
- negative fixtures based on the sample anomalies (year mismatch, disbursement-like receipt, unresolved placeholder, stale/unsupported 60-day notice, and tax label used without Chapter 738 facts).

The supplied PDF should remain an external research reference unless counsel confirms that Fiducia may store and redistribute it. Record its hash and provenance; do not ship it in the application, installer, test suite, or public repository.
