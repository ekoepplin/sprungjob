{{
  config(
    materialized = 'table' if target.type == 'duckdb' else 'incremental',
    incremental_strategy = 'merge',
    unique_key = 'job_id',
    cluster_by = ['job_id'],
    on_schema_change = 'fail'
  )
}}

-- The most recent payload of every Job ever seen (one row per Job). Keeps jobs_current
-- cheap: it reads ~1M payloads instead of the whole payload history.
-- The payload is parsed here, once per new payload, not on every build (#198): the mapped fields
-- (vars.payload_fields), the apply URL and the locations as a small JSON array. The full payload is
-- not kept; it stays in int_jobsuche__job_payloads (payload_hash). jobs_current and job_locations
-- read these narrow columns, and the MERGE no longer rewrites ~1.4 GiB of JSON.
-- A payload from a slice/group/delta fetch always wins over a geo one: geo rows carry a
-- radius-filtered subset of stellenlokationen. Jobs only ever reached by the geo fallback
-- keep their geo payload (#71), flagged by is_geo_payload.

with completed_loads as (
    select load_id from {{ ref('stg_jobsuche__loads') }} where is_completed
),

fetches as (
    select fetch_id, kind = 'geo' as is_geo from {{ ref('stg_jobsuche__cell_fetches') }}
),

observations as (
    select * from {{ ref('stg_jobsuche__job_observations') }}
    {% if is_incremental() %}
    where observed_date >= {{ date_sub_days(today(), var('lookback_days')) }}
    {% endif %}
)

select
    o.job_id,
    o.payload_hash,
    o.fetched_at as payload_fetched_at,
    f.is_geo     as is_geo_payload,
    {{ payload_columns('o.payload', 'int_jobsuche__job_latest_payloads') }},
    coalesce({{ json_str("o.payload", "$.externeURL") }},
             concat('https://www.arbeitsagentur.de/jobsuche/jobdetail/', o.job_id)) as apply_url,
    {{ json_fragment("o.payload", "$.stellenlokationen") }}                       as locations_json
from observations o
join completed_loads using (load_id)
join fetches f using (fetch_id)
{% if is_incremental() %}
left join {{ this }} t using (job_id)
where t.job_id is null
   or (not f.is_geo and t.is_geo_payload)
   or (f.is_geo = t.is_geo_payload and o.fetched_at > t.payload_fetched_at)
{% endif %}
qualify row_number() over (partition by o.job_id order by f.is_geo, o.fetched_at desc, o.page, o.position) = 1
