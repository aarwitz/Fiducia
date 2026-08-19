# Fiducia implementation handoff

**Direction date:** 2026-08-17
**Platform:** auditable fiduciary accounting across matter types and jurisdictions  
**Complete first product target:** Florida trust accounting from bank/brokerage evidence through professional reports
**Adjacent profile preserved:** Florida formal probate estate accounting  
**Release posture:** calculations may be test-complete; legal rule packs and report language require qualified-jurisdiction counsel approval

## 1. Product thesis

Fiducia should become the system of record between financial data and a professionally reviewed fiduciary accounting:

> Create matter → establish legal scope → import accounts and opening assets → normalize transactions → resolve exceptions → apply effective-dated rules → reconcile cash, positions, carrying value, and current value → generate the correct report profile → freeze review snapshot.

The product is not a PDF filler and not merely transaction categorization. Its defensible core is an explainable, reproducible chain from source evidence through accounting and legal decisions to every displayed amount.

Florida trusts are the first complete market target because they create recurring annual work and because the law supplies strong content requirements while allowing Fiducia to produce a clear professional-review package. The current executable fixture is only a narrow research subset. The canonical ledger must remain neutral: the same events can feed Florida trust, Florida probate-estate, and later state-specific profiles.

## 2. Current executable baseline

`SampleMatters/FloridaTrustSynthetic` is a fully fictional 2025 annual trust matter. `python -m fiducia.cli build SampleMatters\FloridaTrustSynthetic` currently produces:

- 10 balanced canonical events;
- 10 versioned allocation/projection decisions;
- opening assets and Schedules A-E;
- separate income and principal roll-forwards;
- ending carrying value of `$116,250.00`;
- ending estimated current value of `$120,675.00`;
- 18 passing validation gates, including Gate 0 legal intake;
- zero unresolved classification flags; and
- a snapshot hash plus per-source/per-output SHA-256 audit manifest.

The fixture covers interest, an ordinary entity distribution, contribution, split trustee/advisory compensation, asset insurance, purchase, sale and realized gain, income distribution, principal distribution, quantities, and year-end valuations.

The output is `computationally_validated=true`, `professional_review_ready=false`, and `legal_reliance_allowed=false`. Tests prove the implementation matches its encoded rules and fixture. The fixture’s evidence labels and approvals are fictional, and counsel has not approved the rule/report packages for customer release.

### Milestone 1 implementation status

Milestone 1 is implemented. Pipeline version `0.5.0-florida-trust-research` also corrects the research rule boundary:

- frozen typed records live in `fiducia/domain` for matters/directives, sources/extractions, events/postings, lots/carrying values/valuations, allocation/projection decisions, approvals, and report snapshots;
- `fiducia/persistence` applies two ordered SQLite migrations and database triggers prohibit updates and deletes from append-only tables;
- deterministic UUIDv5 revision identities make replay stable while `production_uuid()` remains available for random production identity;
- `fiducia/application/durable_trust.py` adapts the characterized synthetic calculations into typed records, enforces Gate 0 before decisions, persists all records, verifies database lineage, and freezes the report snapshot before artifacts are rendered;
- `python -m fiducia.cli verify <matter>` independently verifies source/output hashes, immutable rule/report package definitions, the semantic snapshot, and database integrity;
- the immutable rule-package hash now covers the supported decision definitions, required facts, operations, authorities, and fail-closed boundaries rather than metadata alone;
- the public-entity distribution fixture uses the § 738.401(11) 10-percent first-day fair-market-value test, and fee facts state whether § 738.501(2) discretion was exercised; and
- the source-pointer-normalized Summary/Schedules A-E characterization hash is `7b4213327bbc9a39f9a1844422819f774326b82f82b07e22ac61650dbf61307e`.

See [Durable domain and SQLite schema](DURABLE_DOMAIN.md) for the exact implemented contract. Legal rule branches remain draft engineering logic pending qualified Florida-counsel review.

