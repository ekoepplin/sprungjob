{{ config(**{"pre-hook": gcs_pre_hook()}) }}
with source as (
    select * from {{ source('jobsuche_raw', 'runs') }}
)

select
    run_id,
    started_at,
    cast(started_at as date) as run_date,
    root_total,
    slice,
    catalog_version,
    requests,
    status,
    _dlt_load_id        as load_id
from source
