"""dbt `target` stub for sqlfluff linting (issue #69). Loaded via
[sqlfluff:templater:jinja] library_path. The models only branch on
target.type (duckdb vs BigQuery); lint targets BigQuery."""

type = "bigquery"