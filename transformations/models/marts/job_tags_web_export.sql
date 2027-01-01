-- The export the web app reads (#144): every Job that is still listed and still relevant,
-- career-changer friendly, with its tags. Career changers only: the app is scoped to them
-- (CONTEXT.md JobSeeker), and the whole file stays small (~10 MB, not ~1 GB).
--
-- last_seen_at within web_export_days: a Job is listed until a complete fetch of every Catalog
-- Cell missed it. One cycle of slack keeps a Job whose Cell has not come round yet visible.
--
-- The window anchor is `as_of`, like in fct_daily_job_stock (#66): empty in production (then
-- today), a fixture day in tests, because a wall-clock anchor can never be asserted.

{# Anchor date: a fixture day in tests, today in production (#66). #}
{%- set anchor = var('as_of') or modules.datetime.datetime.now(modules.datetime.timezone.utc).strftime('%Y-%m-%d') %}
{%- set export_days = var('web_export_days') %}

with current_jobs as (
    select * from {{ ref('jobs_current') }}
    where is_career_changer_friendly
),

tags as (
    select job_id, tags from {{ ref('int_jobsuche__job_tags') }}
),

-- Latest text version per Job that has card skills.
card_skills as (
    select
        job_id,
        label,
        drawer,
        is_plus,
        mention_count,
        display_order,
        dense_rank() over (partition by job_id order by fetched_at desc, payload_hash) as version_no
    from {{ ref('job_card_skills') }}
),

-- Pipe-joined labels, a trailing * marks "nice to have" (#73). Required ones first; what the work asks
-- for by number of mentions, with the two general aptitudes last (they say least about the Job).
card as (
    select
        job_id,
        string_agg(
            case when drawer = 'voraussetzung' then label || case when is_plus then '*' else '' end end, '|'
            order by is_plus, display_order
        )                                       as requires,
        string_agg(
            case when drawer = 'koennen' then label || case when is_plus then '*' else '' end end, '|'
            order by
                label in ('Handwerkliches Geschick', 'Technisches Verständnis'),
                is_plus, mention_count desc, display_order
        )                                       as skills
    from card_skills
    where version_no = 1
    group by job_id
)

select
    c.job_id,
    -- ~1% of BA Jobs have no titel (1,068 on 2026-12-19); the occupation is what BA shows then.
    coalesce(c.title, c.main_occupation) as title,
    c.employer_name,
    c.main_occupation,
    c.city,
    c.postal_code,
    c.region,
    cast(c.first_published_on as string) as first_published_on,
    c.salary_unit,
    cast(c.salary_from as string)         as salary_from,
    cast(c.salary_to as string)           as salary_to,
    cast(c.salary_fixed as string)        as salary_fixed,
    -- Empty means "no tag matched", never NULL; the export must hold a string in every cell.
    coalesce(t.tags, '')                  as tags,
    coalesce(k.requires, '')              as requires,
    coalesce(k.skills, '')                as skills
from current_jobs c
left join tags t using (job_id)
left join card k using (job_id)
-- The anchor is a date literal in both cases: DuckDB cannot cast CURRENT_TIMESTAMP to DATE
-- (static analysis rejects it), BigQuery can, and the fixture must not depend on the wall clock.
where cast(c.last_seen_at as date) >= {{ date_sub_days("'" ~ anchor ~ "'", export_days) }}
