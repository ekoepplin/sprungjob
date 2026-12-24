-- Complete fetches of catalog cells: the only evidence that a Job is gone.
-- Delta fetches don't count (Jobs leave the 1-day window by design), geo fetches neither (fuzzy).
--
-- Tolerance (#194, owner decision 2026-12-24): BA's list shifts by 1-2 Jobs while we page through a cell, so
-- the raw `complete` (unique rows = reported count) misses cells that were read in full. A fetch also counts
-- when it is off by at most `complete_fetch_tolerance` Jobs, unless its run was aborted (a block cuts pages)
-- or it hit BA's result cap (the rest of the cell was never readable). Accepted risk: a Job that slid past
-- the page boundary is missed once; it becomes `removed` only after a further complete cycle without it.

{% set tolerance = var('complete_fetch_tolerance') %}

with completed_loads as (
    select load_id from {{ ref('stg_jobsuche__loads') }} where is_completed
),

aborted_runs as (
    select run_id from {{ ref('stg_jobsuche__runs') }} where status = 'aborted'
)

select
    f.cell_id,
    f.fetch_id,
    f.fetched_at,
    lag(f.fetched_at) over (partition by f.cell_id order by f.fetched_at) as previous_complete_fetch_at
from {{ ref('stg_jobsuche__cell_fetches') }} f
join completed_loads using (load_id)
where f.kind in ('slice', 'group')
  and (
      f.is_complete
      or (
          abs(f.unique_rows - f.reported_count) <= {{ tolerance }}
          and f.reported_count <= {{ var('ba_result_cap') }}
          and f.run_id not in (select run_id from aborted_runs)
      )
  )