The first narrow Milestone 2 slice is also implemented in `fiducia/ingestion/csv_import.py`: an explicitly mapped, institution-neutral CSV importer preserves immutable raw rows, deterministically identifies/rejects duplicates, and proves exact cash reconciliation. It emits unclassified review inputs only; canonical event proposals, cross-file duplicate handling, transfer matching, and statement-coverage workflow are the current work order. See [Generic mapped CSV intake](CSV_IMPORT.md).

## 3. Non-negotiable design principles

1. **One economic event, balanced postings.** Reports are projections; schedules are not the ledger.
2. **Source evidence is immutable.** Record file hash, parser/importer version, record pointer, original fields, and correction lineage.
3. **Legal scope precedes accounting.** Account ownership, trust inclusion, fiduciary authority, period, and governing terms require explicit evidence and approval.
4. **Schedule placement and income/principal allocation are independent decisions.** Each may split; neither is inferred from the other.
5. **Carrying value and estimated current value are separate ledgers.** Market movement never silently changes carrying value.
6. **Rule packs are effective-dated.** Select by legally relevant event date and governing instrument, not report end date.
7. **Discretion is a recorded decision.** Powers to adjust, unitrust elections, expense elections, and beneficiary distributions need facts, authority, rationale, actor, and date.
8. **Unknown means blocked review.** No balancing plugs, generic “other,” or AI confidence score may create a legally releasable classification.
9. **Rendering is pure.** A renderer receives a frozen validated snapshot; it performs no classification, allocation, valuation, or legal-text selection.
10. **Every correction creates lineage.** Never mutate an approved event or snapshot in place.

## 4. Product profiles

### `fl_trust`

First release target:

- Florida principal place of administration;
- irrevocable, non-unitrust trust;
- annual or termination accounting;
- accounting events after January 1, 2025;
- ordinary bank/custody accounts, public stocks, conventional bonds, and cash;
- common receipts, ordinary administration expenses, purchases/sales, and beneficiary distributions;
- manual/CSV imports before direct account connections;
- Summary/A-E professional-review package satisfying § 736.08135 content requirements; and
- conditional, counsel-approved notice components only when their factual and delivery prerequisites are established.

Fail closed as `UNSUPPORTED_REVIEW` for pre-2025 events until the prior-law pack exists; unitrusts; power-to-adjust exercises; private entities/lookback calculations; businesses; mineral/timber interests; derivatives; asset-backed securities; deferred compensation; complex tax adjustments; ambiguous trust terms; or missing beneficiary interests.

### `fl_probate_estate`

Preserved parallel profile:

- verified inventory and date-of-death values;
- Florida Probate Rules 5.340, 5.345, 5.346, 5.400-.401;
- Appendix A Summary/A-E projection and fiduciary verification;
- creditor/expense, distribution, petition, and discharge workflow; and
- estate-specific Chapter 738 rules.

Probate rules must not leak into a private trust report, and trust notices must not appear in a probate report.

### Expansion contract

New jurisdictions implement four bounded packages without changing the canonical ledger:

1. legal-intake schema and readiness gates;
2. effective-dated allocation decision tables;
3. report/notice profile; and
4. counsel-approved fixtures plus semantic and rendered golden outputs.

## 5. Target architecture

```text
src/fiducia/
  domain/
    matter.py
    source.py
    event.py
    posting.py
    asset.py
    decision.py
    snapshot.py
  ingestion/
    files.py
    csv_import.py
    parsers/
  accounting/
    canonicalize.py
    transfers.py
    lots.py
    carrying_value.py
    valuations.py
    reconcile.py
  rules/
    engine.py
    precedence.py
    registry.py
    fl/
      fipa_2025/
      trust_2025/
      probate_estate_2025/
  reports/
    snapshot.py
    profiles/
      fl_trust/
      fl_probate_estate/
    renderers/
      json.py
      workbook.py
      pdf.py
  review/
    exceptions.py
    approvals.py
    release.py
  security/
    vault.py
    masking.py
    audit.py
  desktop/
    application.py
tests/
  unit/
  property/
  parser_contracts/
  legal_fixtures/
  report_golden/
SampleMatters/
  FloridaTrustSynthetic/
```

