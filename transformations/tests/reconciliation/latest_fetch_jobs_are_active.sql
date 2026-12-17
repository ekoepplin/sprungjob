-- Reconciliation (#121): a Job found in the most recent complete fetch of a catalog cell is
-- listed right now, so its last presence interval must be `active`. A failure means the presence
-- logic took a fetch the Job is in for evidence of its absence (e.g. comparing page times with
-- fetch times) and `jobs_current` lacks Jobs that BA still lists.
{{ config(meta={
    'owner': '@ekoepplin',
    'description': 'A Job seen in the latest complete fetch of its cell is not active; job_presence_intervals reports listed Jobs as missing or removed.',
}) }}

with latest_fetch as (
    select cell_id, fetch_id
    from {{ ref('int_jobsuche__complete_cell_fetches') }}
    qualify row_number() over (partition by cell_id order by fetched_at desc) = 1
),

listed as (
    select distinct s.job_id
    from {{ ref('int_jobsuche__job_sightings') }} s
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
