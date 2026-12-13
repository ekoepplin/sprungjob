{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- One row per Job per page fetch, as delivered. Rename + cast only (staging rules: no joins, no aggregation).
with source as (
    select * from {{ source('jobsuche_raw', 'jobs') }}
),

renamed as (
    select
        referenznummer                                                        as job_id,
        run_id,
        fetch_id,
        _dlt_load_id                                                          as load_id,
        dt                                                                    as observed_date,
        fetched_at,
        page,
        position,
        entfernung                                                            as distance_km,
        payload,
        payload_hash,
        {{ payload_columns('payload', 'stg_jobsuche__job_observations') }}
    from source
)

select * from renamed
