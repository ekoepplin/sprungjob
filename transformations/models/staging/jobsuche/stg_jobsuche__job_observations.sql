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
        {{ json_str('payload', '$.stellenangebotsTitel') }}                         as title,
        {{ json_str('payload', '$.hauptberuf') }}                                   as main_occupation,
        {{ json_str('payload', '$.firma') }}                                        as employer_name,
        {{ json_str('payload', '$.arbeitgeberKundennummerHash') }}                  as employer_hash,
        {{ dbt.safe_cast(json_str('payload', '$.datumErsteVeroeffentlichung'), api.Column.translate_type('date')) }} as first_published_on,
        -- BA sends a naive local timestamp; interpret it as Europe/Berlin
        {{ local_ts(json_str('payload', '$.aenderungsdatum'), 'Europe/Berlin') }} as changed_at
    from source
)

select * from renamed