The current proof implementation is intentionally smaller (`fiducia/trust_pipeline.py`). Extract it into the structure above only with characterization tests in place.

## 6. Canonical records

All persisted records use UUIDs in production, UTC creation timestamps, schema versions, and append-only revisions.

### Matter and legal facts

`Matter`

- jurisdiction and principal place of administration;
- matter type and subtype;
- trust/estate identity;
- governing instrument dates and version chain;
- accounting kind and exact period;
- fiduciaries and service periods;
- beneficiaries, roles, income interests, remainder interests, and representation;
- final/interim/annual flags;
- unitrust and power-to-adjust status;
- known liabilities and significant non-accountable transactions; and
- selected report and notice profiles.

`GoverningDirective`

- exact source document hash/page/clause;
- normalized directive type;
- concise interpretation;
- effective period;
- affected beneficiaries/assets;
- reviewer and approval; and
- superseded directive.

Never rely only on an AI-generated instrument summary. Store the cited clause and a human-approved interpretation.

### Evidence and extraction

`SourceDocument`

- original filename, content hash, MIME type, page count;
- institution/document type and statement period;
- custody/account claims as printed;
- importer/parser ID and version; and
- immutable storage reference.

`ExtractedRecord`

- source document and page/row/bounding box or JSON pointer;
- exact raw text/fields;
- normalized candidates;
- parser confidence and warnings; and
- reviewer correction lineage.

### Accounting

`EconomicEvent`

- effective, trade, settlement, record, and posted dates as applicable;
- event type, parties, accounts, assets/lots, quantity, currency;
- gross, fees, net, withholding, and memo fields;
- source links and transfer/corporate-action relationships; and
- immutable revision lineage.

`Posting`

- event ID, ledger account, debit/credit, amount, currency;
- income/principal fund only after an approved decision;
- asset/lot and quantity delta where relevant; and
- reversal/replacement relationship.

Every event balances. A transfer has linked sides and does not manufacture external receipts or disbursements.

`AssetLot`, `CarryingValueEntry`, and `Valuation`

- stable asset and lot identity;
- opening/acquisition provenance;
- quantity roll-forward;
- carrying-value changes tied to economic events or authorized adjustments;
- current value, valuation date, method, and source; and
- no market-value posting to carrying value.

### Decisions and snapshots

`AllocationDecision`

- event/posting reference;
- income/principal amounts;
- governing directive, statutory citation, and rule-pack version;
- effective-date selection;
- material factual predicates;
- rule result, rationale, confidence class;
- fiduciary/professional approval; and
- supersession chain.

`ProjectionDecision`

- event reference;
- report profile and schedule/section;
- presentation amounts and descriptions;
- authority/rationale; and
- reviewer status.

`ReportSnapshot`

- hashes/IDs of matter facts, sources, events, assets, decisions, rules, validations, approvals, templates, and code build;
- rendering artifacts and their hashes; and
- release status.

## 7. Trust intake gates

No transaction becomes report-eligible until Gate 0 passes:

- trust identity and principal place of administration;
- current trust instrument and amendments;
- revocable/irrevocable status and relevant dates;
- trustee identity, authority, and service period;
- accounting period and annual/final purpose;
- beneficiary roles and income/principal interests;
- unitrust status and any elections;
- power-to-adjust history;
- governing allocation/distribution directives;
- account/asset ownership and inclusion dates;
- previous accounting or approved opening asset ledger;
- known liabilities and non-accountable changes; and
- applicable law period, including pre/post-2025 crossover.

Missing legal facts produce explicit blockers. Connecting a bank does not establish that the bank account is trust property.

## 8. Rule-engine contract

Precedence for every decision:

1. confirm scope and governing law;
2. select the rule pack by event date;
3. apply approved governing-instrument/court-order directives;
4. apply the most specific mandatory statutory branch;
5. apply recorded fiduciary discretion where authorized; and
6. apply the statutory residual default only to a fully identified event.

