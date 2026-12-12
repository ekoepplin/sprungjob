{{
  config(
    materialized = 'table' if target.type == 'duckdb' else 'incremental',
    incremental_strategy = 'merge',
    unique_key = 'payload_hash',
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
    where observed_date >= {{ dbt.dateadd('day', -var('lookback_days') | int, today()) }}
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
