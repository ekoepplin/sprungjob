{{
  config(
    materialized = 'table' if target.type == 'duckdb' else 'incremental',
    incremental_strategy = 'insert_overwrite',
    partition_by = {'field': 'observed_date', 'data_type': 'date'},
    cluster_by = ['job_id'],
    on_schema_change = 'fail'
  )
}}

-- One row per Job per cell fetch, only from dlt loads that completed (status = 0).
-- Paging drift can deliver a Job twice within one fetch: keep one row.

with completed_loads as (
    select load_id from {{ ref('stg_jobsuche__loads') }} where is_completed
),

fetches as (
    select * from {{ ref('stg_jobsuche__cell_fetches') }}
    {% if is_incremental() %}
    where fetched_date >= {{ date_sub_days(today(), var('lookback_days')) }}
    {% endif %}
),

observations as (
    select * from {{ ref('stg_jobsuche__job_observations') }}
    {% if is_incremental() %}
    -- constant expression on the Hive partition column, so BigQuery prunes dt folders
    where observed_date >= {{ date_sub_days(today(), var('lookback_days')) }}
    {% endif %}
)

select
    o.job_id,
    o.fetch_id,
    o.run_id,
    f.cell_id,
    f.kind,
    -- the fetch's time, not the page's: a sighting is one Job in one cell fetch, and the pipeline stamps
    -- the fetch after its last page. With page times a sighting lay before its own fetch, and
    -- job_presence_intervals took that fetch for "the next fetch of the cell" (#121).
    f.fetched_at,
    o.observed_date,
    -- geo fallback rows carry a radius-filtered subset of stellenlokationen: presence only, never a version
    if(f.kind = 'geo', null, o.payload_hash) as payload_hash,
    o.load_id
from observations o
join completed_loads l using (load_id)
join fetches f using (fetch_id)
qualify row_number() over (partition by o.job_id, o.fetch_id order by o.page, o.position) = 1
