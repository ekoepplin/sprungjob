{#- #198: the source below only ever holds hashes the table does not have yet, so the MERGE never
    matches and any target filter is safe. Without one, BigQuery bills every partition of the target
    (all columns, ~1.8 GiB) on each build; with it, only the lookback window. Anchored on a literal
    run date, not current_date(), so the filter is a constant BigQuery can prune on. dbt-bigquery
    has no `append` strategy. -#}
{%- set run_date = modules.datetime.datetime.now(modules.datetime.timezone.utc).strftime('%Y-%m-%d') %}
{{
  config(
    materialized = 'table' if target.type == 'duckdb' else 'incremental',
    incremental_strategy = 'merge',
    unique_key = 'payload_hash',
    incremental_predicates = [
      'DBT_INTERNAL_DEST.first_seen_date >= ' ~ date_sub_days("'" ~ run_date ~ "'", var('lookback_days'))
    ],
    partition_by = {'field': 'first_seen_date', 'data_type': 'date'},
    cluster_by = ['payload_hash'],
    on_schema_change = 'fail'
  )
}}

-- Each distinct payload once. Most daily observations repeat an existing payload,
-- so this stays far smaller than the observations.

with completed_loads as (
    select load_id from {{ ref('stg_jobsuche__loads') }} where is_completed
),

fetches as (
    select fetch_id from {{ ref('stg_jobsuche__cell_fetches') }} where kind != 'geo'
),

observations as (
    select * from {{ ref('stg_jobsuche__job_observations') }}
    {% if is_incremental() %}
    where observed_date >= {{ date_sub_days(today(), var('lookback_days')) }}
      and payload_hash not in (select payload_hash from {{ this }})
    {% endif %}
)

select
    o.payload_hash,
    any_value(o.job_id)         as job_id,
    any_value(o.payload)        as payload,
    min(o.fetched_at)           as first_seen_at,
    min(o.observed_date)        as first_seen_date
from observations o
join completed_loads using (load_id)
join fetches using (fetch_id)
group by o.payload_hash
