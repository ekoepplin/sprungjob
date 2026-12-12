{{ config(**{"pre-hook": gcs_pre_hook()}) }}
with source as (
    select * from {{ source('jobsuche_raw', 'dlt_loads') }}
)

select
    load_id,
    status = 0          as is_completed,
    inserted_at         as completed_at
from source
