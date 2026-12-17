{# Portable quantile helpers for the fill-rate drift test (#124). dbt v2 does not transpile, so
   every construct that differs between DuckDB (dev, fixture) and BigQuery (prod) gets a dispatch
   here, as in portable.sql.

   `median` and `quantile_cont` are DuckDB functions; BigQuery has neither as an aggregate. The
   BigQuery spelling interpolates between the two surrounding sorted values, which is what
   quantile_cont does, so both targets compute the same number.

   The BigQuery form is a scalar subquery over the relation the column comes from, so it takes the
   relation as an argument rather than reading the column name alone. #}

{# The median of `col` in `rel`. #}
{% macro median(rel, col) %}
{{ return(adapter.dispatch('median')(rel, col)) }}
{% endmacro %}
{% macro duckdb__median(rel, col) %}median({{ col }}){% endmacro %}
{% macro default__median(rel, col) %}{{ quantile_cont(rel, col, 0.5) }}{% endmacro %}

{# The p-quantile of `col` in `rel`, p in [0, 1]. BigQuery has no quantile aggregate:
   percentile_cont is a window function returning one value per row, so the sorted array is built
   once and indexed with linear interpolation between the two surrounding values. #}
{% macro quantile_cont(rel, col, p) %}
{{ return(adapter.dispatch('quantile_cont')(rel, col, p)) }}
{% endmacro %}
{% macro duckdb__quantile_cont(rel, col, p) %}quantile_cont({{ col }}, {{ p }}){% endmacro %}
{% macro default__quantile_cont(rel, col, p) %}
{%- set lo = "cast(floor(" ~ p ~ " * (n - 1)) as int64)" -%}
{%- set hi = "cast(ceil(" ~ p ~ " * (n - 1)) as int64)" -%}
{%- set frac = "(" ~ p ~ " * (n - 1) - floor(" ~ p ~ " * (n - 1))" ~ ")" -%}
(select (arr)[safe_offset({{ lo }})]
        + ((arr)[safe_offset({{ hi }})] - (arr)[safe_offset({{ lo }})]) * {{ frac }}
 from (select array_agg({{ col }} order by {{ col }}) as arr, count(*) as n from {{ rel }}))
{%- endmacro %}