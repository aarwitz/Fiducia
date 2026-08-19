# Fiducia

Fiducia is an auditable fiduciary-accounting platform: ingest financial activity, preserve source evidence, apply effective-dated legal rule packs, reconcile carrying value and current value, and generate jurisdiction-specific review packages.

The complete first product target is **Florida trust accounting**, from bank and brokerage evidence through professional reports and workpapers comparable in function to GEMAcct. The executable code is still a research-stage subset, not a completed product. It is built around Fla. Stat. §§ 736.0813 and 736.08135, the conditional limitation/discharge workflows in §§ 736.1008 and 736.10081, and the Florida Uniform Fiduciary Income and Principal Act in chapter 738. Florida probate estates remain a later sibling profile over the same canonical ledger.

Read the [product vision](docs/PRODUCT_VISION.md) for the exact scope, report target, intake strategy, release states, and definition of completion.

## Current checkpoint

Version `0.5.0` is the tagged Milestone 1 durable-trust baseline plus the narrow generic CSV intake boundary. Its package, pipeline, SQLite schema, accounting characterization hash, and non-legal release posture are guarded together by tests and the GitHub quality gate. See [Checkpoint 0.5.0](docs/CHECKPOINT_0.5.0.md) and the [changelog](CHANGELOG.md).

## What works now

The bundled fictional trust matter runs end to end:

- structured trust, beneficiary, directive, asset, transaction, and valuation facts;
- immutable source hashes and record pointers;
- balanced canonical postings;
- income/principal decisions with citations and rule-pack versions;
- independent projection into Summary and Schedules A-E;
- carrying-value, quantity, cash, current-value, and schedule reconciliation;
- a frozen report-snapshot hash and output audit manifest;
- a versioned, append-only SQLite domain store with deterministic revision IDs;
- Gate 0 legal-intake and ownership enforcement before accounting; and
- fail-closed review flags for unsupported or factually incomplete events.

Build it:

```powershell
python -m fiducia.cli build SampleMatters\FloridaTrustSynthetic
python -m fiducia.cli verify SampleMatters\FloridaTrustSynthetic
```

Verify the baseline:

```powershell
python -m unittest discover -s tests -v
python -m compileall -q fiducia tests
```

Outputs are written to `SampleMatters/FloridaTrustSynthetic/Output`:

- `canonical-ledger.json`
- `allocation-decisions.json`
- `validation.json`
- `florida-trust-accounting.json`
- `florida-trust-accounting.md`
- `audit-manifest.json`
- `fiducia.sqlite`

The SQLite artifact contains immutable revisions of the matter facts, sources and raw records, events and postings, asset/carrying-value/valuation ledgers, independent allocation and report-projection decisions, approvals, and frozen report snapshot. `verify` independently recomputes every manifest file hash, rule/report package hash, semantic snapshot hash, and database lineage/hash invariant.

The fixture is **computationally validated synthetic research data**. It is not professionally review-ready or legally releasable: its evidence labels and approvals are invented, and the installed rule pack and report language have not been approved by qualified Florida counsel. Fiducia must never turn a passing calculation into an unsupported professional-readiness or legal-compliance claim.

## Generic CSV intake boundary

The first narrow Milestone 2 slice is available as `fiducia.ingestion.import_mapped_csv`. A caller supplies an immutable `CsvMappingProfile`; the importer hashes the CSV, preserves every exact raw row and pointer, creates deterministic row identities, rejects duplicate external IDs, records exact signed `Decimal` cash deltas, and requires an exact opening-plus-activity-to-closing cash reconciliation. Imported rows remain explicitly unclassified review inputs. The importer does not infer event types, income/principal allocation, schedule placement, transfers, or legal treatment, and it has no institution-specific behavior.

## Product architecture

```text
Financial documents and approved matter facts
                    ↓
        Canonical events and postings
                    ↓
     Carrying-value and valuation ledgers
                    ↓
 Effective-dated jurisdiction rule decisions
                    ↓
       Immutable validated snapshot
                    ↓
 Trust | Probate estate | Future state profiles
```

## Controlling documentation

- [Checkpoint 0.5.0 and regression contract](docs/CHECKPOINT_0.5.0.md)
- [Implementation handoff](docs/IMPLEMENTATION_HANDOFF.md)
- [Product vision and Florida end state](docs/PRODUCT_VISION.md)
- [Florida legal authority and rule matrix](docs/LEGAL_AUTHORITY.md)
- [Synthetic trust fixture specification](docs/SYNTHETIC_TRUST_FIXTURE.md)
- [Florida trust sample-output review](docs/REFERENCE_OUTPUT_REVIEW.md)
- [Legacy ingestion audit](docs/PROTOTYPE_AUDIT.md)
- [Coding-agent handoff prompt](docs/CODEX_HANDOFF_PROMPT.md)

The legal sources and rule packs are effective-dated. A report crossing January 1, 2025 must select the applicable Florida income/principal law per event, not merely from the report end date.

## Handoff posture

The executable baseline includes the Milestone 1 durable typed domain and append-only SQLite persistence plus the first narrow generic-CSV preservation/reconciliation slice. The current work order is generic bank/custody event proposals, statement coverage, cross-file duplicates, transfer matching, and richer fictional brokerage/lot reconciliation. The characterized accounting engine remains contained in `fiducia/trust_pipeline.py` while new work crosses typed records and persistence in `fiducia/domain`, `fiducia/application`, and `fiducia/persistence`. Read `AGENTS.md` before changing it. Tracked development, tests, prompts, logs, and examples must use synthetic fixtures in `SampleMatters`. Private local source documents in `SampleEstates` are strictly out of scope and must never enter source control.
