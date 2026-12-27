-- The careers postings listed right now (#215): one row per posting in the latest good snapshot of its
-- source. A source that fails a run (blocked, schema drift) keeps its last good snapshot, but only for
-- `careers_max_snapshot_age_days` after the latest careers run; after that its postings drop out.
-- An `ok` snapshot can be incomplete (a detail page answered 404 between list and detail): the postings in
-- it are real, the missing ones were closed. Country: the posting's own, else careers_source_defaults.

with source_runs as (
    select * from {{ ref('stg_careers__source_runs') }}
),

latest_run as (
    select max(started_at) as latest_run_started_at from source_runs
),

good_snapshots as (
    select
        source_id,
        run_id       as snapshot_run_id,
        started_at   as snapshot_started_at,
        is_complete  as snapshot_is_complete
    from source_runs
    where status = 'ok'
    qualify row_number() over (partition by source_id order by started_at desc) = 1
)

select
    p.job_id,
    p.source_id,
    p.source_company,
    p.ats,
    p.native_id,
    p.title,
    p.employer_name,
    p.city,
    p.postal_code,
    coalesce(p.country_code, d.default_country_code) as country_code,
    coalesce(coalesce(p.country_code, d.default_country_code) = 'DE', false) as is_germany,
    p.posted_on,
    p.url,
    p.description_text,
    p.payload_hash,
    p.first_seen_at,
    p.last_seen_at,
    s.snapshot_started_at,
    s.snapshot_is_complete
from {{ ref('int_careers__postings') }} p
join good_snapshots s
  on s.source_id = p.source_id
 and s.snapshot_run_id = p.last_seen_run_id
cross join latest_run r
left join {{ ref('careers_source_defaults') }} d on d.source_id = p.source_id
where s.snapshot_started_at >= {{ ts_sub_days('r.latest_run_started_at', var('careers_max_snapshot_age_days')) }}
