-- Reconciliation (#144): the web export is a strict subset of jobs_current, career changers only
-- and last seen within web_export_days. More rows = the filter or the window leaked, fewer = a Job
-- vanished between the two models (the tag join dropped it).
{{ config(meta={
    'owner': '@ekoepplin',
    'description': 'job_tags_web_export does not match the career-changer Jobs of jobs_current last seen within web_export_days; the app would list Jobs that are gone or miss live ones.',
}) }}

{#- Same anchor and window as job_tags_web_export. -#}
{%- set anchor = var('as_of') or modules.datetime.datetime.now(modules.datetime.timezone.utc).strftime('%Y-%m-%d') %}

with expected as (
    select count(*) as n
    from {{ ref('jobs_current') }}
    where is_career_changer_friendly
      and cast(last_seen_at as date) >= {{ date_sub_days("'" ~ anchor ~ "'", var('web_export_days')) }}
),

actual as (
    select count(*) as n from {{ ref('job_tags_web_export') }}
)

-- BigQuery rejects WHERE without FROM, hence the cross join.
select e.n as expected_rows, a.n as export_rows
from expected e
cross join actual a
where e.n != a.n
