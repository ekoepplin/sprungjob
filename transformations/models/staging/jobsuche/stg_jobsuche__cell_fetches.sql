{{ config(**{"pre-hook": gcs_pre_hook()}) }}
with source as (
    select * from {{ source('jobsuche_raw', 'fetches') }}
)

select
    fetch_id,
    run_id,
    cell_id,
    kind,
    params,
    reported_count,
    fetched_rows,
    unique_rows,
    complete            as is_complete,
    fetched_at,
    _dlt_load_id        as load_id,
    dt                  as fetched_date
from source
