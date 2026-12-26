{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- One row per ESCO skills-hierarchy concept per complete run (#184). Rename only.
with source as (
    select * from {{ source('esco_raw', 'concepts') }}
)

select
    uri                 as esco_uri,
    version             as esco_version,
    run_id,
    preferred_label_de,
    code                as hierarchy_code,
    broader_uris        as broader_uris_json,
    fetched_at,
    _dlt_load_id        as load_id
from source
