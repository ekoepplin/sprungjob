-- One row per Job and location (1 to 10 per Job) for current Jobs.

with current_payloads as (
    select p.job_id, p.payload
    from {{ ref('int_jobsuche__job_latest_payloads') }} p
    join {{ ref('job_presence_intervals') }} i on i.job_id = p.job_id and i.status = 'active'
)

select
    c.job_id,
    loc_no,
    json_value(loc, '$.adresse.land')                    as country,
    json_value(loc, '$.adresse.region')                  as region,
    json_value(loc, '$.adresse.plz')                     as postal_code,
    json_value(loc, '$.adresse.ort')                     as city,
    safe_cast(json_value(loc, '$.breite') as float64)    as latitude,
    safe_cast(json_value(loc, '$.laenge') as float64)    as longitude
from current_payloads c,
    unnest(json_query_array(c.payload, '$.stellenlokationen')) as loc with offset as loc_no