A decision-table result must contain:

```json
{
  "status": "AUTO_PROPOSED | REVIEW_REQUIRED | APPROVED | REJECTED",
  "income_amount": "0.00",
  "principal_amount": "0.00",
  "rule_pack_id": "...",
  "authority": ["..."],
  "facts_used": {"...": "..."},
  "rationale": "...",
  "review_requirements": []
}
```

Initial Florida trust tables:

- ordinary entity money distributions and every § 738.401 exception;
- trust/estate distributions under § 738.402;
- contributions and principal-asset transformations under § 738.404;
- rent and deposits under § 738.405;
- interest, redemption, and bond increment under § 738.406;
- insurance under § 738.407;
- regular compensation and administration expenses under §§ 738.501-.502;
- purchases, sales, lots, fees, and realized gain/loss;
- governing-instrument income/principal beneficiary distributions;
- undistributed income under § 738.201(3); and
- effective-date transition under § 738.804.

The current synthetic engine implements only the common branches exercised by its fixture. Unsupported branches already fail closed.

## 9. Reconciliation gates

All must pass independently:

1. **Source completeness:** all pages/records present; no parser residuals.
2. **Event balance:** debits equal credits for each event.
3. **Custodian cash:** opening cash plus canonical cash postings equals statements.
4. **Position quantity:** opening quantity plus trades/corporate actions equals ending positions.
5. **Carrying value:** opening carrying value plus acquisitions, relief, and authorized adjustments equals ending carrying value.
6. **Current valuation:** every ending asset has dated method/source; values never alter carrying value.
7. **Transfer neutrality:** paired internal transfers do not create external activity.
8. **Decision completeness:** every reportable amount has allocation and projection decisions.
9. **Schedule completeness:** every economic event appears in the appropriate report workpaper exactly as required.
10. **Summary roll-forward:** income and principal recompute independently and total ending carrying value equals Schedule E.

No reviewer may waive these silently. A documented override is itself a versioned record and cannot cure missing money.

## 10. Reporting contract

The Florida trust profile emits:

- trust/trustee/period statement;
- Summary with income, principal, and totals;
- opening assets;
- A receipts;
- B disbursements;
- C distributions;
- D capital transactions and adjustments;
- E ending assets with carrying and estimated current values;
- known liabilities;
- significant non-accountable transactions;
- fiduciary/agent compensation;
- final plan of distribution when applicable;
- conditional notices selected by reviewed facts; and
- audit/provenance manifest for professional review.

Never generate a § 736.1008 limitation notice from a hard-coded report template. Notice eligibility, exact approved text, trust disclosure document, delivery relationship, and dates are separate workflow records.

Outputs:

- human-review PDF;
- professional-review workbook or structured JSON;
- validation report;
- masked audit manifest; and
- encrypted source package exported separately.

## 11. Security baseline

- Local encrypted matter vault; protect the key with Windows DPAPI.
- AES-GCM for sensitive blobs/fields with per-matter key separation.
- Random internal IDs and last-four account display.
- No names, values, descriptions, source text, or paths in telemetry.
- Sanitized synthetic data only in source control and remote CI.
- Authenticated backup/export and explicit retention/delete workflow.
- Append-only audit history for imports, edits, decisions, approvals, and releases.

## 12. Testing and legal quality system

### Required test layers

- cents/Decimal and balancing properties;
- parser/import contracts with exact source coverage;
- cash, quantity, lot, carrying-value, and valuation roll-forwards;
- effective-date and governing-directive precedence;
- decision table fixtures for every rule branch;
- negative fixtures for every missing factual predicate;
- semantic report JSON assertions;
- independent Summary recomputation outside production code; and
- rendered-page visual regression.

### Counsel-reviewed rule lifecycle

Each released rule pack records authority URL/document, publisher, retrieval date, source hash, citation, effective range, selection logic, decision tables, test fixtures, counsel reviewer, approval date, and supersession. The app ships reviewed packs and never silently changes legal logic from the network.

