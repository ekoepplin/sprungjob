{# DuckDB GCS secret for the dev target (dbt v2 carries no profile-level secrets into the model
   connection — validated 2026-12-12). Staging models call it as a pre_hook under
   `{{ config(...) }}`; on BigQuery targets it is a no-op. Token: env GCS_TOKEN, short-lived
   (`gcloud auth application-default print-access-token`). #}
{% macro set_gcs_secret() %}
{% if target.type == 'duckdb' %}
    create or replace secret gcs_tok (type gcs, bearer_token '{{ env_var('GCS_TOKEN') }}')
{% endif %}
{% endmacro %}
{# Render the secret statement as a pre_hook. config() is evaluated when dbt renders the model's
   hooks, so the macro must be dispatched through config, not through the model body. #}
{% macro gcs_pre_hook() %}
{# A local raw_root (fixture build, #95) needs no secret and no GCS_TOKEN. Keyed on the token, not on
   var('raw_root'): `dbt compile --static-analysis strict` renders hooks without the --vars. #}
{% if target.type == 'duckdb' and env_var('GCS_TOKEN', '') %}
{{ set_gcs_secret() }}
{% endif %}
{% endmacro %}
