# Durable domain and SQLite schema

- **Introduced version:** Fiducia 0.4.0; current package version 0.5.0
- **Milestone:** 1 — durable trust domain
- **Legal posture:** computational implementation only; draft Florida rule and report packages remain pending qualified-counsel review

## Architecture actually implemented

`fiducia/domain` contains frozen dataclasses. `RecordMetadata` gives every revision a logical ID, deterministic UUID revision ID, revision number, schema version, UTC creation timestamp, optional predecessor, and approval status. `replacement()` creates a new revision and predecessor/correction lineage; it never mutates the prior value. `production_uuid()` is the random UUID entry point for identities that do not require replay stability.

The accounting boundaries are separate types:

- `SourceDocument` and `ExtractedRecord` preserve evidence, exact raw fields, JSON pointer, importer/parser identity and version, warnings, and corrections.
- `EconomicEvent` owns balanced `Posting` values. Postings do not contain income/principal or report-schedule fields.
- `AllocationDecision` owns income/principal splits, effective date, factual predicates, authority, rationale, rule-pack version, and review state.
- `ProjectionDecision` independently owns report profile and Schedule A-D placement.
- `AssetLot` and `CarryingValueEntry` own quantity and carrying-value provenance. A carrying entry with reason `market_movement` is rejected.
- `Valuation` owns dated estimated-current-value evidence and cannot alter carrying value.
- `ReportSnapshot` lists exact input revision IDs and package/harness hashes and must be created with `FROZEN` status.

`fiducia/application/durable_trust.py` is the boundary around the characterized `trust_pipeline.py` proof. It validates Gate 0 before allocation, translates characterized output to the typed records, writes and verifies a fresh SQLite build database, freezes the snapshot, and only then permits output rendering. This incremental boundary preserves the working calculations without expanding the proof module into the permanent data model.

## Gate 0

`enforce_gate0()` requires trust identity and Florida administration scope; current instrument/amendment coverage; trust status; trustee identity, authority and service period; accounting period/purpose; beneficiary income/principal interests; unitrust and power-to-adjust history; approved governing directives; approved account ownership and inclusion date; approved opening ledger; affirmative liability/non-accountable-change disclosures; and effective-dated law coverage.

Each blocker has a stable code, field, and actionable message. A blocked Gate 0 raises `TrustBuildError` before allocation, persistence, snapshot creation, or rendering. Unitrusts and exercised powers to adjust fail closed as unsupported by the current profile.

## Migrations

Migrations are ordered immutable `Migration` values in `fiducia/persistence/migrations.py`. `schema_migrations` records each applied version. A fresh database migrates from zero; rerunning migration is idempotent; and a version-1 database upgrades to version 2.

### Version 1 — `initial_append_ledger`

- `records`: common append-only envelope and canonical JSON payload for every typed revision. Unique `(record_type, logical_id, revision)` and predecessor constraints enforce ordered identity.
- `source_documents`: indexed immutable source metadata, SHA-256, safe filename/storage reference, and importer/parser versions.
- `extracted_records`: exact raw and normalized JSON, source revision, raw pointer, confidence, warnings, and correction lineage.

### Version 2 — `approval_snapshot_and_immutability`

- `approvals`: actor, action, date, rationale, authority, and immutable target revision.
- `report_snapshots`: frozen semantic snapshot hash and release status.
- update/delete prevention triggers on every specialized table and the common `records` envelope.

`DomainStore.append()` is idempotent only for the same deterministic revision ID and exact payload. A replacement must reference the immediately preceding revision of the same logical record. `verify_integrity()` independently recomputes every payload hash and traverses every predecessor chain.

Postings and all domain-specific fields are preserved inside canonical `records.payload_json`; the specialized source, approval, and snapshot tables add constraints and lookup indexes for security- and release-critical fields. SQLite money values are never used for arithmetic: exact decimal strings are serialized from typed `Decimal` values.

## Generated database

The synthetic build writes `SampleMatters/FloridaTrustSynthetic/Output/fiducia.sqlite` with 86 records:

| Record type | Count |
|---|---:|
| Matter | 1 |
| GoverningDirective | 3 |
| SourceDocument | 4 |
| ExtractedRecord | 18 |
| EconomicEvent | 10 |
| AssetLot | 4 |
| CarryingValueEntry | 17 |
| Valuation | 4 |
| AllocationDecision | 10 |
| ProjectionDecision | 10 |
| Approval | 4 |
| ReportSnapshot | 1 |

The database is a generated artifact and must not be edited manually. Rebuild it through the CLI.

## Verification contract

Run:

```powershell
python -m fiducia.cli build SampleMatters\FloridaTrustSynthetic
python -m fiducia.cli verify SampleMatters\FloridaTrustSynthetic
```

Verification recomputes every listed source/output SHA-256, each effective-dated package-definition SHA-256, the semantic snapshot SHA-256 from its constituent JSON artifacts, the persisted snapshot identity, all database payload hashes, and all revision chains. A passing result establishes computational integrity only; it does not establish legal compliance or authorize release.
