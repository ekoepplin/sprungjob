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
    {{ payload_columns('p.payload', 'jobs_current') }},
    coalesce({{ json_str("p.payload", "$.externeURL") }},
             concat('https://www.arbeitsagentur.de/jobsuche/jobdetail/', a.job_id)) as apply_url,
    a.first_seen_at,
    a.last_seen_at,
    l.valid_from                                                                  as content_since
from active a
join latest l using (job_id)
join payloads p using (job_id)
