# Fiducia

Fiducia is an auditable fiduciary-accounting platform: ingest financial activity, preserve source evidence, apply effective-dated legal rule packs, reconcile carrying value and current value, and generate jurisdiction-specific review packages.

The first complete vertical is **Florida trust accounting** under Fla. Stat. §§ 736.0813, 736.08135, 736.1008, and the Florida Uniform Fiduciary Income and Principal Act in chapter 738. A Florida probate-estate profile is preserved in the design as the next sibling implementation over the same canonical ledger; it is not yet production-ready. The architecture is intentionally open to additional fiduciary types and state rule packs.

## What works now

The bundled fictional trust matter runs end to end:

- structured trust, beneficiary, directive, asset, transaction, and valuation facts;
- immutable source hashes and record pointers;
- balanced canonical postings;
- income/principal decisions with citations and rule-pack versions;
- independent projection into Summary and Schedules A-E;
- carrying-value, quantity, cash, current-value, and schedule reconciliation;
- a frozen report-snapshot hash and output audit manifest; and
- fail-closed review flags for unsupported or factually incomplete events.

Build it:

```powershell
python -m fiducia.cli build SampleMatters\FloridaTrustSynthetic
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

The fixture is computationally review-ready, but the installed rule pack and report language are explicitly marked **draft pending Florida-counsel approval**. Fiducia must never turn a passing calculation into an unsupported legal-compliance claim.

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

- [Implementation handoff](docs/IMPLEMENTATION_HANDOFF.md)
- [Florida legal authority and rule matrix](docs/LEGAL_AUTHORITY.md)
- [Synthetic trust fixture specification](docs/SYNTHETIC_TRUST_FIXTURE.md)
- [Florida trust sample-output review](docs/REFERENCE_OUTPUT_REVIEW.md)
- [Legacy ingestion audit](docs/PROTOTYPE_AUDIT.md)
- [Coding-agent handoff prompt](docs/CODEX_HANDOFF_PROMPT.md)

The legal sources and rule packs are effective-dated. A report crossing January 1, 2025 must select the applicable Florida income/principal law per event, not merely from the report end date.

## Handoff posture

The executable baseline is a deliberately small proof, not a production fiduciary-accounting system. Read `AGENTS.md` before changing it. Work only from synthetic fixtures in `SampleMatters`; local source documents in `SampleEstates` are out of scope and must not enter source control, tests, prompts, logs, or generated examples. The next implementation milestone is the durable typed domain and append-only SQLite persistence described in the implementation handoff.
