{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- One row per careers source per run (#215): did the source load, and is its snapshot complete?
-- status: ok | blocked | schema_drift | failed; only `ok` runs loaded postings.
with source as (
    select * from {{ source('careers_raw', 'source_runs') }}
)

select
    source_id,
    run_id,
    ats,
    params              as params_json,
    status,
    fetched,
    reported_total,
    complete            as is_complete,
    error,
    started_at,
    finished_at,
    dt                  as fetched_date,
    _dlt_load_id        as load_id
from source
