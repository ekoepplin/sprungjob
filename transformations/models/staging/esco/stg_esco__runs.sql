{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- One row per ESCO crawl (#184), complete or not. Rename only.
with source as (
    select * from {{ source('esco_raw', 'runs') }}
)

select
    run_id,
    version             as esco_version,
    started_at,
    finished_at,
    requests,
    skills              as skill_count,
    concepts            as concept_count,
    reported_total,
    status,
    _dlt_load_id        as load_id
from source
