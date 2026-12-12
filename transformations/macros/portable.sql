{# Dialect-neutral SQL helpers (issue #39). dbt v2 does not transpile between dialects; every
   construct BigQuery-only gets a dispatch macro here. Validated 2026-12-12 on the real bucket. #}

{# JSON string field. BigQuery: json_value. DuckDB: ->> returns VARCHAR (json_value would give JSON). #}
{% macro json_str(col, path) %}
{{ return(adapter.dispatch('json_str')(col, path)) }}
{% endmacro %}
{% macro default__json_str(col, path) %}json_value({{ col }}, '{{ path }}'){% endmacro %}
{% macro duckdb__json_str(col, path) %}(cast({{ col }} ->> '{{ path }}' as varchar)){% endmacro %}

{# Naive local timestamp string -> instant, interpreted in tz. #}
{% macro local_ts(expr, tz) %}
{{ return(adapter.dispatch('local_ts')(expr, tz)) }}
{% endmacro %}
{% macro default__local_ts(expr, tz) %}timestamp(safe_cast({{ expr }} as datetime), '{{ tz }}'){% endmacro %}
{% macro duckdb__local_ts(expr, tz) %}timezone('{{ tz }}', try_cast({{ expr }} as timestamp)){% endmacro %}
