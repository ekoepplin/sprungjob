{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- One row per ESCO skill per complete run (#184). Rename only; label arrays stay JSON text,
-- the labels source has them one row per label.
with source as (
    select * from {{ source('esco_raw', 'skills') }}
)

select
    uri                 as esco_uri,
    version             as esco_version,
    run_id,
    preferred_label_de,
    description_de,
    skill_type          as esco_skill_type,
    reuse_level         as esco_reuse_level,
    broader_uris        as broader_uris_json,
    status              as esco_status,
    fetched_at,
    _dlt_load_id        as load_id
from source
