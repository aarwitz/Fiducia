# Generic mapped CSV intake

- **Implemented slice:** first narrow Milestone 2 boundary
- **Scope:** institution-neutral cash-row extraction and reconciliation only

`fiducia.ingestion.import_mapped_csv` requires an explicit, immutable `CsvMappingProfile` naming date, description, amount, optional external ID, and optional debit/credit columns. It never guesses column meaning.

For every import it:

1. hashes the complete CSV and creates immutable `SourceDocument` metadata with importer and mapping-profile versions;
2. preserves every raw field and `/rows/<n>` pointer in an immutable `ExtractedRecord`;
3. parses dates and cash with strict formats and exact `Decimal` arithmetic;
4. creates a deterministic identity from matter, account, profile, and external ID—or the exact normalized/raw row when no external ID exists;
5. aborts when the same deterministic row identity appears twice;
6. records the normalized row as `UNCLASSIFIED_REVIEW_REQUIRED`; and
7. proves `opening cash + every imported signed row = expected closing cash` exactly.

Any residual, missing mapped column, invalid date/direction, blank description, incomplete row, or duplicate aborts the complete import. There is no aggregate row, balancing plug, tolerance, or generic fallback classification.

The optional `DomainStore` argument writes the source and rows atomically into the append-only SQLite schema and verifies payload hashes and lineage. Replaying the exact source produces the same IDs and cannot create duplicate persisted revisions.

The fictional contract fixture is `SampleMatters/ImportFixtures/GenericCashCsv/generic_cash_transactions.csv`. Its five rows move cash from `$50,000.00` to `$48,500.00` exactly. It is a separate synthetic import matter, not evidence for the characterized trust build, and it does not change that matter's Summary or Schedules A-E.

Not implemented in this slice:

- economic-event or posting creation;
- transfer matching;
- income/principal or report projection;
- statement page/coverage workflow;
- holdings, lots, or corporate actions; or
- institution-specific mapping or parsing.

Those boundaries must remain fail-closed and follow the next work order in the implementation handoff.
