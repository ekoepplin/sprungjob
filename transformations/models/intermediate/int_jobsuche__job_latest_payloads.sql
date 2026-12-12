{{
  config(
    materialized = 'table' if target.type == 'duckdb' else 'incremental',
    incremental_strategy = 'merge',
    unique_key = 'job_id',
    cluster_by = ['job_id'],
    on_schema_change = 'fail'
  )
}}

-- The most recent full payload of every Job ever seen (one row per Job). Keeps jobs_current
-- cheap: it reads ~1M payloads instead of the whole payload history.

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
    {% endif %}
)

select
    o.job_id,
    o.payload_hash,
    o.payload,
    o.fetched_at as payload_fetched_at
from observations o
join completed_loads using (load_id)
join fetches using (fetch_id)
{% if is_incremental() %}
left join {{ this }} t using (job_id)
where t.job_id is null or o.fetched_at > t.payload_fetched_at
{% endif %}
qualify row_number() over (partition by o.job_id order by o.fetched_at desc, o.page, o.position) = 1
