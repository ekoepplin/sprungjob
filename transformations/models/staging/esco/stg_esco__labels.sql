{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- One row per German label of an ESCO skill per complete run (#184). Rename only.
with source as (
    select * from {{ source('esco_raw', 'labels') }}
)

select
    uri                 as esco_uri,
    version             as esco_version,
    run_id,
    label_de,
    label_type,
    fetched_at,
    _dlt_load_id        as load_id
from source
