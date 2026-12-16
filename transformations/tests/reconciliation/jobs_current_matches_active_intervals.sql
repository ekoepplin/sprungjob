-- Reconciliation (#66): jobs_current has exactly one row per active listing period.
-- Fewer rows = a join in jobs_current drops active Jobs (#71); more = it duplicates them.
{{ config(meta={
    'owner': '@ekoepplin',
    'description': 'jobs_current row count differs from the active rows of job_presence_intervals; Jobs are lost or duplicated in its joins.',
}) }}

with counts as (
    select
        (select count(*) from {{ ref('jobs_current') }})                                   as jobs_current_rows,
        (select count(*) from {{ ref('job_presence_intervals') }} where status = 'active') as active_intervals
)

select * from counts where jobs_current_rows != active_intervals
