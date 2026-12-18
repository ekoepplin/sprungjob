# Transformations

DBT project for Sprungjob transformations (see `docs/adr/0003-data-pipeline-and-dbt-live-in-sprungjob.md`).
Its own project root: `dbt_project.yml` and `profiles.yml` live here, not under `data/`.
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
