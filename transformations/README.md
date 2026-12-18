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

### In the IDE (dbt VS Code extension)

The devcontainer sets `dbt.targetName: fixture` (`.devcontainer/devcontainer.json`). The extension runs
its own binary (`~/.local/bin/dbt lsp`), not the `/usr/local/bin/dbt` wrapper that mints `GCS_TOKEN`, so on
`dev` it can't read the gs:// raw views: `TableNotFound (dbt0214)` on `dev.sprungjob_raw.*`, then
`Static analysis off: upstream failure` on every model, and no column lineage. On `fixture` the views read
local `testdata/raw`, no token needed. Once per fresh `.local/fixture.duckdb`: `make image fixture-build`.

View it: right-click a column in a model's SQL; the Lineage tab alone shows model lineage only.
IDE diagnostics and previews then run on fixture data, not real data. Logs: Output → dbt LSP / dbt LSP Trace.

Outside the IDE the dbt platform (Catalog) shows the graph; the open-source docs site does not.
