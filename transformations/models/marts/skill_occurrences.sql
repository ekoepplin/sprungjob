-- How often each Skill is asked for in the Jobs listed today (#184): the "Vorkommen" of the skill
-- directory, and the order the gap list of #74 ranks by. Counts the latest text version of each Job in
-- jobs_current that has a description (job_skills); Jobs without a fetched description are not in
-- the base, so job_share is relative to the Jobs with skills read. Direct mentions only: a Job asking
-- for CE does not count for C (sj_skill_implications are applied when matching, not here).
-- top_occupation is the BA `hauptberuf` most of these Jobs carry, the Skill's Berufsbereich for now.

with latest_version as (
    select job_id, payload_hash
    from (
        select
            job_id,
            payload_hash,
            row_number() over (partition by job_id order by fetched_at desc, payload_hash) as version_no
        from (select distinct job_id, payload_hash, fetched_at from {{ ref('job_skills') }}) as v
    ) as ranked
    where version_no = 1
),

listed as (
    select s.job_id, s.concept_id, s.requirement, j.main_occupation
    from {{ ref('job_skills') }} as s
    inner join latest_version as v on s.job_id = v.job_id and s.payload_hash = v.payload_hash
    inner join {{ ref('jobs_current') }} as j on s.job_id = j.job_id
),

base as (
    select count(distinct job_id) as jobs_with_skills from listed
),

per_occupation as (
    select
        concept_id,
        main_occupation,
        row_number() over (partition by concept_id order by count(*) desc, main_occupation) as occupation_rank
    from listed
    where main_occupation is not null
    group by concept_id, main_occupation
),

per_skill as (
    select
        concept_id,
        count(*)                                            as job_count,
        {{ count_if("requirement = 'pflicht'") }}           as required_job_count
    from listed
    group by concept_id
)

select
    p.concept_id,
    p.job_count,
    p.required_job_count,
    round(p.job_count / b.jobs_with_skills, 4)              as job_share,
    rank() over (order by p.job_count desc)                 as occurrence_rank,
    o.main_occupation                                       as top_occupation
from per_skill as p
cross join base as b
left join per_occupation as o on p.concept_id = o.concept_id and o.occupation_rank = 1
