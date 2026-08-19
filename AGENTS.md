# Fiducia coding-agent instructions

## Read first

Before editing, read these files completely and in order:

1. `README.md`
2. `docs/PRODUCT_VISION.md`
3. `docs/IMPLEMENTATION_HANDOFF.md`
4. `docs/LEGAL_AUTHORITY.md`
5. `docs/SYNTHETIC_TRUST_FIXTURE.md`
6. `docs/REFERENCE_OUTPUT_REVIEW.md`

Treat the product vision as the product-scope specification and the implementation handoff as the architecture/work-order specification. If code and documentation disagree, preserve the working characterization tests, identify the discrepancy, and correct it deliberately.

## Product boundary

- Fiducia is an auditable fiduciary-accounting platform, not a PDF filler or tax-return product.
- Florida trusts are the first executable vertical. Probate-estate support is a planned sibling profile over the same canonical ledger, not a currently completed product.
- The existing `fiducia/trust_pipeline.py` is a contained proof. Extract it incrementally behind characterization tests; do not expand it into a permanent monolith.
- Preserve the separation among source evidence, economic events/postings, income-principal allocation decisions, report projection decisions, carrying value, and estimated current value.
- Use `Decimal` for money. Never use binary floating point, balancing plugs, or a generic “other” category to force reconciliation.
- Unknown, unsupported, ambiguous, or factually incomplete inputs fail closed into explicit review blockers.
- Legal rules and report profiles are immutable, effective-dated, versioned packages. Rendering never performs legal or accounting decisions.
- Do not claim legal compliance. Current rule and report packs remain drafts pending qualified Florida-counsel review.

## Privacy and fixture rules

- Use only fictional data under `SampleMatters/` for development, tests, examples, logs, and prompts.
- `SampleEstates/` contains local source material and is strictly out of scope: do not inspect, parse, quote, copy, rename, modify, or commit it.
- Do not add real names, account identifiers, statement text, or source paths to the repository.
- Never edit files under a fixture's `Output/` directory manually; regenerate them through the CLI.

## Legal-change discipline

If changing legal selection logic, allocation rules, notices, or report requirements:

- verify against current official primary sources;
- record authority, publisher, retrieval date, effective range, and source hash where available;
- update the rule matrix, rule-pack metadata, positive fixtures, and negative/fail-closed fixtures together; and
- keep counsel approval separate from computational test status.

## Baseline verification

From the repository root, run:

```powershell
python -m unittest discover -s tests -v
python -m compileall -q fiducia tests
python -m fiducia.cli build SampleMatters\FloridaTrustSynthetic
```

The synthetic build must remain deterministic except for generation timestamps. All blocking validation gates must pass; its audit manifest must match every listed source and output hash.

## Current work order

Milestone 1 and the first narrow generic-CSV preservation slice are implemented. Continue Milestone 2: canonical bank/custody event proposals, statement coverage, duplicates across files, transfer matching, and exact fictional cash reconciliation. Then begin the brokerage/lot fixture work. Preserve semantic equality of the synthetic accounting. Do not start institution-specific parsers, direct account connections, automated legal-language generation, or desktop UI polish before the generic contracts are green.
