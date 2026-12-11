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
        json_value(payload, '$.stellenangebotsTitel')                         as title,
        json_value(payload, '$.hauptberuf')                                   as main_occupation,
        json_value(payload, '$.firma')                                        as employer_name,
        json_value(payload, '$.arbeitgeberKundennummerHash')                  as employer_hash,
        safe_cast(json_value(payload, '$.datumErsteVeroeffentlichung') as date) as first_published_on,
        -- BA sends a naive local timestamp; interpret it as Europe/Berlin
        timestamp(safe_cast(json_value(payload, '$.aenderungsdatum') as datetime), 'Europe/Berlin') as changed_at
    from source
)

select * from renamed
