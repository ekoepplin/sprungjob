-- Reconciliation (#121): a Job found in the most recent complete fetch of a catalog cell is
-- listed right now, so its last presence interval must be `active`. A failure means the presence
-- logic took a fetch the Job is in for evidence of its absence (e.g. comparing page times with
-- fetch times) and `jobs_current` lacks Jobs that BA still lists.
-- Only the Job's home cell (the catalog cell it was last seen in) counts: a Job that moved to
-- another cell after an edit stays in the old cell's latest fetch until that cell is fetched again,
-- while the new home cell may already show it gone.
-- Only sightings of the last cycle_days + lookback_days (#198): every cell has a complete fetch within a
-- cycle, so the latest fetch of a cell lies in that window; full history billed 0.36 GiB per build.
{{ config(meta={
    'owner': '@ekoepplin',
    'description': 'A Job seen in the latest complete fetch of its cell is not active; job_presence_intervals reports listed Jobs as missing or removed.',
}) }}

with latest_fetch as (
    select cell_id, fetch_id
    from {{ ref('int_jobsuche__complete_cell_fetches') }}
    qualify row_number() over (partition by cell_id order by fetched_at desc) = 1
),

home_sighting as (
    select job_id, fetch_id
    from {{ ref('int_jobsuche__job_sightings') }}
    where kind in ('slice', 'group')
      and {{ recent_window('observed_date', var('cycle_days') + var('lookback_days')) }}
    qualify row_number() over (partition by job_id order by fetched_at desc, cell_id desc) = 1
),

listed as (
    select distinct h.job_id
    from home_sighting h
    join latest_fetch l using (fetch_id)
),

last_interval as (
    select job_id, status
    from {{ ref('job_presence_intervals') }}
    qualify row_number() over (partition by job_id order by interval_no desc) = 1
)

select l.job_id, i.status
from listed l
left join last_interval i using (job_id)
where i.status is distinct from 'active'
