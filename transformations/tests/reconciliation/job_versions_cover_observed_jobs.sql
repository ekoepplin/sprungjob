-- Reconciliation (#66): every Job observed with content in a completed load has a version.
-- Geo fallback rows carry a radius-filtered payload and never make a version (#71), so they are
-- left out. A fetch row that is missing altogether does not excuse an observation: left join.
{{ config(meta={
    'owner': '@ekoepplin',
    'description': 'Distinct Jobs in job_versions differ from distinct non-geo Jobs observed in completed loads; Jobs are lost or invented between staging and history.',
}) }}

with observed as (
    select count(distinct o.job_id) as n
    from {{ ref('stg_jobsuche__job_observations') }} o
    join {{ ref('stg_jobsuche__loads') }} l on l.load_id = o.load_id and l.is_completed
    left join {{ ref('stg_jobsuche__cell_fetches') }} f on f.fetch_id = o.fetch_id
    where f.kind is null or f.kind != 'geo'
),

versioned as (
    select count(distinct job_id) as n from {{ ref('job_versions') }}
)

select observed.n as observed_jobs, versioned.n as versioned_jobs
from observed cross join versioned
where observed.n != versioned.n
