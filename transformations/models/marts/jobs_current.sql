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
    {{ json_str("p.payload", "$.stellenangebotsTitel") }}                               as title,
    {{ json_str("p.payload", "$.firma") }}                                              as employer_name,
    {{ json_str("p.payload", "$.arbeitgeberKundennummerHash") }}                        as employer_hash,
    {{ json_str("p.payload", "$.hauptberuf") }}                                         as main_occupation,
    {{ json_str("p.payload", "$.stellenlokationen[0].adresse.region") }}                as region,
    {{ json_str("p.payload", "$.stellenlokationen[0].adresse.plz") }}                   as postal_code,
    {{ json_str("p.payload", "$.stellenlokationen[0].adresse.ort") }}                   as city,
    {{ dbt.safe_cast(json_str("p.payload", "$.datumErsteVeroeffentlichung"), api.Column.translate_type('date')) }}     as first_published_on,
    {{ local_ts(json_str("p.payload", "$.aenderungsdatum"), 'Europe/Berlin') }} as changed_at,
    {{ json_str("p.payload", "$.vertragsdauer") }}                                      as contract_type,
    {{ json_str("p.payload", "$.verguetungsangabe") }}                                  as salary_unit,
    {{ dbt.safe_cast(json_str("p.payload", "$.gehaltsspanneVon"), api.Column.translate_type('numeric')) }}             as salary_from,
    {{ dbt.safe_cast(json_str("p.payload", "$.gehaltsspanneBis"), api.Column.translate_type('numeric')) }}             as salary_to,
    coalesce({{ dbt.safe_cast(json_str("p.payload", "$.quereinstiegGeeignet"), api.Column.translate_type('bool')) }}, false) as is_career_changer_friendly,
    coalesce({{ json_str("p.payload", "$.externeURL") }},
             concat('https://www.arbeitsagentur.de/jobsuche/jobdetail/', a.job_id)) as apply_url,
    a.first_seen_at,
    a.last_seen_at,
    l.valid_from                                                                  as content_since
from active a
join latest l using (job_id)
join payloads p using (job_id)
