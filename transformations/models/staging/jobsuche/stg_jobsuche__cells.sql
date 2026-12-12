{{ config(**{"pre-hook": gcs_pre_hook()}) }}
with source as (
    select * from {{ source('jobsuche_raw', 'cells') }}
)

select
    catalog_version,
    cell_id,
    slice,
    kind,
    params,
    planned_count,
    _dlt_load_id        as load_id
from source
