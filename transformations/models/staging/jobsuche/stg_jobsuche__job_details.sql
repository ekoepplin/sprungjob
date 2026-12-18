{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- One row per fetched Job detail (#141), as delivered. Rename + cast only.
-- The payload's `description` column contains personal data (contact details in free text);
-- it is tagged PII in the data contract until the masking iteration lands.
with source as (
    select * from {{ source('jobsuche_raw', 'job_details') }}
),

renamed as (
    select
        referenznummer                                                        as job_id,
        run_id,
        fetch_id,
        _dlt_load_id                                                          as load_id,
        dt                                                                    as fetched_date,
        fetched_at,
        priority,
        status,
        payload,
        payload_hash,
        {{ payload_columns('payload', 'stg_jobsuche__job_details') }}
    from source
)

select * from renamed
