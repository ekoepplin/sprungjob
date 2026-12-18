-- Per run day: how many Jobs were listed, how many appeared and disappeared, and how that
-- compares to the total BA itself reported.
--
-- A removal is only known to have happened between last_seen_at and removal_detected_at
-- (up to one cycle). So the stock is a range: listed_jobs_low ends each removed Job at its
-- last sighting, listed_jobs_high at its detection. BA's own total should lie in between.
-- Not final: the first cycle (the catalog is still being filled, every Job looks "new") and
-- the last cycle + 1 day (removals that happened then aren't detected yet).

{% set cycle = var('cycle_days') %}
{# `as_of` pins the anchor for the tests: is_final otherwise depends on the wall clock, so no
   fixture day can ever be final (#66). Empty in production, so today() is used. #}
{% set as_of = var('as_of') %}

with runs as (
    select run_date, max(root_total) as ba_reported_total
    from {{ ref('stg_jobsuche__runs') }}
    group by run_date
),

intervals as (
    select * from {{ ref('job_presence_intervals') }}
),

events as (
    select cast(first_seen_at as date) as d, 1 as starts, 0 as ends_low, 0 as ends_high, 0 as detected
    from intervals
    union all
    select date_add(cast(last_seen_at as date), interval 1 day), 0, 1, 0, 0
    from intervals where removal_detected_at is not null
    union all
    -- the high end stops at detection, but never before the low end does: a Job can be missed by a
    -- second complete fetch on the day of its last sighting (two runs on 2026-12-12), #121
    select greatest(cast(removal_detected_at as date), date_add(cast(last_seen_at as date), interval 1 day)), 0, 0, 1, 0
    from intervals where removal_detected_at is not null
    union all
    select cast(removal_detected_at as date), 0, 0, 0, 1
    from intervals where removal_detected_at is not null
),

days as (
    select run_date as d from runs
    union distinct
    select d from events
),

daily as (
    select
        days.d,
        r.ba_reported_total,
        coalesce(sum(e.starts), 0)    as new_jobs,
        coalesce(sum(e.ends_low), 0)  as ends_low,
        coalesce(sum(e.ends_high), 0) as ends_high,
        coalesce(sum(e.detected), 0)  as removals_detected
    from days
    left join runs r   on r.run_date = days.d
    left join events e on e.d = days.d
    group by 1, 2
),

running as (
    select
        *,
        sum(new_jobs - ends_low)  over (order by d) as listed_jobs_low,
        sum(new_jobs - ends_high) over (order by d) as listed_jobs_high
    from daily
)

select
    d                                                                          as run_date,
    ba_reported_total,
    listed_jobs_low,
    listed_jobs_high,
    new_jobs,
    removals_detected,
    d >  date_add(min(d) over (), interval {{ cycle }} day)
{%- if as_of %}
      and d <= {{ date_sub_days("'" ~ as_of ~ "'", cycle + 1) }} as is_final
{%- else %}
      and d <= {{ date_sub_days(today(), cycle + 1) }} as is_final
{%- endif %}
from running
qualify ba_reported_total is not null   -- keep run days only
