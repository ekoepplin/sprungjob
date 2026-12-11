{{
  config(
    cluster_by = ['region', 'main_occupation']
  )
}}

-- Every Job that is listed right now, with its latest content. This is what the app reads.

with active as (
    select job_id, first_seen_at, last_seen_at
    from {{ ref('job_presence_intervals') }}
    where status = 'active'
),

latest as (
    select job_id, valid_from
    from {{ ref('job_versions') }}
    where is_latest
),

payloads as (
    select job_id, payload from {{ ref('int_jobsuche__job_latest_payloads') }}
)

select
    a.job_id,
    json_value(p.payload, '$.stellenangebotsTitel')                               as title,
    json_value(p.payload, '$.firma')                                              as employer_name,
    json_value(p.payload, '$.arbeitgeberKundennummerHash')                        as employer_hash,
    json_value(p.payload, '$.hauptberuf')                                         as main_occupation,
    json_value(p.payload, '$.stellenlokationen[0].adresse.region')                as region,
    json_value(p.payload, '$.stellenlokationen[0].adresse.plz')                   as postal_code,
    json_value(p.payload, '$.stellenlokationen[0].adresse.ort')                   as city,
    safe_cast(json_value(p.payload, '$.datumErsteVeroeffentlichung') as date)     as first_published_on,
    timestamp(safe_cast(json_value(p.payload, '$.aenderungsdatum') as datetime), 'Europe/Berlin') as changed_at,
    json_value(p.payload, '$.vertragsdauer')                                      as contract_type,
    json_value(p.payload, '$.verguetungsangabe')                                  as salary_unit,
    safe_cast(json_value(p.payload, '$.gehaltsspanneVon') as numeric)             as salary_from,
    safe_cast(json_value(p.payload, '$.gehaltsspanneBis') as numeric)             as salary_to,
    coalesce(safe_cast(json_value(p.payload, '$.quereinstiegGeeignet') as bool), false) as is_career_changer_friendly,
    coalesce(json_value(p.payload, '$.externeURL'),
             concat('https://www.arbeitsagentur.de/jobsuche/jobdetail/', a.job_id)) as apply_url,
    a.first_seen_at,
    a.last_seen_at,
    l.valid_from                                                                  as content_since
from active a
join latest l using (job_id)
join payloads p using (job_id)