## 13. Delivery roadmap

### Milestone 1 — durable trust domain

- **Status: implemented and green.**
- Extract current proof into typed domain modules and SQLite migrations.
- Add append-only revisions, source store, and deterministic IDs.
- Enforce trust intake Gate 0.
- Acceptance: synthetic fixture reproduces the current snapshot semantically.

### Milestone 2 — transaction imports

- **Status: in progress; immutable generic CSV rows and exact single-file cash reconciliation are implemented.**
- CSV import mapping and bank/custody transaction-level parsers.
- Statement coverage, duplicates, transfers, and source viewer.
- Acceptance: no aggregates or residual plugs; cash reconciles exactly.

### Milestone 3 — brokerage/lot engine

- Trades, dividends, interest, fees, reinvestment, corporate actions, holdings.
- Lot selection, carrying-value relief, realized gains, quantity reconciliation.
- Acceptance: month-by-month cash/position/carrying roll-forward passes.

### Milestone 4 — Florida trust rule pack

- Implement the common tables in section 8.
- Add questionnaires, instrument overrides, approvals, and negative fixtures.
- Obtain Florida-counsel review and sign-off.
- Acceptance: every supported branch has approved authority, fixture, and expected rationale.

### Milestone 5 — professional report package

- Deterministic PDF/workbook/JSON renderers from immutable snapshots.
- Current-value/carrying-value, liabilities, non-accountable changes, final-plan logic.
- Counsel-approved notice components.
- Acceptance: semantic, arithmetic, accessibility, and visual golden tests pass.

### Milestone 6 — Windows pilot

- PySide6 exception-driven desktop workflow, encrypted vault, import wizard, review queue, backups, export.
- Pilot with synthetic matters and professionally reviewed de-identified matters.
- Acceptance: reviewers can reach every displayed amount's source, event, decision, rule, and approval in two interactions or fewer.

### Milestone 7 — market expansion

- Florida probate-estate production profile.
- Trust account connections after import/reconciliation reliability is proven.
- Additional states selected by customer demand, rule clarity, and counsel availability.
- Firm templates and portfolio dashboards remain presentation layers over jurisdiction rules, never substitutes for them.

## 14. Immediate coding-agent work order

1. Preserve the current synthetic Summary/Schedules A–E characterization and all Milestone 1 invariants.
2. Convert mapped bank/custody rows into reviewable canonical-event proposals without making legal allocation or schedule decisions.
3. Add explicit statement-period coverage, opening/closing balance, cross-file duplicate, and correction workflows.
4. Match internal transfers deterministically while preserving both source rows and preventing external receipt/disbursement duplication.
5. Add fictional multi-account and multi-period bank fixtures with exact cash reconciliation and fail-closed ambiguity cases.
6. Begin the generic brokerage/lot contract: trades, settlement cash, fees, income, positions, lots, carrying-value relief, and month-by-month reconciliation.
7. Expand the declarative Florida trust rule pack only with official-primary-source research, positive cases, and negative/fail-closed cases together.
8. Keep professional report rendering behind frozen snapshots; do not let report work bypass ingestion and reconciliation acceptance gates.

Do not begin automated legal-language generation, account aggregation APIs, tax-return preparation, or multi-state claims before the Florida trust decision tables are counsel-reviewed and the core reconciliations are independently proven.

## 15. Definition of a releasable draft

A document may be labeled a **Fiducia draft for professional review** only when:

- matter scope and governing facts are approved;
- all sources are hashed and coverage-complete;
- all events balance and reconcile to custody records;
- all assets/lots and carrying values roll forward;
- current valuations are complete and isolated;
- every amount has approved allocation and projection decisions;
- the applicable counsel-approved rule and report packs cover every event date;
- all blocking validations pass;
- the rendered artifact and structured snapshot hashes match; and
- no prohibited notice or cross-profile component is present.

Anything less is an extraction workpaper or exception report, not a fiduciary accounting.
