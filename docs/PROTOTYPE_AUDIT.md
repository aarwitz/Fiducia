# Legacy ingestion audit

**Audit date:** 2026-08-13  
**Scope:** original PDF statement-extraction prototype  
**Disposition:** contained research utility; excluded from the structured trust build

## Conclusion

The original program demonstrates statement text extraction and source hashing, but it is not a canonical fiduciary-accounting engine. Its generated data must never be used as a legal fixture or compliance baseline.

The work worth preserving is limited to:

- immutable file hashing;
- basic statement-period and balance extraction;
- masked account identifiers;
- arithmetic and month-to-month continuity checks; and
- fail-closed residual reporting added during containment.

The new `fiducia.trust_pipeline` does not consume this prototype. It begins from explicit synthetic trust, directive, opening-asset, transaction, and valuation facts.

## Architectural defects contained

| Severity | Finding | Required production correction |
|---|---|---|
| P0 | Monthly account aggregates replace individual transactions | Import every transaction with source-level evidence and prove coverage |
| P0 | Legal ownership and matter scope are inferred from folder placement | Require approved ownership, inclusion date, governing instrument, fiduciary, and period facts |
| P0 | First observed statement value is treated as an opening fiduciary balance | Begin from an approved inventory or prior-accounting asset ledger |
| P0 | Market value is conflated with carrying value | Maintain separate asset/lot carrying-value and current-valuation ledgers |
| P0 | Unrealized market movement is treated as reportable capital gain/loss | Keep valuation bridges outside realized fiduciary income/principal and Schedule D gain/loss |
| P0 | Parser residuals can make arithmetic appear complete | Residuals block ingestion and report release; never use balancing plugs |
| P0 | One field conflates schedule placement and income/principal character | Persist independent, splittable allocation and projection decisions |
| P0 | Schedule E is account-level | Reconcile and disclose each asset/lot with carrying and estimated current values |
| P1 | Internal transfers are not linked | Pair transfer sides and prevent manufactured external activity |
| P1 | Rule metadata is a label rather than a reviewed rule pack | Store effective dates, authorities, source hashes, version, decision tables, tests, and counsel approval |
| P1 | Tests cover only trivial parsing | Add accounting properties, rule fixtures, negative cases, and semantic/rendered golden reports |

## Reconciliation distinction

Four results must remain separate:

1. document/import coverage;
2. cash and holdings reconciliation to custodians;
3. asset/lot carrying-value and quantity roll-forward; and
4. fiduciary report Summary-to-ending-assets reconciliation.

A statement equation can pass while extraction is incomplete. A report equation can pass while ownership or legal classification is wrong. Fiducia requires every layer to pass independently.

## Containment contract

The legacy command remains available only as `legacy-statement-extract`. It must continue to emit `BLOCKED_RESEARCH_ONLY`, prohibit professional reliance, keep aggregate activity unclassified, isolate valuation movement, and surface all residuals. New features must be implemented in the canonical domain and rule/report profiles, not added to the legacy pipeline.
