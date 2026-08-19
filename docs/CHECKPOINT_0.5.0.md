# Fiducia 0.5.0 checkpoint

- **Checkpoint date:** 2026-08-19
- **Checkpoint ID:** `milestone-1-plus-generic-csv-intake`
- **Pipeline:** `0.5.0-florida-trust-research`
- **SQLite schema:** version 2
- **Release posture:** research draft; not approved by qualified Florida counsel; legal reliance prohibited

## What this checkpoint establishes

Milestone 1 is the durable baseline for future work. The repository has frozen typed records for trust intake, source documents and exact extracted records, balanced economic events and postings, lots and carrying values, current valuations, income/principal allocation decisions, independent report projections, approvals, and report snapshots. SQLite migrations create an append-only store in which updates and deletes are rejected and corrected revisions retain their predecessor lineage.

Gate 0 blocks report eligibility before allocation or rendering when required legal-intake, beneficiary-interest, authority, ownership, opening-ledger, liability, or applicable-law facts are absent. Unsupported or discretionary matters fail closed for review. Passing these gates proves only that the encoded fictional fixture satisfies the encoded research rules.

The characterized fictional 2025 Florida trust still produces ten balanced events, ten allocation/projection decisions, eighteen passing validation gates, ending carrying value of `$116,250.00`, and estimated current value of `$120,675.00`. Its source-pointer-normalized Summary and Schedules A-E SHA-256 remains:

```text
7b4213327bbc9a39f9a1844422819f774326b82f82b07e22ac61650dbf61307e
```

The narrow generic CSV intake slice preserves exact raw rows and provenance, rejects deterministic duplicates, and requires exact cash reconciliation. It does not create canonical events, make income/principal decisions, choose report schedules, or contain institution-specific parsing.

## Regression contract

Every change after this checkpoint must keep the following gate green unless a deliberate, documented versioned change updates the corresponding characterization:

```powershell
python -m unittest discover -s tests -v
python -m compileall -q fiducia tests
python -m fiducia.cli build SampleMatters\FloridaTrustSynthetic
python -m fiducia.cli verify SampleMatters\FloridaTrustSynthetic
```

The release-checkpoint tests tie together package version, pipeline version, SQLite schema, the full accounting characterization hash, and the explicit non-legal release posture. GitHub Actions runs the complete gate on Windows with Python 3.11 and 3.13 and rejects any tracked file under `SampleEstates/`.

Money boundaries reject binary floats and fractional-cent values instead of rounding them implicitly. Source metadata rejects local absolute paths and parent-directory traversal. Migration startup rejects unknown, renamed, noncontiguous, or downgrade histories rather than treating a malformed database as current.

## Privacy and professional boundary

Only fictional `SampleMatters/` data belongs in source control, tests, logs, and generated examples. Local `SampleEstates/` source material is ignored and is not part of this checkpoint. No passing software test establishes that source evidence was professionally reviewed, that an accounting is ready to release, or that the draft Florida rule and report packages comply with current law.

## Exact next work order

1. Turn generic bank/custody rows into explicit reviewed canonical-event proposals.
2. Add statement-period coverage, duplicate-across-files, and two-sided transfer matching.
3. Add richer fictional multi-period bank and brokerage fixtures with exact cash, position, lot, and carrying-value reconciliation.
4. Expand the effective-dated Florida decision tables branch by branch with positive and fail-closed negative fixtures.
5. Build deterministic professional PDF/workbook renderers from frozen snapshots and obtain qualified accounting and Florida-counsel review before any production-release claim.
