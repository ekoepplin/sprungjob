-- The ESCO run the skill directory is built from (#184): the latest complete crawl of the pinned
-- version (var esco_version, ADR 0010). One row; zero rows when that version was never loaded
-- completely, and then the directory holds only the own sj: concepts.
with runs as (
    select * from {{ ref('stg_esco__runs') }}
    where esco_version = '{{ var("esco_version") }}'
        and status = 'complete'
)

select
    run_id,
    esco_version,
    finished_at,
    skill_count
from runs
order by finished_at desc
limit 1
