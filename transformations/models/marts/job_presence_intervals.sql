-- Gaps and islands: one row per uninterrupted period in which a Job was listed.
--
-- Evidence of absence comes only from complete fetches of catalog cells:
--   missed      the first complete fetch of the Job's cell after a sighting does not contain it
--   confirmed   by then every live cell has been fetched completely once more, and the Job
--               didn't turn up anywhere (it could have moved to another cell after an edit)
-- A Job seen again in the same cell after being missed there had a real gap (removed, re-listed).
-- Rebuilt in full from immutable sightings, so the logic can change without migrations.

{% set cycle = var('cycle_days') %}

with sightings as (
    select job_id, fetched_at, kind, cell_id
    from {{ ref('int_jobsuche__job_sightings') }}
),

complete_fetches as (
    select * from {{ ref('int_jobsuche__complete_cell_fetches') }}
),

-- cells still in the catalog: fetched completely within the last two cycles
live_cells as (
    select cell_id
    from complete_fetches
    group by cell_id
    having max(fetched_at) >= {{ ts_sub_days("(select max(fetched_at) from complete_fetches)", 2 * cycle) }}
),

-- for each day d: the day by which every live cell was fetched completely after d
-- (null while that cycle is still running)
cycle_complete as (
    select
        d,
        {% set all_fetched = count_if("first_after is not null") ~ " = (select count(*) from live_cells)" %}
        {{ iff(all_fetched, "max(first_after)", "null") }} as confirmed_on
    from (
        select fd.d, c.cell_id, min(cast(f.fetched_at as date)) as first_after
        from (
            select d
            from {{ date_range("(select min(cast(fetched_at as date)) from complete_fetches)",
                               "(select max(cast(fetched_at as date)) from complete_fetches)") }} as d
        ) fd
        cross join live_cells c
        left join complete_fetches f
            on f.cell_id = c.cell_id and cast(f.fetched_at as date) > fd.d
        group by fd.d, c.cell_id
    )
    group by d
),

ordered as (
    select
        job_id,
        fetched_at,
        -- the catalog cell the Job was last seen in (delta and geo fetches don't define a home)
        last_value({{ iff("kind in ('slice', 'group')", "cell_id", "null") }} ignore nulls) over w as home_cell_id,
        lead(fetched_at) over w2 as next_seen_at,
        lead({{ iff("kind in ('slice', 'group')", "cell_id", "null") }}) over w2 as next_seen_cell_id
    from sightings
    window
        w  as (partition by job_id order by fetched_at, cell_id rows between unbounded preceding and current row),
        w2 as (partition by job_id order by fetched_at, cell_id)
),

-- the first complete fetch of the home cell after this sighting
next_home_fetch as (
    select
        o.*,
        f.fetched_at as next_home_fetch_at
    from ordered o
    left join complete_fetches f
        on  f.cell_id = o.home_cell_id
        and o.fetched_at <  f.fetched_at
        and o.fetched_at >= coalesce(f.previous_complete_fetch_at, timestamp '1970-01-01')
),

missed as (
    select
        n.*,
        case
            when n.home_cell_id is not null
                 and n.next_home_fetch_at is not null
                 and (n.next_seen_at is null or n.next_home_fetch_at < n.next_seen_at)
                then n.next_home_fetch_at
            -- seen only in delta fetches so far: missed once every cell was fetched without it
            when n.home_cell_id is null
                 and cs.confirmed_on is not null
                 and (n.next_seen_at is null or cast(n.next_seen_at as date) > cs.confirmed_on)
                then {{ ts("cs.confirmed_on") }}
        end as missed_at
    from next_home_fetch n
    left join cycle_complete cs on cs.d = cast(n.fetched_at as date)
),

confirmed as (
    select
        m.*,
        {{ iff("m.home_cell_id is null", "cast(m.missed_at as date)", "cm.confirmed_on") }} as confirmed_on
    from missed m
    left join cycle_complete cm on cm.d = cast(m.missed_at as date)
),

breaks as (
    select
        *,
        missed_at is not null and (
            (next_seen_at is null and confirmed_on is not null)
            or next_seen_cell_id = home_cell_id
            or cast(next_seen_at as date) > confirmed_on
        ) as ends_interval
    from confirmed
),

numbered as (
    select
        *,
        coalesce({{ count_if("ends_interval") }} over (
            partition by job_id order by fetched_at, next_seen_at
            rows between unbounded preceding and 1 preceding
        ), 0) + 1 as interval_no,
        row_number() over (partition by job_id order by fetched_at desc, next_seen_at desc) = 1 as is_last_sighting
    from breaks
)

select
    job_id,
    interval_no,
    min(fetched_at)                                                   as first_seen_at,
    max(fetched_at)                                                   as last_seen_at,
    -- the removal happened after last_seen_at and no later than removal_detected_at
    max({{ iff("ends_interval or is_last_sighting", "missed_at", "null") }})       as removal_detected_at,
    {{ ts("max(" ~ iff("ends_interval", "confirmed_on", "null") ~ ")") }}             as removal_confirmed_at,
    case
        when {{ bool_or('ends_interval') }}                  then 'removed'
        when {{ bool_or('is_last_sighting and missed_at is not null') }}  then 'missing'
        else 'active'
    end                                                               as status
from numbered
group by job_id, interval_no
