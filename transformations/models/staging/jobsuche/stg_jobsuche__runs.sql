with source as (
    select * from {{ source('jobsuche_raw', 'runs') }}
)

select
    run_id,
    started_at,
    date(started_at)    as run_date,
    root_total,
    slice,
    requests,
    _dlt_load_id        as load_id
from source
