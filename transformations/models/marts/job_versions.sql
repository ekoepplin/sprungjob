-- Type 2 history of each Job's content, derived from the immutable observations
-- (no dbt snapshot needed: the raw layer already keeps every observed state).

with sightings as (
    select job_id, fetched_at, payload_hash
    from {{ ref('int_jobsuche__job_sightings') }}
    where payload_hash is not null
),

changes as (
    select
        *,
        payload_hash != coalesce(lag(payload_hash) over (partition by job_id order by fetched_at), '') as is_new_version
    from sightings
),

versions as (
    select
        job_id,
        payload_hash,
        fetched_at as valid_from,
        lead(fetched_at) over (partition by job_id order by fetched_at) as valid_to
    from changes
    where is_new_version
)

select
    {{ dbt.concat(['v.job_id', "'|'", 'cast(v.valid_from as string)']) }} as job_version_id,
    v.job_id,
    v.payload_hash,
    v.valid_from,
    v.valid_to,
    v.valid_to is null as is_latest
from versions v
