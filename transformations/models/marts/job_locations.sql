-- One row per Job and location (1 to 10 per Job) for current Jobs. Reads only the locations array
-- int_jobsuche__job_latest_payloads cut out of the payload (#198), not the whole payload.

with current_payloads as (
    select p.job_id, p.locations_json
    from {{ ref('int_jobsuche__job_latest_payloads') }} p
    join {{ ref('job_presence_intervals') }} i on i.job_id = p.job_id and i.status = 'active'
)

{%- set loc = json_array_item("c.locations_json", "$", "loc", "loc_no") %}

select
    c.job_id,
    loc_no,
    {{ json_str(loc, '$.adresse.land') }}                    as country,
    {{ json_str(loc, '$.adresse.region') }}                  as region,
    {{ json_str(loc, '$.adresse.plz') }}                     as postal_code,
    {{ json_str(loc, '$.adresse.ort') }}                     as city,
    {{ dbt.safe_cast(json_str(loc, '$.breite'), api.Column.translate_type('float')) }}    as latitude,
    {{ dbt.safe_cast(json_str(loc, '$.laenge'), api.Column.translate_type('float')) }}    as longitude
from current_payloads c,
    {{ json_array_with_offset("c.locations_json", "$", "loc", "loc_no") }}
