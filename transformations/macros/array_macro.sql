{# Array helpers for dialect-portable SQL (#39); the Job tag list (#144) is the first use.
   Both dialects keep NULL elements, and both skip them when joining. #}

{# Array literal from expressions. BigQuery has no array_construct (Snowflake): it failed the
   prod build on 2026-12-19 with dbt0209. BigQuery uses the bracket literal; its NULL elements are
   allowed inside the query and skipped by array_to_string. #}
{% macro array_of(x) %}
{{ return(adapter.dispatch('array_of')(x)) }}
{% endmacro %}
{% macro default__array_of(x) %}[{{ x | join(', ') }}]{% endmacro %}
{% macro duckdb__array_of(x) %}list_value({{ x | join(', ') }}){% endmacro %}

{# Join array elements with sep, skipping NULL elements. #}
{% macro array_join(arr, sep) %}
{{ return(adapter.dispatch('array_join')(arr, sep)) }}
{% endmacro %}
{% macro default__array_join(arr, sep) %}array_to_string({{ arr }}, {{ sep }}){% endmacro %}
{% macro duckdb__array_join(arr, sep) %}array_to_string({{ arr }}, {{ sep }}){% endmacro %}

{# Comma-joined tag string. The separator is rendered here, not by the caller: a `","` passed
   from a model is parsed by Jinja as the list separator and vanishes. #}
{% macro tag_join(arr) %}
{{ return(adapter.dispatch('tag_join')(arr)) }}
{% endmacro %}
{% macro default__tag_join(arr) %}array_to_string({{ arr }}, ','){% endmacro %}
{% macro duckdb__tag_join(arr) %}array_to_string({{ arr }}, ','){% endmacro %}

{# One row per `|`-separated part of a string column, in FROM after a comma: `from t, {{ pipe_split_rows('col', 'part') }}`,
   then read `part`. The seeds keep synonym lists `|`-separated (#184). The separator lives here, not in the
   caller (see tag_join). BigQuery: unnest(split()) as alias. DuckDB: the alias needs a column list. #}
{% macro pipe_split_rows(col, alias) %}
{{ return(adapter.dispatch('pipe_split_rows')(col, alias)) }}
{% endmacro %}
{% macro default__pipe_split_rows(col, alias) %}unnest(split({{ col }}, '|')) as {{ alias }}{% endmacro %}
{% macro duckdb__pipe_split_rows(col, alias) %}unnest(string_split({{ col }}, '|')) as {{ alias }}_t({{ alias }}){% endmacro %}

{# `|`-joined, sorted aggregate of a string column, the inverse of pipe_split_rows; the web export of
   the skill directory (#184) keeps label lists this way. Same syntax in both dialects; the separator
   lives here so callers cannot drift from pipe_split_rows. #}
{% macro pipe_agg(col) %}
{{ return(adapter.dispatch('pipe_agg')(col)) }}
{% endmacro %}
{% macro default__pipe_agg(col) %}string_agg({{ col }}, '|' order by {{ col }}){% endmacro %}
