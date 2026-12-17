{{
  config(
    partition_by = {'field': 'build_date', 'data_type': 'date'},
    cluster_by = ['column_name']
  )
}}

-- One row per build day and per column that has a fill-rate test today: the fill rate of that column
-- in the current stock (#124). This is the history the fill_rate_within_iqr drift test reads; the
-- fixed floors in _marts__models.yml only catch a field BA dropped or renamed outright.
--
-- The rate is measured on `jobs_current`, the whole active stock, not on a single fetch: a change in
-- the slice mix must not move it.
--
-- A table, rebuilt every run: 21 rows a day, and the history is only as long as the days the table
-- has been built. Incremental would need an incremental strategy, and the two adapters do not share
-- one (`delete+insert` is not in dbt-bigquery, `insert_overwrite` is not in dbt-duckdb), so a table
-- is the one spelling that runs on both. A rebuild also means a re-run cannot duplicate a day.

{# The columns whose fill rate is measured, from vars.fill_rate_columns in dbt_project.yml: the same
   list the fill-rate tests in _marts__models.yml guard. It is a var, not read from the graph:
   dbt 2.0.19 renders model SQL with graph.nodes empty, so a model cannot see its own tests (#124). #}
{%- set tested = var('fill_rate_columns', []) -%}

{# An empty list means the var and the fill-rate tests have drifted apart, and every column then
   silently leaves the history. Fail the build instead. #}
{%- if not tested -%}
{{ raise_compiler_error('fct_daily_fill_rates: vars.fill_rate_columns is empty; set it to the jobs_current columns'
     ~ ' that carry a fill-rate test in _marts__models.yml (#124).') }}
{%- endif -%}

with base as (
    select * from {{ ref('jobs_current') }}
),

-- One pass over the stock; every measured column is then unpivoted from this single row.
counts as (
    select
        count(*)                                   as n_rows,
        {%- for c in tested %}
        {{ count_if(c ~ ' is not null') }}         as n_{{ c }}{{ ',' if not loop.last }}
        {%- endfor %}
    from base
),

measured as (
    select
        cast({{ dbt.date_trunc('day', dbt.current_timestamp()) }} as date)   as build_date,
        {%- for c in tested %}
        cast(n_{{ c }} as {{ dbt.type_numeric() }}) / nullif(n_rows, 0)    as rate_{{ c }}{{ ',' if not loop.last }}
        {%- endfor %}
    from counts
)

{%- for c in tested %}
select build_date, '{{ c }}' as column_name, rate_{{ c }} as fill_rate from measured
{%- if not loop.last %} union all{% endif %}
{%- endfor %}
