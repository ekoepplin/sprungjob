{# Payload extraction from a mapping (issue #67): the columns come from `vars.payload_fields`
   in dbt_project.yml (one line per JSON field: json_path -> column -> type -> models), not from
   hand-written SQL. Built on the portable macros in portable.sql (json_str, local_ts) and
   dbt.safe_cast, so it works on DuckDB and BigQuery alike. Timestamp fields are naive local
   timestamps from BA, interpreted as Europe/Berlin. A field with `default` is wrapped in
   coalesce(expr, default), e.g. is_career_changer_friendly. #}
{% macro payload_columns(payload_col, model) %}
{%- set ns = namespace(cols=[]) -%}
{%- for f in var('payload_fields') -%}
{%- if model in f.models -%}
{%- if f.type == 'string' -%}
{%- set expr = json_str(payload_col, f.json_path) | trim -%}
{%- elif f.type == 'timestamp' -%}
{%- set expr = local_ts(json_str(payload_col, f.json_path), 'Europe/Berlin') | trim -%}
{%- else -%}
{%- set expr = dbt.safe_cast(json_str(payload_col, f.json_path), api.Column.translate_type(f.type)) | trim -%}
{%- endif -%}
{%- if f.default is defined -%}
{%- set expr = 'coalesce(' ~ expr ~ ', ' ~ f.default ~ ')' -%}
{%- endif -%}
{%- set ns.cols = ns.cols + [expr ~ ' as ' ~ f.column] -%}
{%- endif -%}
{%- endfor -%}
{{ ns.cols | join(',\n        ') }}
{%- endmacro %}
{# The column names payload_columns() produces for a model, in the same order, each with a prefix:
   jobs_current selects the columns int_jobsuche__job_latest_payloads parsed (#198). #}
{% macro payload_column_names(model, prefix='') %}
{%- set ns = namespace(cols=[]) -%}
{%- for f in var('payload_fields') if model in f.models -%}
{%- set ns.cols = ns.cols + [prefix ~ f.column] -%}
{%- endfor -%}
{{ ns.cols | join(',\n        ') }}
{%- endmacro %}
