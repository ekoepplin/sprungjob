-- Job tags for the web export (#144), from jobs_current fields only. Text-based tags need the
-- Job description, which is not persisted yet (#141), so they arrive here with it.
--
-- One row per Job. tags is a comma-separated string, so a Job stays one row and the web
-- export joins it without a cross product.

with jobs as (
    select * from {{ ref('jobs_current') }}
)

select
    job_id,
    {{ tag_join("tags") }} as tags
from (
    select
        job_id,
        {{ array_of([
        "case when is_full_time then 'vollzeit' when is_full_time = false then 'teilzeit' end",
        "case when contract_type = 'UNBEFRISTET' then 'unbefristet' end",
        "case when contract_type = 'BEFRISTET' then 'befristet' end",
        "case when is_minijob then 'minijob' end",
        "case when is_home_office then 'homeoffice' end",
        "case when salary_unit in ('STUNDENLOHN', 'JAHRESGEHALT') then 'gehalt' end",
    ]) }} as tags
    from jobs
)
