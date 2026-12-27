# Transformations

DBT project for Sprungjob transformations (see `docs/adr/0003-data-pipeline-and-dbt-live-in-sprungjob.md`).
Its own project root: `dbt_project.yml` and `profiles.yml` live here, not under `data/`.

## Prod builds and scan volume (#198, as of 2026-12-27)

BigQuery stops all queries of the project at 50 GiB billed per day (quota `QueryUsagePerDay`; the day
is Pacific time and resets at 08:00 UTC). The nightly full build (`jobsuche.yml` → `dbt-bigquery.yml`)
billed 8.8 GiB on 2026-12-27, before the Phase 2 change below.

- **Manual prod build:** `gh workflow run dbt-bigquery.yml -f select=<changed model>+` (input `select`
  is required; `select=all` = full build). Add `-f full_refresh=true` only after a schema or logic
  change of an incremental model. Three full manual builds on 2026-12-26 used up the quota.
- **Bytes billed per build:** the step summary "Bytes billed" of each `dbt-bigquery` run lists the total
  and the 15 most expensive nodes (`scripts/bytes_billed_report.py`), with a warning above 10 GiB.
  dbt 2.0.19 reports no bytes itself, so the script looks up `totalBytesBilled` of every node's
  `job_id`. It is a lower bound (temp tables before a MERGE are missing); Cloud Monitoring
  `bigquery.googleapis.com/query/scanned_bytes_billed` has the full figure, hours later.
- **Keep scans narrow:**
  - Parse JSON once: the search fields are extracted in `int_jobsuche__job_latest_payloads`
    (`vars.payload_fields`, `payload_columns()`); marts read those columns (`payload_column_names()`),
    never the payload again.
  - Incremental MERGE targets get `incremental_predicates` where a target filter is safe
    (`int_jobsuche__job_payloads`: the source never holds an existing hash). Use a literal date, not
    `current_date()`, so BigQuery prunes partitions. dbt-bigquery has no `append` strategy.

## Column-level lineage

dbt v2 writes column lineage only under `static_analysis: strict` (set in `dbt_project.yml`, and passed
as `--static-analysis strict` on the command line) together with `--generate-info-schema`. Strict mode
needs every source to resolve to a real relation, so the DuckDB targets read the raw files through
views in `sprungjob_raw`, created by `dbt run-operation create_raw_views` (`macros/raw_views.sql`).

    make image fixture-build lineage    # offline, no GCP

On the `dev` target (real gs://), create the views once per `.local/dev.duckdb`:
`dbt run-operation create_raw_views`, then `dbt compile --static-analysis strict --generate-info-schema`.
The prod BigQuery target resolves its sources as external tables and needs no extra step.

Result: `target/info_schema/v1/dbt.column_lineage.parquet`, one row per parent column -> child column
(`evolution`: `scan` = column only read, e.g. a join or filter key; `mod` = value flows into the child).
Query it with DuckDB:

    select * from read_parquet('target/info_schema/v1/dbt.column_lineage.parquet')
    where child_node_unique_id = 'model.sprungjob.jobs_current' and child_column_name = 'salary_from';

In the IDE (dbt VS Code extension): right-click a model's SQL → **dbt: View Lineage → Show column lineage**.
The devcontainer points the extension at the `fixture` target, because the extension runs its own dbt
without the token-minting wrapper. Requirements, IDE setup and troubleshooting: [COLUMN-LINEAGE.md](COLUMN-LINEAGE.md).
