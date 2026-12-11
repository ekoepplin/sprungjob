-- Complete fetches of catalog cells: the only evidence that a Job is gone.
-- Delta fetches don't count (Jobs leave the 1-day window by design), geo fetches neither (fuzzy).

with completed_loads as (
    select load_id from {{ ref('stg_jobsuche__loads') }} where is_completed
)

select
    f.cell_id,
    f.fetch_id,
    f.fetched_at,
    lag(f.fetched_at) over (partition by f.cell_id order by f.fetched_at) as previous_complete_fetch_at
from {{ ref('stg_jobsuche__cell_fetches') }} f
join completed_loads using (load_id)
where f.is_complete
  and f.kind in ('slice', 'group')
