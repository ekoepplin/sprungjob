{# Dialect-neutral SQL helpers (issue #39). dbt v2 does not transpile between dialects; every
   construct BigQuery-only gets a dispatch macro here. Validated 2026-12-12 on the real bucket. #}

{# JSON string field. BigQuery: json_value. DuckDB: ->> returns VARCHAR (json_value would give JSON). #}
{% macro json_str(col, path) %}
{{ return(adapter.dispatch('json_str')(col, path)) }}
{% endmacro %}
{% macro default__json_str(col, path) %}json_value({{ col }}, '{{ path }}'){% endmacro %}
{# DuckDB: ->> works on a JSON-typed column; from_json materialises text so it works on any
   expression (unnest elements, JSON string values), where raw col ->> would fail to bind. #}
{% macro duckdb__json_str(col, path) %}(json_extract_string(cast({{ col }} as varchar), '{{ path }}')){% endmacro %}

{# Naive local timestamp string -> instant, interpreted in tz. #}
{% macro local_ts(expr, tz) %}
{{ return(adapter.dispatch('local_ts')(expr, tz)) }}
{% endmacro %}
{% macro default__local_ts(expr, tz) %}timestamp(safe_cast({{ expr }} as datetime), '{{ tz }}'){% endmacro %}
{% macro duckdb__local_ts(expr, tz) %}timezone('{{ tz }}', try_cast({{ expr }} as timestamp)){% endmacro %}

{# The date dbt's cross-db dateadd needs as its "from" date (SQL CURRENT_DATE in both dialects). #}
{% macro today() %}{{ dbt.current_timestamp() }}{% endmacro %}

{# Whole days back from a date expression. dbt.dateadd cannot take a negative interval literal on
   DuckDB (`interval -8 day` is a parser error), so the two dialects are spelled out. #}
{% macro date_sub_days(date, days) %}
{{ return(adapter.dispatch('date_sub_days')(date, days)) }}
{% endmacro %}
{% macro default__date_sub_days(date, days) %}date_sub(cast({{ date }} as date), interval {{ days | int }} day){% endmacro %}
{% macro duckdb__date_sub_days(date, days) %}(cast({{ date }} as date) - interval {{ days | int }} day){% endmacro %}

{# Whole days back from a timestamp, staying a timestamp. dbt.dateadd on BigQuery casts to DATETIME
   (datetime_add), and BigQuery won't compare TIMESTAMP with DATETIME (#42, run 49991980127). #}
{% macro ts_sub_days(ts, days) %}
{{ return(adapter.dispatch('ts_sub_days')(ts, days)) }}
{% endmacro %}
{% macro default__ts_sub_days(ts, days) %}timestamp_sub({{ ts }}, interval {{ days | int }} day){% endmacro %}
{% macro duckdb__ts_sub_days(ts, days) %}({{ ts }} - interval {{ days | int }} day){% endmacro %}

{# Booleans. #}
{% macro count_if(cond) %}
{%- set cond = cond | trim -%}
{{ return(adapter.dispatch('count_if')(cond)) }}
{% endmacro %}
{% macro default__count_if(cond) %}countif({{ cond }}){% endmacro %}
{% macro duckdb__count_if(cond) %}count(*) filter (where {{ cond }}){% endmacro %}

{# Cast to timestamp: BigQuery timestamp(x); DuckDB has no timestamp() function (parser error). #}
{% macro ts(expr) %}{{ return(adapter.dispatch('ts')(expr)) }}{% endmacro %}
{% macro default__ts(expr) %}timestamp({{ expr }}){% endmacro %}
{% macro duckdb__ts(expr) %}cast({{ expr }} as timestamp){% endmacro %}

{% macro any_value(col) %}
{{ return(adapter.dispatch('any_value')(col)) }}
{% endmacro %}
{% macro default__any_value(col) %}any_value({{ col }}){% endmacro %}
{% macro duckdb__any_value(col) %}any_value({{ col }}){% endmacro %}

{# Three-way if; DuckDB also accepts CASE WHEN (BigQuery needs IF()). #}
{% macro iff(cond, then, else) %}
{{ return(adapter.dispatch('iff')(cond, then, else)) }}
{% endmacro %}
{% macro default__iff(cond, then, other) %}if({{ cond }}, {{ then }}, {{ other }}){% endmacro %}
{% macro duckdb__iff(cond, then, other) %}case when {{ cond }} then {{ then }} else {{ other }} end{% endmacro %}

{# Calendar of dates between two date/timestamps. #}
{% macro date_range(start, end) %}
{{ return(adapter.dispatch('date_range')(start, end)) }}
{% endmacro %}
{% macro default__date_range(start, end) %}unnest(generate_date_array({{ start }}, {{ end }}, interval 1 day)){% endmacro %}
{% macro duckdb__date_range(start, end) %}unnest(generate_series(cast({{ start }} as date), cast({{ end }} as date), interval 1 day)){% endmacro %}

{# JSON array field, as a row per element. #}
{% macro json_array(col, path) %}
{{ return(adapter.dispatch('json_array')(col, path)) }}
{% endmacro %}
{% macro default__json_array(col, path) %}unnest(json_query_array({{ col }}, '{{ path }}')){% endmacro %}
{% macro duckdb__json_array(col, path) %}unnest(cast(json_extract({{ col }}, '{{ path }}') as json[])){% endmacro %}

{# The same with row numbers, 0-based on both targets (BigQuery: unnest(...) as loc with offset as loc_no;
   DuckDB: one lateral subquery, where unnest and generate_subscripts run side by side. Two unnests
   in FROM would be two lateral joins, i.e. a cross product: #83). #}
{% macro json_array_with_offset(col, path, item, n) %}
{{ return(adapter.dispatch('json_array_with_offset')(col, path, item, n)) }}
{% endmacro %}
{% macro default__json_array_with_offset(col, path, item, n) %}unnest(json_query_array({{ col }}, '{{ path }}')) as {{ item }} with offset as {{ n }}{% endmacro %}
{% macro duckdb__json_array_with_offset(col, path, item, n) %}
{%- set arr = "cast(json_extract(" ~ col ~ ", '" ~ path ~ "') as json[])" -%}
(select unnest({{ arr }}) as {{ item }}, generate_subscripts({{ arr }}, 1) - 1 as {{ n }}) as {{ item }}_unnested
{% endmacro %}

{# Timestamp type in the contract: DuckDB's timezone() yields TIMESTAMP WITH TIME ZONE. #}
{% macro ts_contract_type() %}
{{ return(adapter.dispatch('ts_contract_type')()) }}
{% endmacro %}
{% macro default__ts_contract_type() %}timestamp{% endmacro %}
{% macro duckdb__ts_contract_type() %}timestamp with time zone{% endmacro %}

{# Aggregate OR over booleans: BigQuery logical_or; DuckDB bool_or (BigQuery has no bool_or, #42). #}
{% macro bool_or(cond) %}{{ return(adapter.dispatch('bool_or')(cond)) }}{% endmacro %}
{% macro default__bool_or(cond) %}logical_or({{ cond }}){% endmacro %}
{% macro duckdb__bool_or(cond) %}bool_or({{ cond }}){% endmacro %}
