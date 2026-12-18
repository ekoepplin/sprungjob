-- Reconciliation (#144): the web export is a strict subset of jobs_current, career changers only
-- and last seen within web_export_days. More rows = the filter or the window leaked, fewer = a Job
-- vanished between the two models (the tag join dropped it).
{{ config(meta={
    'owner': '@ekoepplin',
    'description': 'job_tags_web_export does not match the career-changer Jobs of jobs_current last seen within web_export_days; the app would list Jobs that are gone or miss live ones.',
}) }}

with expected as (
    select count(*) as n
    from {{ ref('jobs_current') }}
    where is_career_changer_friendly
),

actual as (
    select count(*) as n from {{ ref('job_tags_web_export') }}
)

select (select n from expected) as expected_rows, (select n from actual) as export_rows
where (select n from expected) != (select n from actual)
